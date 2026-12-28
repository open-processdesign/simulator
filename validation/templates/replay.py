"""Replay linked template cases with their existing validation limits."""
import csv
import json
from pathlib import Path
import sys

from opd_engine.runtime import benchmark

ROOT = Path(__file__).resolve().parents[2]


def rows(category):
    for path in sorted((ROOT / "examples").glob("*.template.json")):
        meta = json.loads(path.read_text())
        if meta["category"] != category:
            continue
        for source in meta["cases"]:
            case = json.loads((ROOT / source).read_text())
            assert case["example"] == meta["example"]
            doc = json.loads((ROOT / "examples" / meta["example"]).read_text())
            result = benchmark(doc, case)
            if result.get("error"):
                raise ValueError(result["error"])
            for row in result["rows"]:
                yield case["id"], row


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ("path", "unit", "reference", "value", "deviation", "absolute", "tolerance", "status")
    writer.writerow(("case", *fields))
    for name, row in rows(sys.argv[1]):
        writer.writerow((name, *(row[k] for k in fields)))
