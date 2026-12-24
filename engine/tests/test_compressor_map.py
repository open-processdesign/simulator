"""Compressor maps, corrected flow and speed, surge and choke (T202, T203)."""

from __future__ import annotations

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.compressor_map import CompressorMap  # noqa: E402
from opd_engine.runtime import compressor_map, compressor_map_json  # noqa: E402

R = 8.31446261815324
BASE = [(2.0, 52000.0, 0.72), (2.5, 50000.0, 0.78), (3.0, 45000.0, 0.80), (3.5, 36000.0, 0.76), (3.8, 28000.0, 0.68)]


def line(speed, ratio, points=BASE):
    """The base line at 10 000 rpm moved to another speed by the fan laws."""
    return {"speed": speed, "points": [{"flow": q * ratio, "head": h * ratio**2, "efficiency": e} for q, h, e in points]}


LINES = [line(8000.0, 0.8), line(10000.0, 1.0), line(11000.0, 1.1)]


def q(v, u):
    return {"value": v, "unit": u}


def gas(package="PR", T=300.0, P=2e5, flow=240.0, unit=None):
    units = [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}]
    state = {"temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(flow, "mol/s"), "mole_fractions": {"n2": 0.7, "ch4": 0.3}}
    streams = [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"}, "state": state}]
    if unit:
        units.append(unit)
        streams[0]["to"] = {"unit": unit["id"], "port": "in"}
        streams.append({"id": "S2", "from": {"unit": unit["id"], "port": "out"}, "to": {"unit": "P", "port": "in"}})
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "compressor", "thermo": {"package": package},
           "components": [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "ch4", "name": "Methane", "cas": "74-82-8"}],
           "units": units, "streams": streams}
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result.document


@pytest.fixture(scope="module")
def feed():
    return gas()


def codes(result):
    return [i["code"] for i in result["issues"]]


def value(result, key):
    return result["values"][key]["value"]


def test_lines_that_follow_the_fan_laws_are_met_between_the_speeds():
    table = CompressorMap([LINES[0], LINES[2]])  # the 10 000 rpm line is left out
    base = CompressorMap(LINES)
    assert table.limits(10000.0) == pytest.approx((2.0, 3.8), rel=1e-12)
    for flow in (2.0, 2.3, 3.0, 3.61, 3.8):
        assert table.at(10000.0, flow) == pytest.approx(base.at(10000.0, flow), rel=1e-12)
    for flow, head, eta in BASE:
        assert base.at(10000.0, flow) == pytest.approx((head, eta), rel=1e-12)


def test_flow_and_power_by_hand(feed):
    r = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    assert r["ok"], r["issues"]
    stream = feed["results"]["streams"]["S1"]
    mass = stream["mass_flow"]["value"]
    assert mass == pytest.approx(0.24 * (0.7 * 28.0134 + 0.3 * 16.0425), rel=1e-5)
    assert value(r, "flow") == pytest.approx(240 * R * 300 / 2e5, rel=2e-3)  # nearly an ideal gas
    assert value(r, "power") == pytest.approx(mass * value(r, "head") / value(r, "efficiency"), rel=1e-9)
    assert value(r, "surge_margin") == pytest.approx(value(r, "flow") / 2.0 - 1, rel=1e-9)
    assert value(r, "choke_margin") == pytest.approx(1 - value(r, "flow") / 3.8, rel=1e-9)
    assert "recycle_flow" not in r["values"] and not codes(r)


@pytest.mark.parametrize("package", ["PR", "IDEAL"])
def test_discharge_agrees_with_the_polytropic_compressor_of_the_flowsheet(package):
    r = compressor_map(gas(package), {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    unit = {"id": "K", "type": "polytropic_compressor", "specs": {"pressure": q(value(r, "discharge_pressure"), "Pa"),
                                                                 "efficiency": q(value(r, "efficiency"), "1")}}
    solved = gas(package, unit=unit)["results"]
    assert solved["units"]["K"]["power"]["value"] == pytest.approx(value(r, "power"), rel=1e-5)
    assert solved["streams"]["S2"]["temperature"]["value"] == pytest.approx(value(r, "discharge_temperature"), rel=1e-6)


def test_the_speed_for_a_pressure_inverts_the_rating(feed):
    for speed in (8800.0, 10000.0, 10700.0):
        rated = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": speed, "lines": LINES})
        found = compressor_map(feed, {"type": "speed", "stream": "S1", "pressure": value(rated, "discharge_pressure"), "lines": LINES})
        assert value(found, "speed") == pytest.approx(speed, rel=1e-5)
        assert value(found, "power") == pytest.approx(value(rated, "power"), rel=1e-5)


def test_corrected_flow_and_speed(feed):
    plain = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    M = 0.7 * 28.0134e-3 + 0.3 * 16.0425e-3
    # The reference gas has a quarter less Z R T/M, so the machine runs s = sqrt(4/3) faster at the same Mach number.
    a2 = 2e5 * value(plain, "flow") / 240 / M
    reference = {"temperature": 280.0, "molar_mass": R * 280.0 * 0.95 / (0.75 * a2), "compressibility": 0.95}
    s = math.sqrt(4 / 3)
    r = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES, "reference": reference})
    assert value(r, "corrected_speed") == pytest.approx(10000 / s, rel=1e-6)
    assert value(r, "corrected_flow") == pytest.approx(value(plain, "flow") / s, rel=1e-6)
    head, eta = CompressorMap(LINES).at(10000 / s, value(plain, "flow") / s)
    assert value(r, "head") == pytest.approx(head * 4 / 3, rel=1e-6) and value(r, "efficiency") == pytest.approx(eta, rel=1e-6)
    # Lines that follow the fan laws do not depend on the reference.
    assert value(r, "head") == pytest.approx(value(plain, "head"), rel=1e-6)


def test_surge_choke_and_the_limits_of_the_map(feed):
    low = gas(flow=130.0)
    r = compressor_map(low, {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    assert codes(r) == ["compressor_map_surge"]
    assert value(r, "machine_flow") == pytest.approx(2.0) and value(r, "head") == pytest.approx(52000.0)
    assert value(r, "recycle_flow") == pytest.approx(2.0 - value(r, "flow"))
    near = compressor_map(gas(flow=165.0), {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    assert codes(near) == ["compressor_map_surge_margin"]
    high = compressor_map(gas(flow=320.0), {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})
    assert codes(high) == ["compressor_map_choke"] and "power" not in high["values"]
    fast = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": 12000.0, "lines": LINES})
    assert codes(fast) == ["compressor_map_speed"] and not fast["values"] and len(fast["compressor_map"]["lines"]) == 3
    assert codes(compressor_map(feed, {"type": "speed", "stream": "S1", "pressure": 2e6, "lines": LINES})) == ["compressor_map_head_low"]
    assert codes(compressor_map(feed, {"type": "speed", "stream": "S1", "pressure": 2.1e5, "lines": LINES})) == ["compressor_map_head_high"]


def test_drawn_limits_are_the_ends_of_the_lines(feed):
    drawn = compressor_map(feed, {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES})["compressor_map"]
    first, last = drawn["lines"][0], drawn["lines"][-1]
    assert (drawn["surge"]["flow"][0], drawn["surge"]["head"][0]) == pytest.approx((first["flow"][0], first["head"][0]))
    assert (drawn["choke"]["flow"][-1], drawn["choke"]["head"][-1]) == pytest.approx((last["flow"][-1], last["head"][-1]))


def test_bad_input_is_named(feed):
    ask = {"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES}
    bad = [line(8000.0, 0.8), {"speed": 9000.0, "points": [{"flow": 1.0, "head": 1.0, "efficiency": 1.2}] * 3}]
    cases = [({"type": "other"}, "invalid_option"), ({"stream": "S9"}, "safety_need_results"), ({"lines": LINES[:1]}, "compressor_map_points"),
             ({"lines": [LINES[0], LINES[0]]}, "compressor_map_points"), ({"lines": bad}, "compressor_map_points"),
             ({"lines": None}, "compressor_map_points"), ({"speed": None}, "out_of_range"), ({"reference": 3}, "invalid_option"),
             ({"reference": {"temperature": 300.0}}, "out_of_range"), ({"type": "speed", "pressure": 1e5}, "out_of_range")]
    for change, code in cases:
        r = compressor_map(feed, {**ask, **change})
        assert not r["ok"] and codes(r) == [code], change
    liquid = gas(T=80.0, P=5e6)  # liquid nitrogen and methane
    assert codes(compressor_map(liquid, ask)) == ["compressor_map_gas"]


def test_json_is_strict(feed):
    text = compressor_map_json(json.dumps(feed), json.dumps({"type": "rate", "stream": "S1", "speed": 10000.0, "lines": LINES}))
    assert json.loads(text, parse_constant=lambda c: pytest.fail(c))["ok"]


def test_ecalc_map():
    from opd_engine.runtime import compressor_catalog_json

    record = json.loads(compressor_catalog_json("{}"))["records"][0]
    assert record["id"] == "ecalc-advanced"
    table = CompressorMap(record["lines"])
    assert list(table.speeds) == record["speed_range"]
    lo, hi = table.lines
    assert lo.surge == 3000/3600
    assert hi.choke == 6500/3600
    assert lo.head(3500/3600) == pytest.approx(8000*9.80665)
    assert hi.efficiency(5000/3600) == pytest.approx(.74)
    # Typed again from the source (m3/h, m, -).
    assert [[(round(p["flow"] * 3600), round(p["head"] / 9.80665), p["efficiency"]) for p in x["points"]] for x in record["lines"]] == [
        [(3000, 8500, .72), (3500, 8000, .75), (4000, 7500, .74), (4500, 6500, .7)],
        [(4100, 16500, .72), (4600, 16000, .73), (5000, 15500, .74), (5500, 14500, .74), (6000, 13500, .72), (6500, 12000, .7)]]
