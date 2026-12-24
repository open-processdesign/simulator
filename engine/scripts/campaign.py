"""What the tests of the engine cover, from a run that recorded itself (T539, T541; D490).

    pytest -n auto --campaign-record /tmp/record        in engine/; several runs or shards may share the folder
    python scripts/campaign.py inventory /tmp/record    calculations, unit modes and results without a test
    python scripts/campaign.py cases /tmp/record        status of every planned case

`--json FILE` writes the same as data. Exit code 1: a public function that no test enters and that
`docs/validation_untested.json` does not explain, or a planned case whose test failed or did not run.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine" / "opd_engine"
PLAN = ROOT / "docs" / "validation_case_plan.csv"
UNTESTED = ROOT / "docs" / "validation_untested.json"
CASE_TEST = "engine/tests/test_benchmark.py::test_case_is_within_its_limits"

CHECKS = ("reference", "balance", "negative", "variation")
_WORDS = (  # the first match counts; the order matters: "independent mass balance" is a balance
    ("negative", r"invalid|unsupported|missing|out-of-range|diagnostic|infeasible|absent"),
    ("balance", r"balance|closure|conservation|residual|consistency"),
    ("reference", r"independent|published|reference|measured|source|cross-check|analytic"),
)


# --- The plan -----------------------------------------------------------------------------------


def read_plan(path: Path = PLAN) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def check_of(row: dict[str, str]) -> str:
    """Kind of check that a planned case makes, from the intent written in the plan."""
    text = row["planned_case_intent"].split(" — ")[0].lower()
    return next((kind for kind, words in _WORDS if re.search(words, text)), "variation")


def full_id(nodeid: str) -> str:
    """The name of a test as the plan writes it: from the root, and with the letters that pytest escapes."""
    nodeid = re.sub(r"\\u([0-9a-f]{4})|\\x([0-9a-f]{2})", lambda m: chr(int(m[1] or m[2], 16)), nodeid)
    return nodeid if nodeid.startswith("engine/") else f"engine/{nodeid}"


def pytest_link(fixture: str) -> str | None:
    """Test that runs a linked fixture; None for a test of the web app or no link."""
    if fixture.endswith(".case.json"):
        return f"{CASE_TEST}[{Path(fixture).name.removesuffix('.case.json')}]"
    return fixture if ".py::" in fixture else None


def covers(link: str, test: str) -> bool:
    """A link names one test, or all parameter sets of a test."""
    return test == link or ("[" not in link and test.startswith(link + "["))


# --- Reference cases (T540) -----------------------------------------------------------------------


def conditions(case: dict[str, Any], part: dict[str, Any] | None = None) -> str:
    """What is solved, without names, sources and references: equal for two cases that solve the same problem."""
    if case["kind"] == "bubble":
        ids = [c["id"] for c in case["components"]]
        cas = {c["id"]: c["cas"] for c in case["components"]}
        solved: Any = [case["fixed"], sorted([sorted((cas[i], p["x"].get(i, 0.0)) for i in ids) for p in case["points"]])]
    else:
        source = {**case, **(part or {})}
        document = {k: v for k, v in (source.get("document") or {}).items() if k not in ("name", "description", "layout")}
        solved = [case.get("calculation"), case.get("example"), case.get("package"), document, source.get("request")]
    return hashlib.sha256(json.dumps([case["kind"], solved], sort_keys=True).encode()).hexdigest()[:16]


def scenarios(cases: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Distinct problems of the Validation Center with the cases that use them."""
    found: dict[str, list[str]] = defaultdict(list)
    for case in cases:
        for part in case.get("runs") or [None]:
            found[conditions(case, part)].append(case["id"])
    return found


def case_problems(cases: list[dict[str, Any]]) -> list[str]:
    """What the schema cannot say: units exist, and no value is compared twice at the same conditions."""
    from opd_engine.benchmark import _UNITS

    wrong: list[str] = []
    seen: dict[tuple[Any, ...], str] = {}
    for case in cases:
        name = case["id"]
        if case["kind"] == "bubble":
            units = [*case["units"].values(), *(q["unit"] for q in case["fixed"].values())]
            keys = [(conditions(case), model, tuple(sorted((i, y) for p in case["points"] for i, y in p["y"].items()))) for model in case["models"]]
        else:
            parts = case.get("runs") or [case]
            units = [c["unit"] for part in parts for c in part["checks"]]
            keys = [(conditions(case, part), c["path"], c.get("times"), c.get("per"), case["source"]["text"]) for part in parts for c in part["checks"]]
        wrong += [f"{name}: unknown unit {u!r}" for u in sorted(set(units) - set(_UNITS))]
        for key in keys:
            if key in seen:
                wrong.append(f"{name}: {key[1]} is already compared at the same conditions in {seen[key]}")
            seen[key] = name
    return wrong


# --- The engine ---------------------------------------------------------------------------------


def public_functions(folder: Path = ENGINE) -> dict[str, str]:
    """Every public function and method of the engine, `module:name`, with its file and line."""
    found: dict[str, str] = {}

    def visit(body: list[ast.stmt], module: str, prefix: str, path: Path) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                if isinstance(node, ast.ClassDef):
                    visit(node.body, module, f"{prefix}{node.name}.", path)
                elif not any(isinstance(d, ast.Name) and d.id == "overload" for d in node.decorator_list):
                    found[f"{module}:{prefix}{node.name}"] = f"{path.relative_to(folder.parent.parent).as_posix()}:{node.lineno}"

    for path in sorted(folder.rglob("*.py")):
        module = ".".join(path.relative_to(folder).with_suffix("").parts).removesuffix(".__init__")
        visit(ast.parse(path.read_text(encoding="utf-8")).body, module, "", path)
    return found


def read_record(folder: Path) -> dict[str, Any]:
    """The files of all workers and shards as one record."""
    files = sorted(folder.rglob("*.json"))
    if not files:
        raise SystemExit(f"no record in {folder}")
    tests: dict[str, dict[str, Any]] = {}
    calls: dict[str, set[str]] = defaultdict(set)
    outputs: dict[str, set[str]] = defaultdict(set)
    solved: dict[tuple[Any, ...], set[str]] = defaultdict(set)
    imported: set[str] = set()  # run while a module is loaded, for example to build its tables
    for path in files:
        part = json.loads(path.read_text(encoding="utf-8"))
        tests |= part["tests"]
        for name, ids in part["calls"].items():
            calls[name].update(ids)
        for name, ids in part["outputs"].items():
            outputs[name].update(ids)
        for kind, package, specs, ids in part["solved"]:
            solved[kind, package, tuple(specs)].update(ids)
        imported.update(part["imported"])
    return {"tests": tests, "calls": calls, "imported": imported, "outputs": outputs, "solved": solved}


def inventory(record: dict[str, Any], explained: dict[str, str]) -> dict[str, Any]:
    from opd_engine import unit_models
    from opd_engine.adapters.reference import UNIT_TYPES
    from opd_engine.calc import TOOLS

    functions = public_functions()
    untested = sorted(f for f in functions if not record["calls"].get(f) and f not in record["imported"])
    by_unit: dict[str, dict[str, Any]] = {}
    for kind in sorted(UNIT_TYPES):
        runs = [(package, specs, ids) for (k, package, specs), ids in record["solved"].items() if k == kind]
        used = {s for _, specs, _ in runs for s in specs}
        known = set(unit_models.MODELS[kind].specs) if kind in unit_models.MODELS else set()
        by_unit[kind] = {"tests": len({t for *_, ids in runs for t in ids}), "packages": sorted({str(p) for p, *_ in runs}),
                         "spec_sets": len({specs for _, specs, _ in runs}), "specs_never_solved": sorted(known - used),
                         "outputs": sorted(o.partition(".")[2] for o in record["outputs"] if o.startswith(f"{kind}."))}
    packages = Counter()
    for (_, package, _), ids in record["solved"].items():
        packages[str(package)] += len(ids)
    return {
        "functions": {f: {"at": at, "tests": len(record["calls"].get(f, ())), "examples": sorted(record["calls"].get(f, ()))[:3]}
                      for f, at in functions.items()},
        "untested": untested,
        "unexplained": [f for f in untested if f not in explained],
        "stale": sorted(f for f in explained if f not in functions or record["calls"].get(f)),
        "runtime": {f.partition(":")[2]: len(record["calls"].get(f, ())) for f in functions if f.startswith("runtime:")},
        "tools": {t: len(record["calls"].get("calc." + target, ())) for t, target in TOOLS.items()},
        "units": by_unit, "packages": dict(sorted(packages.items())),
    }


def inventory_markdown(found: dict[str, Any]) -> str:
    functions, units = found["functions"], found["units"]
    entered = len(functions) - len(found["untested"])
    lines = [f"- Public functions of the engine: {len(functions)}, entered by a test: {entered}",
             f"- Functions the app calls (`runtime`): {len(found['runtime'])}, calculators (`calc`): {len(found['tools'])}, "
             f"without a test: {sum(not n for n in [*found['runtime'].values(), *found['tools'].values()])}",
             f"- Unit types: {len(units)}, never solved by a test: {', '.join(k for k, u in units.items() if not u['tests']) or 'none'}",
             f"- Property methods in solved flowsheets: {', '.join(f'{p} ({n})' for p, n in found['packages'].items())}", ""]
    for title, key in (("No test enters these, and `docs/validation_untested.json` gives no reason", "unexplained"),
                       ("Explained in `docs/validation_untested.json` but tested or gone: remove the line", "stale")):
        if found[key]:
            lines += [f"{title}:", "", *(f"- `{f}` {functions[f]['at'] if f in functions else ''}".rstrip() for f in found[key]), ""]
    rows = [(k, u["specs_never_solved"]) for k, u in units.items() if u["specs_never_solved"]]
    if rows:
        lines += ["Specifications that no converged test uses:", "", *(f"- `{k}`: {', '.join(names)}" for k, names in rows), ""]
    return "\n".join(lines)


# --- Status of the planned cases ----------------------------------------------------------------


def case_status(record: dict[str, Any], rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    """`passed`, `failed`, `skipped`, `absent` (linked, but the record has no such test), `web` (a test of the
    web app, run by another workflow), `blocked` or `not run`, for every row of the plan."""
    families: dict[str, list[str]] = defaultdict(list)
    for test in record["tests"]:
        families[test.partition("[")[0]].append(test)
    out = []
    for row in rows:
        link = pytest_link(row["reference_fixture"])
        tests: list[str] = []
        if link:
            tests = [t for t in families[link.partition("[")[0]] if covers(link, t)]
            outcomes = {record["tests"][t]["outcome"] for t in tests}
            status = next((s for s in ("failed", "skipped", "passed") if s in outcomes), "absent")
        elif row["reference_fixture"]:
            status = "web"
        else:
            status = "blocked" if row["execution_status"].startswith("blocked") else "not run"
        out.append({"case": row["case_id"], "suite": row["task_id"], "category": row["category"], "check": check_of(row),
                    "status": status, "fixture": row["reference_fixture"], "tests": len(tests),
                    "seconds": round(sum(record["tests"][t]["seconds"] for t in tests), 3),
                    "reason": "" if row["reference_fixture"] else row["execution_status"]})
    return out


def cases_markdown(cases: list[dict[str, Any]], record: dict[str, Any]) -> str:
    names = ("passed", "failed", "skipped", "absent", "web", "blocked", "not run")
    lines = []
    for title, key in (("Category", "category"), ("Kind of check", "check")):
        lines += [f"| {title} | Planned | {' | '.join(names)} | Distinct tests |", "|---" * (len(names) + 3) + "|"]
        for value in [*dict.fromkeys(c[key] for c in cases), None]:
            part = [c for c in cases if value is None or c[key] == value]
            count = Counter(c["status"] for c in part)
            distinct = len({c["fixture"] for c in part if c["fixture"]})
            lines.append(f"| {value or 'All'} | {len(part)} | {' | '.join(str(count[n]) for n in names)} | {distinct} |")
        lines.append("")
    outcomes = Counter(t["outcome"] for t in record["tests"].values())
    lines += [f"Tests run: {len(record['tests'])} ({', '.join(f'{n} {k}' for k, n in outcomes.items())}), "
              f"{sum(t['seconds'] for t in record['tests'].values()):.0f} s of computing.", ""]
    bad = [c for c in cases if c["status"] in ("failed", "skipped", "absent")]
    if bad:
        lines += ["Linked, but not passed:", "", *(f"- {c['case']} ({c['suite']}): {c['status']}, `{c['fixture']}`" for c in bad), ""]
    slow = sorted(record["tests"].items(), key=lambda kv: -kv[1]["seconds"])[:10]
    lines += ["Slowest tests:", "", *(f"- {t['seconds']:.1f} s `{name}`" for name, t in slow), ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("inventory", "cases"))
    parser.add_argument("record", type=Path, help="folder that --campaign-record wrote")
    parser.add_argument("--json", type=Path, metavar="FILE", help="write the result as data too")
    args = parser.parse_args(argv)
    record = read_record(args.record)
    if args.what == "inventory":
        data: Any = inventory(record, json.loads(UNTESTED.read_text(encoding="utf-8")))
        text, bad = inventory_markdown(data), bool(data["unexplained"] or data["stale"])
    else:
        data = case_status(record, read_plan())
        text, bad = cases_markdown(data, record), any(c["status"] in ("failed", "skipped", "absent") for c in data)
    print(text)
    if args.json:
        args.json.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
