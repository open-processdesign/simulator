import copy
import json
from pathlib import Path

import pytest

from opd_engine.design.equipment import compare
from opd_engine.runtime import equipment_alternative_json, simulate
from test_pressure_equipment import pressure_case, q


@pytest.mark.parametrize("kind,replacement", [
    ("valve", "expander"), ("expander", "valve"),
    ("compressor", "multistage_compressor"), ("multistage_compressor", "compressor"),
])
def test_matched_service_reopens(kind, replacement):
    pressure = 1e5 if kind in ("valve", "expander") else 6e5
    specs = {"pressure": q(pressure, "Pa")}
    if kind == "multistage_compressor":
        specs.update(number_of_stages=q(2, "1"), intercool_temperature=q(300, "K"))
    doc = pressure_case(kind, specs, pressure=3e5, temperature=350)
    before = copy.deepcopy(doc)
    request = dict(unit="E", efficiency=.8, stages=2, intercool=300)
    result = compare(doc, request)
    assert doc == before
    first, second = result["cases"]
    assert second["document"]["units"][1]["type"] == replacement
    assert "Trim1" in second["equipment"]
    if kind == "valve":
        assert first["missing"] == ["E"] and first["capital"] is None
    a, b = [simulate(row["document"])["document"]["results"]["streams"]["out"] for row in result["cases"]]
    for field in ("temperature", "pressure", "molar_flow", "vapor_fraction"):
        assert a[field]["value"] == pytest.approx(b[field]["value"], rel=1e-7, abs=1e-9)
    assert a["mole_fractions"] == b["mole_fractions"]


@pytest.mark.parametrize("flow", ["co_current", "counter_current", "plate"])
def test_exchanger_keeps_duty(flow):
    doc = (Path(__file__).parents[2] / "examples/toluene-cooler-shell-and-tube.opd.json").read_text()
    request = dict(unit="E-101", flow=flow, plates=101, angle=45)
    report = json.loads(equipment_alternative_json(doc, json.dumps(request)))
    a, b = report["cases"]
    assert a["equipment"]["E-101"]["duty"] == b["equipment"]["E-101"]["duty"]
    assert simulate(b["document"])["converged"]


def test_refuse_unmatched_and_missing_specs(monkeypatch):
    doc = pressure_case("valve", {"pressure": q(1e5, "Pa")}, pressure=3e5)
    assert compare(doc, {"unit": "E"})["reason"] == "inputs"

    def wrong_product(sheet):
        result = simulate(sheet)
        if len(sheet["units"]) > 3:
            result["document"]["results"]["streams"]["out"]["molar_flow"]["value"] *= 2
        return result

    monkeypatch.setattr("opd_engine.design.equipment.simulate", wrong_product)
    rejected = compare(doc, {"unit": "E", "efficiency": .8})
    assert rejected["reason"] == "mismatch" and "cases" not in rejected
