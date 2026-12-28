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
    for path in sorted((ROOT / "examples").rglob("*.template.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        if meta["category"] != category:
            continue
        for source in meta["cases"]:
            case = json.loads((ROOT / source).read_text(encoding="utf-8"))
            doc = json.loads((path.parent / meta["example"]).read_text(encoding="utf-8"))
            if "document" in case:
                assert {**case["document"], "description": None} == {**doc, "description": None}
            else:
                assert case["example"] == meta["example"]
            result = benchmark(doc, case)
            if result.get("error"):
                raise ValueError(result["error"])
            for row in result["rows"]:
                yield case["id"], row


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ("path", "unit", "reference", "value", "deviation", "absolute", "tolerance", "status")
    writer.writerow(("case", "measurement", *fields))
    for name, row in rows(sys.argv[1]):
        writer.writerow((name, row["label"]["en"], *(row[k] for k in fields)))
