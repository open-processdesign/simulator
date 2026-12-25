"""Warning for streams from which a component freezes (T1280)."""

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate  # noqa: E402

from test_solid_flash import FROST  # noqa: E402
from test_units_t09 import one_unit, q, st  # noqa: E402

GAS = [{"id": "m", "name": "Methane", "cas": "74-82-8"}, {"id": "c", "name": "Carbon dioxide", "cas": "124-38-9"}]
WET = [{"id": "w", "name": "Water", "cas": "7732-18-5"}, {"id": "e", "name": "Ethanol", "cas": "64-17-5"}]


def frozen(unit, comps, feed, outlets, package="PR"):
    result = simulate(one_unit(unit, comps, {"in": feed}, outlets, package))
    assert result["converged"], result["issues"]
    return {i["params"]["component"]: i["params"]["streams"] for i in result["issues"] if i["code"] == "stream_freezes"}


def cooler(T):
    return {"id": "E", "type": "heater", "specs": {"temperature": q(T, "K")}}


@pytest.mark.parametrize("y, P, T", [FROST[1], FROST[5], FROST[9], FROST[15]])
def test_dry_ice_starts_at_the_measured_frost_point(y, P, T):
    feed = st(300.0, P * 1e3, 1.0, {"m": 1 - y, "c": y})
    assert frozen(cooler(T - 2.0), GAS, feed, ["out"]) == {"Carbon dioxide": "OUT0"}
    assert frozen(cooler(T + 2.0), GAS, feed, ["out"]) == {}


def test_a_valve_and_a_drum_of_carbon_dioxide():
    """Liquid carbon dioxide let down to 1 atm becomes snow; to 7 bar, above the triple point, it stays fluid."""
    for P, expected in ((101325.0, {"Carbon dioxide": "OUT0"}), (7e5, {})):
        valve = {"id": "V", "type": "valve", "specs": {"pressure": q(P, "Pa")}}
        assert frozen(valve, GAS, st(250.0, 4e6, 1.0, {"m": 0.02, "c": 0.98}), ["out"]) == expected
    drum = {"id": "F", "type": "flash", "specs": {"temperature": q(170.0, "K"), "pressure": q(2e6, "Pa")}}
    assert "Carbon dioxide" in frozen(drum, GAS, st(250.0, 2e6, 1.0, {"m": 0.9, "c": 0.1}), ["vapor", "liquid"])


@pytest.mark.parametrize("package", ["NRTL", "UNIQUAC"])
def test_ice_and_what_keeps_water_liquid(package):
    """Ice forms at 270 K from water, not from water with 10 mol% ethanol, whose freezing point is near 262 K; both freeze at 250 K."""
    for z, T, ice in ((0.999, 270.0, True), (0.9, 270.0, False), (0.9, 250.0, True), (0.999, 274.0, False)):
        assert bool(frozen(cooler(T), WET, st(300.0, 2e5, 1.0, {"w": z, "e": 1 - z}), ["out"], package)) == ice
