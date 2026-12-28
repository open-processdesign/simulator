"""Replay linked template cases with their existing validation limits."""
import csv
import json
from pathlib import Path
import sys

from opd_engine.runtime import benchmark

ROOT = Path(__file__).resolve().parents[2]


def rows(category):
    if category == "nieminen":
        from nieminen import rows as nieminen_rows

        yield from nieminen_rows()
        return
    for path, meta, doc in projects():
        if meta["category"] != category:
            continue
        for _, case in linked_cases(meta, doc):
            result = benchmark(doc, case)
            if result.get("error"):
                raise ValueError(result["error"])
            for row in result["rows"]:
                yield case["id"], row


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def projects():
    for path in sorted((ROOT / "examples").rglob("*.template.json")):
        meta = read(path)
        yield path, meta, read(path.parent / meta["example"])


def linked_cases(meta, doc):
    for source in meta["cases"]:
        case = read(ROOT / source)
        if "document" in case:
            matches = {**case["document"], "description": None} == {**doc, "description": None}
        else:
            matches = case["example"] == meta["example"]
        if not matches:
            raise ValueError(f"{source} does not use the saved point of {meta['example']}")
        yield source, case


if __name__ == "__main__":
    if sys.argv[1] in {"--check", "--report"}:
        from check_templates import main

        sys.exit(main(report=sys.argv[1] == "--report"))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ("path", "unit", "reference", "value", "deviation", "absolute", "tolerance", "status")
    writer.writerow(("case", "measurement", *fields))
    for name, row in rows(sys.argv[1]):
        writer.writerow((name, row["label"]["en"], *(row[k] for k in fields)))
