"""Command line: solve or check an OPD file without the app (T159K).

    opd solve flowsheet.opd.json                               stream table on the screen
    opd solve flowsheet.opd.json -o solved.opd.json --csv streams.csv
    opd solve flowsheet.opd.json --set F-101.temperature=370 --set S1.molar_flow=50
    opd solve flowsheet.opd.json --units my_units.py           own Python functions for some units
    opd check flowsheet.opd.json                               inputs only
    opd benchmark validation                                   Validation Center: engine against published values
    opd compare flowsheet.opd.json table.csv                   the stream table of another program against the engine

Values are in SI units, as in the file. The exit code is 0 when the flowsheet converged (or the
inputs are complete, or every benchmark is within its limits or a known gap), 1 when not, and 2 when the command or the file cannot be read.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__, compare_table, own_units, runtime
from .evidence.errors import statistics
from .evidence.history import changes, snapshot

_FIRST = ("temperature", "pressure", "molar_flow", "vapor_fraction")


class CommandError(ValueError):
    """A request that cannot be carried out; the text is shown to the user."""


def set_input(doc: dict[str, Any], target: str, value: float) -> None:
    """Write an SI value to `UNIT.spec` or `STREAM.field`, which must already have a value in the file."""
    owner, _, name = target.rpartition(".")
    for kind, part in (("units", "specs"), ("streams", "state")):
        item = next((x for x in doc.get(kind, []) if x.get("id") == owner), None)
        if item is None:
            continue
        quantity = (item.get(part) or {}).get(name)
        if not isinstance(quantity, dict) or "value" not in quantity:
            known = ", ".join(k for k, v in (item.get(part) or {}).items() if isinstance(v, dict) and "value" in v)
            raise CommandError(f"{owner} has no input {name!r} in the file; it has: {known or 'none'}")
        quantity["value"] = value
        return
    raise CommandError(f"no unit or stream {owner!r} in the file")


def stream_rows(doc: dict[str, Any]) -> list[list[Any]]:
    """Stream table of a solved document: name, unit, then one column per stream."""
    streams = doc.get("results", {}).get("streams", {})
    quantities = list(dict.fromkeys([*_FIRST, *(k for s in streams.values() for k, v in s.items() if "value" in v)]))
    rows: list[list[Any]] = [["stream", "unit", *streams]]
    for name in quantities:
        cells = [s.get(name, {}) for s in streams.values()]
        unit = next((c["unit"] for c in cells if "unit" in c), "")
        rows.append([name, unit, *(c.get("value") for c in cells)])
    for table in ("mole_fractions", "mass_fractions"):
        for component in dict.fromkeys(c for s in streams.values() for c in s.get(table) or {}):
            rows.append([f"{table}.{component}", "1", *((s.get(table) or {}).get(component) for s in streams.values())])
    return rows


def _print_table(rows: list[list[Any]], out: TextIO) -> None:
    text = [["" if c is None else f"{c:.6g}" if isinstance(c, (int, float)) else str(c) for c in row] for row in rows]
    widths = [max(len(row[k]) for row in text) for k in range(len(text[0]))]
    for row in text:
        cells = [c.ljust(w) if k < 2 else c.rjust(w) for k, (c, w) in enumerate(zip(row, widths))]
        print("  ".join(cells).rstrip(), file=out)


def _print_issues(issues: list[dict[str, Any]]) -> None:
    for issue in issues:
        target = (issue.get("target") or {}).get("id")
        params = ", ".join(f"{k}={v}" for k, v in (issue.get("params") or {}).items())
        print(f"{issue['severity']}: {f'{target}: ' if target else ''}{issue['code']}{f' ({params})' if params else ''}",
              file=sys.stderr)


def _read(path: str) -> dict[str, Any]:
    try:
        doc = json.loads(sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CommandError(f"cannot read {path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise CommandError(f"{path} is not an OPD flowsheet")
    return doc


def run_benchmarks(folder: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Every case of the folder with its answer, in the order of the Validation Center."""
    cases = sorted((_read(str(path)) for path in Path(folder).glob("*.case.json")), key=lambda c: c["order"])
    if not cases:
        raise CommandError(f"no *.case.json in {folder}")
    examples = Path(folder).resolve().parent / "examples"
    return [(case, runtime.benchmark(_read(str(examples / case["example"])) if "example" in case else None, case)) for case in cases]


def benchmark_markdown(answers: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """Summary table, then every value outside its limit."""
    def size(row: dict[str, Any], value: float) -> str:
        return f"{value:.2g}{'' if row['unit'] == '1' else ' K'}" if row["absolute"] else f"{100 * value:.2g} %"

    words = {"pass": "within limits", "gap": "known gap", "closed": "gap closed: remove the note", "fail": "**outside limits**"}
    lines = ["| Case | Source | Values within limits | Largest share of the limit | Status |", "|---|---|---|---|---|"]
    details = []
    for case, answer in answers:
        rows = answer["rows"]
        inside = sum(r["status"] in ("pass", "closed") for r in rows)
        used = max((abs(r["deviation"]) / r["tolerance"] for r in rows if r["deviation"] is not None), default=None)
        lines.append(f"| {case['title']['en']} | {case['source']['kind']} | {inside} of {len(rows)} | "
                     f"{'–' if used is None else f'{100 * used:.0f} %'} | {words[answer['status']]}{': ' + answer['error'] if answer['error'] else ''} |")
        for r in rows:
            if r["status"] != "pass":
                unit = '' if r['unit'] == '1' else ' ' + r['unit']
                name = " ".join(x for x in (r["model"], r["label"]["en"], r["quantity"]) if x)
                value = "no answer" if r["value"] is None else f"{r['value']:.5g} instead of {r['reference']:.5g}{unit} ({size(r, r['deviation'])})"
                details.append(f"- {case['title']['en']}, {name}: {value}, limit {size(r, r['tolerance'])}, {words[r['status']]}")
    return "\n".join(lines + ([""] + details if details else []))


def errors_markdown(answers: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """Errors by quantity, method and kind of evidence (T1403). Kinds of evidence are never pooled."""
    def size(value: float, scale: str) -> str:
        return f"{100 * value:.2g} %" if scale == "relative" else f"{value:.2g}{' K' if scale == 'K' else ''}"

    lines = ["| Field | Quantity | Method | Evidence | Points | Mean absolute error | Root mean square | Bias | Largest | in |", "|---|---|---|---|---|---|---|---|---|---|"]
    for s in statistics([{"case": case, "answer": answer} for case, answer in answers]):
        numbers = [size(v, s["scale"]) for v in (s["mean_absolute"], s["root_mean_square"], s["bias"], s["largest"]["error"])] if s["points"] else ["–"] * 4
        left_out = "".join(f", {s[k]} {text}" for k, text in (("without_value", "without an answer"), ("near_zero", "near zero")) if s[k])
        lines.append(" | ".join([f"| {s['group']}", s["quantity"].replace("_", " "), s["method"], s["evidence"], f"{s['points']}{left_out}", *numbers,
                                 (s["largest"]["case"] if s["points"] else "–") + " |"]))
    return "\n".join(lines)


def changes_markdown(folder: str, answers: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """What the errors were in the last file of `releases/` and what they are now (T1406); empty without such a file."""
    kept = [json.loads(path.read_text(encoding="utf-8")) for path in Path(folder).glob("releases/*.json")]
    if not kept:
        return ""
    last = max(kept, key=lambda k: k["date"])
    found = changes(last, snapshot([{"case": case, "answer": answer} for case, answer in answers], "now", ""))

    def size(line: dict[str, Any] | None) -> str:
        if line is None:
            return "–"
        value = line["mean_absolute"]
        return f"{100 * value:.3g} %" if line["scale"] == "relative" else f"{value:.3g}{' K' if line['scale'] == 'K' else ''}"

    counts = ", ".join(f"{n} {name}" for name, n in found["counts"].items() if n)
    lines = [f"### Errors against {last['label']} ({last['date']})", "", f"Mean absolute errors per case, quantity and method: {counts}."]
    if found["lines"]:
        lines += ["", f"| Case | Quantity | Method | Evidence | {last['label']} | Now | Change |", "|---|---|---|---|---|---|---|"]
        lines += [f"| {x['title']['en']} | {x['quantity'].replace('_', ' ')} | {x['method']} | {x['evidence']} | {size(x['before'])} | {size(x['after'])} | {x['change']} |" for x in found["lines"]]
    return "\n".join(lines)


def _change(text: str) -> tuple[str, float]:
    target, _, value = text.partition("=")
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    if "." not in target or not math.isfinite(number):
        raise argparse.ArgumentTypeError(f"{text!r} is not NAME.input=number")
    return target, number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="opd", description="Solve Open Process Design flowsheets. Values are in SI units.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    solve = commands.add_parser("solve", help="solve a flowsheet and print its stream table")
    check = commands.add_parser("check", help="check the inputs without solving")
    for command in (solve, check):
        command.add_argument("file", help="OPD file (.opd.json), or - for standard input")
        command.add_argument("--set", dest="changes", metavar="NAME.input=VALUE", type=_change, action="append", default=[],
                             help="change an input of a unit or a feed stream; may be repeated")
    solve.add_argument("-o", "--output", metavar="FILE", help="write the document with its results")
    solve.add_argument("--csv", metavar="FILE", help="write the stream table as CSV")
    solve.add_argument("-q", "--quiet", action="store_true", help="do not print the stream table")
    solve.add_argument("--units", metavar="FILE.py", help="Python file with your own units; its code is run, so use only files you trust")
    bench = commands.add_parser("benchmark", help="compare the engine with the published values of the Validation Center")
    bench.add_argument("folder", nargs="?", default="validation", help="folder with the *.case.json files (default: validation)")
    other = commands.add_parser("compare", help="compare the engine with the stream table of another program, as CSV")
    other.add_argument("file", help="OPD file of the same flowsheet")
    other.add_argument("table", help="CSV file; its format is described in validation/programs/README.md")
    for name, text in (("temperature", "K"), ("fraction", "difference of fractions"), ("relative", "share of the value, for everything else")):
        other.add_argument(f"--{name}", type=float, default=compare_table.LIMITS[name], help=f"limit, {text} (default: %(default)s)")
    args = parser.parse_args(argv)
    try:
        if args.command == "benchmark":
            answers = run_benchmarks(args.folder)
            print(benchmark_markdown(answers))
            print("\n### Errors by kind of evidence\n\n" + errors_markdown(answers))
            print("\n" + changes_markdown(args.folder, answers))
            return int(any(answer["status"] == "fail" for _, answer in answers))
        doc = _read(args.file)
        if args.command == "compare":
            table = compare_table.read_table(Path(args.table).read_text(encoding="utf-8"))
            result = runtime.simulate(doc)
            if not result["converged"]:
                _print_issues(result["issues"])
                return 1
            found = compare_table.compare(result["document"], table, {name: getattr(args, name) for name in compare_table.LIMITS})
            print(compare_table.markdown(found))
            return int(bool(found["outside"]) or not found["same_problem"])
        for target, value in args.changes:
            set_input(doc, target, value)
        if args.command == "check":
            issues = runtime.validate(doc)
            _print_issues(issues)
            return int(any(i["severity"] == "error" for i in issues))
        own = own_units.load_units(args.units) if args.units else None
        try:
            result = runtime.simulate(doc, own_units=own)
        except ValueError as exc:
            if own is None:
                raise
            raise CommandError(str(exc)) from exc
        _print_issues(result["issues"])
        if not result["converged"]:
            print("not converged", file=sys.stderr)
            return 1
        rows = stream_rows(result["document"])
        if args.output:
            Path(args.output).write_text(json.dumps(result["document"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.csv:
            with open(args.csv, "w", newline="", encoding="utf-8") as file:
                csv.writer(file).writerows(rows)
        if not args.quiet:
            _print_table(rows, sys.stdout)
        return 0
    except (CommandError, compare_table.TableError, own_units.OwnUnitError, OSError) as exc:
        print(f"opd: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
