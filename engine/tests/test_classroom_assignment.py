"""Verify the shipped classroom assignment against the reference solver."""

import json
from hashlib import sha256
from math import asinh, floor, isclose
from pathlib import Path

from jsonschema import validate

from opd_engine.adapters.reference import ReferenceAdapter

ROOT = Path(__file__).resolve().parents[2]


def matches_target(target, value):
    # Same bin width, rounding and digest prefix as the browser's assignment checker.
    bucket = floor(asinh(value / target["scale"]) / (target["tolerance"] / 4) + 0.5)
    return any(
        sha256(f"{target['salt']}:{bucket + offset}".encode()).hexdigest()[:16] == target["hash"]
        for offset in range(-4, 5)
    )


def test_flash_classroom_assignment():
    path = ROOT / "docs/assignments/flash-drum.opd.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "schema/flowsheet.schema.json").read_text(encoding="utf-8"))
    validate(doc, schema)
    assert "results" not in doc
    assert doc["assignment"]["inputs"] == [{"kind": "unit", "id": "F-101", "name": "temperature"}]
    specs = next(unit["specs"] for unit in doc["units"] if unit["id"] == "F-101")
    assert "temperature" not in specs

    solver = ReferenceAdapter()
    assert not solver.simulate(doc).converged
    specs["temperature"] = {"value": 368.15, "unit": "K"}
    result = solver.simulate(doc)
    assert result.converged
    streams = result.document["results"]["streams"]
    flow = {key: stream["molar_flow"]["value"] for key, stream in streams.items()}
    benzene = {key: stream["mole_fractions"]["benzene"] for key, stream in streams.items()}
    assert isclose(flow["S1"], flow["S2"] + flow["S3"], rel_tol=1e-8)
    assert isclose(
        flow["S1"] * benzene["S1"],
        flow["S2"] * benzene["S2"] + flow["S3"] * benzene["S3"],
        rel_tol=1e-8,
    )
    assert benzene["S2"] > benzene["S1"]
    flow_target, composition_target = doc["assignment"]["targets"]
    assert (flow_target["id"], flow_target["name"]) == ("S2", "molar_flow")
    assert (composition_target["id"], composition_target["name"], composition_target["component"]) == (
        "S2", "mole_fraction", "benzene",
    )
    assert matches_target(flow_target, flow["S2"])
    assert matches_target(composition_target, benzene["S2"])

    specs["temperature"]["value"] = 369.15
    off_target = solver.simulate(doc)
    assert off_target.converged
    assert not matches_target(flow_target, off_target.document["results"]["streams"]["S2"]["molar_flow"]["value"])
