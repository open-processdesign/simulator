"""Errors of the published cases per release, and what no case covers (T1406; D906).

Once per release, from the repository root, with the engine of that release:

    python engine/scripts/evidence_history.py save 0.1.4                 writes validation/releases/0.1.4.json (about two minutes)
    python engine/scripts/evidence_history.py gaps                       writes docs/EVIDENCE_GAPS.md (about ten seconds)

For an older release, unpack its engine, put today's comparison into it and name its folder; what it cannot calculate is left out:

    mkdir -p /tmp/old && git archive v0.1.3 engine | tar x -C /tmp/old && cp engine/opd_engine/benchmark.py /tmp/old/engine/opd_engine/
    python engine/scripts/evidence_history.py save 0.1.3 --engine /tmp/old/engine --date 2026-12-04 --commit c20b4b5

The cases, the comparison and the libraries are always today's, so that only the engine differs between two files.
"""

from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RELEASES = ROOT / "validation" / "releases"

_SOLVE = """
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from opd_engine import benchmark
root, solved = Path(sys.argv[2]), []
for path in sorted((root / "validation").glob("*.case.json")):
    case = json.loads(path.read_text(encoding="utf-8"))
    doc = json.loads((root / "examples" / case["example"]).read_text(encoding="utf-8")) if "example" in case else None
    try:
        answer = benchmark.benchmark(doc, case)
    except Exception as error:  # an old engine without this method or calculation
        answer = {"rows": [], "error": repr(error)}
    solved.append({"case": case, "answer": answer})
json.dump(solved, sys.stdout)
"""


def solve_cases(engine: Path) -> list[dict[str, Any]]:
    """Every case solved by the engine in this folder, in a process of its own so that two engines never mix."""
    done = subprocess.run([sys.executable, "-W", "ignore", "-c", _SOLVE, str(engine), str(ROOT)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout[done.stdout.index("[{"):])


def write_gaps(target: Path) -> None:
    from opd_engine import runtime
    from opd_engine.evidence import gaps, match, ranges

    examples = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "examples").glob("*.opd.json"))}
    index = ranges.index([json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "validation").glob("*.case.json"))], examples)
    matches, counts = {}, {"unit": Counter(covered=0, partly=0, none=0), "equilibrium": Counter(covered=0, partly=0, none=0)}
    for name, doc in examples.items():
        run = runtime.simulate(doc)
        if not run["converged"]:
            raise SystemExit(f"{name} does not converge")
        rows = matches[name.removesuffix(".opd.json")] = match.match(run["document"], index)
        for r in rows:
            counts[r["subject"]][r["verdict"]] += 1
    target.write_text(gaps.markdown(gaps.collect(matches), counts), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("save")
    save.add_argument("label", help="the release, or a date for a state between two releases")
    save.add_argument("--engine", type=Path, default=ROOT / "engine")
    save.add_argument("--date", default=datetime.datetime.now(datetime.UTC).date().isoformat())
    save.add_argument("--commit", default="")
    commands.add_parser("gaps")
    args = parser.parse_args()
    if args.command == "gaps":
        write_gaps(ROOT / "docs" / "EVIDENCE_GAPS.md")
        return
    from opd_engine.evidence.history import snapshot

    kept = snapshot(solve_cases(args.engine), args.label, args.date, args.commit)
    RELEASES.mkdir(exist_ok=True)
    head = json.dumps({k: v for k, v in kept.items() if k != "cases"}, ensure_ascii=False)[1:-1]
    # One case per line: a change of a case is one line in the diff.
    cases = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in kept["cases"].items())
    (RELEASES / f"{args.label}.json").write_text(f'{{{head}, "cases": {{\n{cases}\n}}}}\n', encoding="utf-8")


if __name__ == "__main__":
    main()
