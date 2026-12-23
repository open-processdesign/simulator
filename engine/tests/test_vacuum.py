"""Vacuum load, pump-down and liquid jet pumps (T215)."""

import json
import math

import pytest

pytest.importorskip("fluids")

from opd_engine import vacuum as module
from opd_engine.runtime import vacuum, vacuum_json

LB_H = 0.45359237 / 3600


def ok(**request):
    result = vacuum(request)
    assert result["ok"], result["issues"]
    return result


def v(result, name):
    return result["values"][name]["value"]


def test_leakage_matches_the_published_correlations_by_hand():
    """Ryans and Croll: W = 0.106 V^0.6 lb/h above 100 torr of vacuum; P is the depth of vacuum in torr, V in ft³."""
    r = ok(volume=10.0, pressure=1000.0, correlation="Ryans_Croll", saturated=False)
    vacuum_torr, ft3 = (101325.0 - 1000.0) / 133.322368, 10.0 / 0.3048 ** 3
    assert v(r, "air_leak") == pytest.approx(0.106 * ft3 ** 0.6 * LB_H, rel=1e-6)
    shallow = ok(volume=10.0, pressure=101325.0 - 5 * 133.322368, correlation="Ryans_Croll", saturated=False)
    assert v(shallow, "air_leak") == pytest.approx(0.026 * 5 ** 0.34 * ft3 ** 0.6 * LB_H, rel=1e-6)
    # Seider's first constant reads 0.0298 in the book's equation and 0.0289 in the code of `fluids`; both lie close.
    ln = math.log(vacuum_torr)
    forms = [(5 + (c + 0.03088 * ln - 0.0005733 * ln ** 2) * ft3 ** 0.66) * LB_H for c in (0.0289, 0.0298)]
    assert min(forms) * (1 - 1e-9) <= v(r, "leak_Seider") <= max(forms) * (1 + 1e-9)
    assert {k for k in r["values"] if k.startswith("leak_")} == {f"leak_{c}" for c in module.CORRELATIONS}


def test_water_vapour_by_dalton():
    from chemicals.iapws import iapws95_Psat

    r = ok(volume=10.0, pressure=10000.0, temperature=300.0, process_gas=0.001, process_molar_mass=0.028)
    gas = v(r, "air_leak") / 0.02897 + 0.001 / 0.028
    pw = iapws95_Psat(300.0)
    assert v(r, "water_vapour") == pytest.approx(gas * 0.01801528 * pw / (10000 - pw))
    assert v(r, "total_load") == pytest.approx(v(r, "air_leak") + 0.001 + v(r, "water_vapour"))
    assert v(r, "suction_volume_flow") == pytest.approx((gas + v(r, "water_vapour") / 0.01801528) * module.R * 300 / 10000)
    boils = vacuum({"volume": 10.0, "pressure": 3000.0, "temperature": 300.0})
    assert [i["code"] for i in boils["issues"]] == ["vacuum_water_boils"] and boils["values"]["water_vapour"]["value"] == 0


def test_pump_down_by_hand():
    assert module.pump_down(2.0, 0.05, 101325, 1000, 0.0) == pytest.approx(2 / 0.05 * math.log(101.325))
    r = ok(volume=2.0, pressure=1000.0, speed=0.05, saturated=False)
    q = v(r, "air_leak") / 0.02897 * module.R * 298.15
    assert v(r, "pump_down_time") == pytest.approx(40 * math.log((101325 - q / 0.05) / (1000 - q / 0.05)))
    slow = vacuum({"volume": 2.0, "pressure": 1000.0, "speed": 1e-6, "saturated": False})
    assert "vacuum_speed_too_small" in [i["code"] for i in slow["issues"]] and "pump_down_time" not in slow["values"]


def test_liquid_jet_pump_matches_the_fluids_example():
    r = ok(type="liquid_jet", primary_density=998.0, secondary_density=1098.0, Km=0.186, Kd=0.12, Ks=0.11, Kp=0.04,
           d_mixing=0.045, secondary_flow=0.01, primary_flow=0.01, suction_pressure=133600.0, discharge_pressure=200e3)
    assert v(r, "motive_pressure") == pytest.approx(426256, rel=1e-4)
    assert v(r, "d_nozzle") == pytest.approx(0.0223829, rel=1e-4)
    assert v(r, "efficiency") == pytest.approx(0.293473, rel=1e-4)


@pytest.mark.parametrize("request_, code", [
    ({"volume": 1.0, "pressure": 2e5}, "out_of_range"),
    ({"volume": -1.0, "pressure": 1e3}, "out_of_range"),
    ({"volume": 1.0, "pressure": 1e3, "correlation": "guess"}, "invalid_option"),
    ({"type": "steam"}, "invalid_option"),
    ({"type": "liquid_jet", "primary_density": 998.0, "secondary_density": 998.0, "d_mixing": 0.04}, "vacuum_jet_five"),
])
def test_invalid(request_, code):
    result = vacuum(request_)
    assert not result["ok"] and result["issues"][0]["code"] == code


def test_json():
    out = json.loads(vacuum_json(json.dumps({"volume": 5.0, "pressure": 5000.0})))
    assert out["ok"] and out["values"]["total_load"]["unit"] == "kg/s"
