"""Check every saved OPD example and its sidecar without changing the document."""
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from opd_engine.models import load
from opd_engine.templates.metadata import Template

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
SCHEMA = json.loads((ROOT / "schema/template.schema.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA)


def read(path):
    return json.loads(path.read_text())


def test_coverage_and_schema():
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA == Template.model_json_schema()
    assert {p.name.replace(".opd.", ".template.") for p in EXAMPLES.rglob("*.opd.json")} == {
        p.name for p in EXAMPLES.rglob("*.template.json")}


@pytest.mark.parametrize("path", sorted(EXAMPLES.rglob("*.template.json")), ids=lambda p: p.name)
def test_sidecar(path):
    data = read(path)
    VALIDATOR.validate(data)
    template = Template.model_validate(data)
    assert path.name == template.example.replace(".opd.", ".template.")
    doc = read(path.parent / template.example)
    load(doc)
    assert template.source == f"{path.parent.relative_to(ROOT).as_posix()}/{template.example}#/description"
    assert doc["description"].strip()
    assert "thermo.package="+doc["thermo"]["package"] in template.assumptions
    for v in template.variables:
        v.value(doc)
    for alternative in template.alternatives:
        assert (path.parent / alternative).is_file()
        assert template.example in read(path.parent / alternative.replace(".opd.", ".template."))["alternatives"]
    for case in template.cases:
        linked = read(ROOT / case)
        if "document" in linked:
            assert {**doc, "description": None} == {**linked["document"], "description": None}
        else:
            assert linked["example"] == template.example


def test_bad_references_and_limits():
    data = read(EXAMPLES / "flash-drum.template.json")
    doc = read(EXAMPLES / data["example"])
    first = data["variables"][0]
    for change in ({"validation": "reference_cases"}, {"alternatives": [data["example"]]},
                   {"variables": [first, first]}, {"unknown": True}):
        with pytest.raises(ValueError):
            Template.model_validate({**data, **change})
    for change in ({"id": "missing"}, {"unit": "K"}, {"limits": {"lower": 2, "upper": 1, "source": "test"}},
                   {"limits": {"lower": 0, "upper": 1, "source": "test"}}):
        with pytest.raises(ValueError):
            Template.model_validate({**data, "variables": [{**first, **change}]}).variables[0].value(doc)


def test_evidence_matches_case_limits():
    import csv

    for path in EXAMPLES.rglob("*.template.json"):
        template = Template.model_validate(read(path))
        evidence = template.evidence
        if not evidence:
            continue
        assert (ROOT / evidence.reference.split("#")[0]).is_file()
        if not evidence.replay:
            assert not template.cases
            continue
        with (ROOT / evidence.replay).open() as f:
            rows = list(csv.DictReader(f))
        for source in template.cases:
            case = read(ROOT / source)
            checks = case["checks"]
            records = [r for r in rows if r["case"] == case["id"]]
            for row, check in zip(records, checks, strict=True):
                assert row["path"] == check["path"]
                assert float(row["reference"]) == check["reference"]
                assert float(row["tolerance"]) == check["tolerance"]
