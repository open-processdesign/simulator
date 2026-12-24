"""The evidence named in docs/validation_case_plan.csv exists (T538)."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_every_linked_case_exists():
    with (ROOT / "docs" / "validation_case_plan.csv").open(encoding="utf-8", newline="") as file:
        rows = [r for r in csv.DictReader(file) if r["reference_fixture"]]
    texts: dict[str, str] = {}
    wrong = []
    for row in rows:
        path, _, name = row["reference_fixture"].partition("::")
        if path not in texts:
            texts[path] = (ROOT / path).read_text(encoding="utf-8") if (ROOT / path).is_file() else ""
        wanted = f"def {name.split('[')[0]}(" if path.endswith(".py") else name
        if not texts[path] or wanted not in texts[path]:
            wrong.append((row["case_id"], row["reference_fixture"]))
    assert rows and not wrong
