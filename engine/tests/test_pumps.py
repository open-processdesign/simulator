"""Pump curves, system curves and the operating point (T200, T201)."""

from __future__ import annotations

import math

import pytest

pytest.importorskip("fluids")

from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.pumps import PumpCurve, operating_point  # noqa: E402
from opd_engine.runtime import pumps  # noqa: E402

G = 9.80665
# A centrifugal pump: flow m3/s, head m, efficiency, NPSH required m.
CURVE = [{"flow": 0.0, "head": 52.0, "efficiency": 0.0001, "npsh": 1.0},
         {"flow": 0.01, "head": 50.0, "efficiency": 0.45, "npsh": 1.5},
         {"flow": 0.02, "head": 45.0, "efficiency": 0.68, "npsh": 2.2},
         {"flow": 0.03, "head": 37.0, "efficiency": 0.76, "npsh": 3.2},
         {"flow": 0.04, "head": 26.0, "efficiency": 0.70, "npsh": 4.6},
         {"flow": 0.05, "head": 12.0, "efficiency": 0.55, "npsh": 6.5}]


def q(v, u):
    return {"value": v, "unit": u}


@pytest.fixture(scope="module")
def water():
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "pump", "thermo": {"package": "IDEAL"},
           "components": [{"id": "water", "name": "Water", "cas": "7732-18-5"}],
           "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
           "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                        "state": {"temperature": q(298.15, "K"), "pressure": q(101325.0, "Pa"),
                                  "molar_flow": q(1000.0, "mol/s"), "mole_fractions": {"water": 1.0}}}]}
    return ReferenceAdapter().simulate(doc).document


def test_curve_passes_through_its_points_without_overshoot():
    curve = PumpCurve(CURVE)
    for p in CURVE:
        assert curve.head(p["flow"]) == pytest.approx(p["head"], abs=1e-12)
        assert curve.npsh(p["flow"]) == pytest.approx(p["npsh"], abs=1e-12)
    heads = [curve.head(0.05 * k / 500) for k in range(501)]
    assert all(a >= b for a, b in zip(heads, heads[1:]))  # falling data stay falling (Fritsch–Carlson)


def test_affinity_laws():
    base, slow = PumpCurve(CURVE), PumpCurve(CURVE, 0.9)
    for flow in (0.005, 0.017, 0.033):
        assert slow.head(0.9 * flow) == pytest.approx(0.81 * base.head(flow), rel=1e-12)
        assert slow.npsh(0.9 * flow) == pytest.approx(0.81 * base.npsh(flow), rel=1e-12)
        assert slow.efficiency(0.9 * flow) == pytest.approx(base.efficiency(flow), rel=1e-12)


def test_a_flat_system_meets_the_curve_at_a_data_point(water):
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 37.0})
    assert r["ok"], r["issues"]
    v = r["values"]
    assert v["flow"]["value"] == pytest.approx(0.03, rel=1e-9) and v["head"]["value"] == pytest.approx(37.0)
    rho = v["density"]["value"]
    assert rho == pytest.approx(997.0, rel=2e-3)
    assert v["shaft_power"]["value"] == pytest.approx(rho * G * 0.03 * 37.0 / 0.76, rel=1e-9)
    assert v["pressure_increase"]["value"] == pytest.approx(rho * G * 37.0, rel=1e-12)


def test_line_friction_by_hand(water):
    line = {"length": 150.0, "diameter": 0.1023, "roughness": 4.6e-5}  # NPS 4 schedule 40
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 15.0,
                      "pressure_rise": 1e5, "line": line})
    v = r["values"]
    Q, H, rho = v["flow"]["value"], v["head"]["value"], v["density"]["value"]
    D = line["diameter"]
    vel = Q / (math.pi * D**2 / 4)
    Re = rho * vel * D / 0.00089
    f = 0.25 / math.log10(4.6e-5 / (3.7 * D) + 5.74 / Re**0.9) ** 2  # Swamee and Jain (1976)
    system = 15.0 + 1e5 / (rho * G) + f * 150.0 / D * vel**2 / (2 * G)
    assert H == pytest.approx(system, rel=5e-3)
    assert H == pytest.approx(PumpCurve(CURVE).head(Q), rel=1e-9)
    assert r["columns"]["system_head"]["values"][0] == pytest.approx(15.0 + 1e5 / (rho * G))


def test_npsh_available_by_hand(water):
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 37.0,
                      "suction": {"pressure": 101325.0, "height": 2.0}})
    v = r["values"]
    rho, pv = v["density"]["value"], v["vapor_pressure"]["value"]
    assert pv == pytest.approx(3170.0, rel=0.01)  # water at 25 °C
    assert v["npsh_available"]["value"] == pytest.approx((101325.0 - pv) / (rho * G) + 2.0, rel=1e-12)
    assert v["npsh_margin"]["value"] == pytest.approx(v["npsh_available"]["value"] - 3.2, rel=1e-9)
    low = pumps(water, {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 37.0,
                        "suction": {"pressure": 30000.0, "height": -2.0}})
    assert [i["code"] for i in low["issues"] if i["severity"] == "error"] == ["pump_cavitation"]


def test_rising_curve_gives_two_points_and_too_high_a_system_none(water):
    rising = [{"flow": 0.0, "head": 40.0}, {"flow": 0.01, "head": 44.0}, {"flow": 0.02, "head": 40.0}, {"flow": 0.03, "head": 30.0}]
    curve = PumpCurve(rising)
    low, high = operating_point(curve, lambda Q: 42.0)
    assert 0 < low < 0.01 < high < 0.02  # one on each side of the highest head
    assert curve.head(low) == pytest.approx(42.0, abs=1e-9) and curve.head(high) == pytest.approx(42.0, abs=1e-9)
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": rising, "static_head": 42.0})
    assert r["operating_points"] == 2 and any(i["code"] == "pump_unstable" for i in r["issues"])
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 60.0})
    assert r["ok"] and r["values"] == {} and any(i["code"] == "pump_no_operating_point" for i in r["issues"])


@pytest.mark.parametrize("curve", [[], [{"flow": 0.0, "head": 10.0}] * 3, [{"flow": 0, "head": 10}, {"flow": 1, "head": -1}, {"flow": 2, "head": 1}],
                                   [{"flow": 0, "head": 10, "efficiency": 1.5}, {"flow": 1, "head": 9}, {"flow": 2, "head": 8}]])
def test_bad_curves(water, curve):
    r = pumps(water, {"type": "operating_point", "stream": "S1", "curve": curve})
    assert not r["ok"] and r["issues"][0]["code"] == "pump_curve_points"


def test_catalog_bep():
    import json
    from opd_engine.runtime import pump_catalog_json

    record = json.loads(pump_catalog_json("{}"))["records"][0]
    assert record["id"] == "water-example-2900"
    curve = PumpCurve(record["curve"])
    flow = 40/3600
    assert curve.head(flow) == 34.8
    assert curve.npsh(flow) == 2.8
    assert curve.efficiency(flow) == .68
    assert 998*G*curve.head(flow)*flow/curve.efficiency(flow) == pytest.approx(5570, rel=.003)
    assert list(curve.range) == record["flow_range"]
    # Typed again from the source (m3/h, m, -, m), so that a changed constant is noticed.
    assert [(round(p["flow"] * 3600), p["head"], p["efficiency"], p["npsh"]) for p in record["curve"]] == [
        (10, 41.5, .3, 1.6), (20, 40.2, .51, 1.8), (30, 38.0, .64, 2.2), (40, 34.8, .68, 2.8), (50, 30.8, .64, 3.5), (60, 25.8, .51, 4.4)]
