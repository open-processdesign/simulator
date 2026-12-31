"""T1527. Source comparisons follow D962 and D1070."""
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import benchmark, simulate

ROOT = Path(__file__).resolve().parents[2]


def test_rankine_cycle():
    case = json.loads((ROOT / "validation/rankine-turbine.case.json").read_text(encoding="utf-8"))
    doc = json.loads((ROOT / "examples/templates/ideal-rankine.opd.json").read_text(encoding="utf-8"))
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
    assert net / inlet["mass_flow"]["value"] / 1000 == pytest.approx(1321.4, rel=0.01)
    assert net / boiler == pytest.approx(0.44, abs=0.005)


@pytest.mark.parametrize("name", ["ideal-rankine", "fogler-ethane-pfr"])
def test_published_point(name):
    case = json.loads((ROOT / f"validation/{name}.case.json").read_text(encoding="utf-8"))
    result = benchmark(case["document"], case)
    assert not result.get("error"), result
    assert result["rows"] and all(row["status"] == "pass" for row in result["rows"])


def test_brayton_cycle_closure():
    doc = json.loads((ROOT / "examples/templates/air-standard-brayton.opd.json").read_text(encoding="utf-8"))
    result = simulate(doc)
    assert result["converged"], result["issues"]
    data = result["document"]["results"]
    for field in ("temperature", "pressure", "molar_flow", "mole_fractions"):
        assert data["streams"]["S1"][field] == data["streams"]["S5"][field]
    units = data["units"]
    heat = units["HOT"]["duty"]["value"]
    rejection = units["COLD"]["duty"]["value"]
    net = units["TURB"]["power"]["value"] - units["COMP"]["power"]["value"]
    assert 0 < net < heat and rejection < 0
    assert abs(heat + rejection - net) <= 1e-5 * heat
