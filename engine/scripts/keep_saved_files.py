"""Keep the example files of a release with the results of its engine (T1029, docs/FILE_FORMAT.md).

Run once per release, from the repository root, with the engine of that release:

    python engine/scripts/keep_saved_files.py 0.1.4

For an older release, unpack its tag and put its engine first on the path:

    git archive v0.1.3 engine examples | tar x -C /tmp/old
    PYTHONPATH=/tmp/old/engine python engine/scripts/keep_saved_files.py 0.1.3 /tmp/old

A file that an earlier release already holds unchanged is not kept twice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from opd_engine import runtime

KEPT = Path(__file__).resolve().parents[1] / "tests" / "saved_files"


def main(release: str, root: Path) -> None:
    known = [json.loads(p.read_text(encoding="utf-8"))["file"] for p in KEPT.glob("*/*.opd.json")]
    target = KEPT / release
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted((root / "examples").glob("*.opd.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc.pop("results", None)
        if doc in known:
            continue
        run = runtime.simulate(doc)
        if not run["converged"]:
            raise SystemExit(f"{path.name} does not converge; a release must not hold such an example")
        results = run["document"]["results"]
        record = {
            "file": doc,
            # What the engine took from its data bank for this file. Later releases may have better data.
            "binary_parameters": [
                {k: p[k] for k in ("i", "j", "name", "value")} for p in runtime.binary_parameters(doc)
            ],
            "streams": results["streams"],
            "units": {
                unit: {k: v for k, v in values.items() if isinstance(v, dict) and isinstance(v.get("value"), (int, float))}
                for unit, values in results["units"].items()
            },
        }
        (target / path.name).write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("kept", path.name)
    schema = root / "schema" / "flowsheet.schema.json"
    if schema.exists():
        text = json.dumps(json.loads(schema.read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":"))
        (target / "schema.json").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd())
