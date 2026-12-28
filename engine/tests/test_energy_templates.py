"""T1527. Turbine limits are read from the original case. Cycle closure follows D962."""
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

ROOT = Path(__file__).resolve().parents[2]


def test_rankine_cycle():
    case = json.loads((ROOT / "validation/rankine-turbine.case.json").read_text())
    doc = json.loads((ROOT / "examples/templates/ideal-rankine.opd.json").read_text())
    assert doc["streams"][0] == case["document"]["streams"][0]
    assert doc["units"][1] == case["document"]["units"][1]
    result = simulate(doc)
    assert result["converged"], result["issues"]
    data = result["document"]["results"]
    for check in case["checks"]:
        group, owner, key = check["path"].split(".")
        value = data[group][owner][key]["value"]
        limit = check["tolerance"] * (abs(check["reference"]) if check.get("relative") else 1)
        assert abs(value-check["reference"]) <= limit
    inlet, outlet = (data["streams"][k] for k in ("A1", "BOILER-OUT"))
    for key in ("temperature", "pressure", "molar_flow"):
        assert inlet[key] == outlet[key]
    units = data["units"]
    boiler = units["BOILER"]["duty"]["value"]
    condenser = units["COND"]["duty"]["value"]
    net = units["U1"]["power"]["value"] - units["PUMP"]["power"]["value"]
    assert 0 < net < boiler and condenser < 0
    assert abs(boiler+condenser-net) <= 1e-5*boiler
