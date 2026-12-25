"""The dynamic simulation started from solved flowsheets (T471, T485, T487, T490)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.dynamic_plant import dynamic_plant  # noqa: E402
from test_distillation_column import ENGINE, column_doc, q  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
COLUMN = {"T-1": {"stage_holdup": 200, "stage_time": 5, "drum_diameter": 2, "drum_length": 3, "sump_diameter": 2, "sump_length": 3}}


def example(name):
    return json.loads((EXAMPLES / name).read_text())


def ask(doc, ok=True, errors=1e-5, **request):
    r = dynamic_plant(doc, request, ENGINE)
    codes = [i.code for i in r["issues"]]
    assert r["ok"] == ok, codes
    if ok:
        assert r["values"]["material_error"]["value"] < errors and r["values"]["energy_error"]["value"] < errors
    return r if ok else codes


def ends(r, key):
    v = r["columns"][key]["values"]
    return v[0], v[-1]


def test_drum_rests_and_moves():
    doc, unit = example("flash-drum.opd.json"), {"F-101": {"diameter": 1.2, "length": 3}}
    steady = ENGINE.simulate(doc).document["results"]["streams"]
    r = ask(doc, units=unit, duration=600)
    assert not r["issues"]
    for sid in steady:
        for value in ends(r, f"stream:{sid}:flow"):
            assert value == pytest.approx(steady[sid]["molar_flow"]["value"], rel=1e-6)
    r = ask(doc, units=unit, duration=3000, outlets={"S2": {"kind": "valve", "pressure_behind": 5e4}, "S3": {"kind": "valve", "pressure_behind": 5e4}},
            controllers=[{"measure": "unit:F-101:level", "output": "outlet:F-101:liquid", "gain": -1, "integral_time": 100},
                         {"measure": "unit:F-101:pressure", "output": "outlet:F-101:vapor", "gain": -1e-5, "integral_time": 30, "derivative_time": 2}],
            changes=[{"target": "feed:S1:flow", "value": 120, "time": 10}, {"target": "setpoint:1", "value": 1.1e5, "ramp": 60, "time": 1500}])
    assert ends(r, "unit:F-101:pressure") == pytest.approx((101325, 1.1e5), rel=1e-4)
    assert ends(r, "unit:F-101:level") == pytest.approx((1.5, 1.5), abs=1e-3)
    # the end is the steady state of the drum at the new feed: pressure 1.1 bar and the duty of before
    doc["streams"][0]["state"]["molar_flow"]["value"] = 120
    drum = next(u for u in doc["units"] if u["id"] == "F-101")
    duty = ENGINE.simulate(example("flash-drum.opd.json")).document["results"]["units"]["F-101"]["duty"]
    drum["specs"] = {"pressure": q(1.1e5, "Pa"), "duty": duty}
    after = ENGINE.simulate(doc).document["results"]["streams"]
    assert ends(r, "stream:S2:flow")[1] == pytest.approx(after["S2"]["molar_flow"]["value"], rel=2e-3)
    assert ends(r, "unit:F-101:temperature")[1] == pytest.approx(after["S2"]["temperature"]["value"], abs=0.02)


def test_column_goes_to_the_steady_state_of_the_solver():
    doc = column_doc(N=14, feed_stage=7, R=2.0, D=40.0)
    r = ask(doc, units=COLUMN, duration=3600 * 6, changes=[{"target": "unit:T-1:duty", "value": 3.6e6, "time": 60}])
    D = ends(r, "stream:S2:flow")[1]
    after = ENGINE.simulate(column_doc(N=14, feed_stage=7, R=80.0 / D, D=D)).document["results"]
    assert after["units"]["T-1"]["reboiler_duty"]["value"] == pytest.approx(3.6e6, rel=1e-4)
    for sid in ("S2", "S3"):
        assert ends(r, f"stream:{sid}:x:benzene")[1] == pytest.approx(after["streams"][sid]["mole_fractions"]["benzene"], abs=2e-4)
    assert ends(r, "unit:T-1:bottom_temperature")[1] == pytest.approx(after["units"]["T-1"]["bottom_temperature"]["value"], abs=0.01)


def test_condenser_sets_the_pressure():
    """T479, T480: with a colder coolant the pressure falls until UA (T_drum - T_c) is the heat to remove."""
    moving = {"T-1": {**COLUMN["T-1"], "condenser_UA": 2e5, "vapour_volume": 40, "reboiler_UA": 1e5, "wall_heat_capacity": 5e6}}
    doc = column_doc(N=14, feed_stage=7, R=2.0, D=40.0)
    r = ask(doc, units=moving, duration=3600 * 6, changes=[{"target": "unit:T-1:coolant_temperature", "value": 345, "time": 60}])
    before, after = ends(r, "unit:T-1:pressure")
    assert before == pytest.approx(150000) and 0.8 * before < after < 0.9 * before
    D = ends(r, "stream:S2:flow")[1]
    doc = column_doc(N=14, feed_stage=7, R=80.0 / D, D=D, P=after)
    doc["streams"][0]["state"]["pressure"] = q(150000.0, "Pa")  # the feed keeps its enthalpy
    steady = ENGINE.simulate(doc).document["results"]
    assert steady["units"]["T-1"]["bottom_temperature"]["value"] == pytest.approx(ends(r, "unit:T-1:bottom_temperature")[1], abs=0.02)
    drum = steady["streams"]["S2"]["temperature"]["value"]
    assert 2e5 * (drum - 345) == pytest.approx(-steady["units"]["T-1"]["condenser_duty"]["value"], rel=5e-3)


def test_exchanger_and_reactor_examples():
    doc = example("toluene-cooler-shell-and-tube.opd.json")
    r = ask(doc, units={"E-101": {"hot_volume": 0.1, "cold_volume": 0.15, "wall_heat_capacity": 3e5, "cells": 6}}, duration=600, changes=[{"target": "feed:S1:temperature", "value": 380, "time": 10}])
    low, high = ends(r, "unit:E-101:hot_temperature")
    assert low == pytest.approx(ENGINE.simulate(doc).document["results"]["streams"]["S3"]["temperature"]["value"], abs=1e-6) and 2 < high - low < 4
    r = ask(example("ethane-cracking-pfr.opd.json"), units={"R-1": {"cells": 12}}, duration=3, changes=[{"target": "feed:S1:flow", "value": 5.5, "time": 0.2}])
    x = ends(r, "stream:S2:x:ethylene")
    assert x[1] < x[0]  # less time in the reactor
    assert any(i.code == "inventory_difference" for i in r["issues"])  # twelve cells convert less than plug flow, and the app says so


RECYCLE = {"format": "opd-flowsheet", "version": "0.1", "name": "c", "thermo": {"package": "IDEAL"},
           "components": [{"id": "a", "name": "o-Xylene", "cas": "95-47-6"}, {"id": "b", "name": "m-Xylene", "cas": "108-38-3"}],
           "units": [{"id": "F", "type": "feed"}, {"id": "M", "type": "mixer"}, {"id": "R", "type": "cstr", "specs": {"volume": q(2.0, "m3"), "temperature": q(330.0, "K")},
                      "options": {"phase": "liquid", "reactions": [{"stoichiometry": {"a": -1, "b": 1}, "k0": 1e9, "Ea": 76000.0, "orders": {"a": 1}}]}},
                     {"id": "H", "type": "heater", "specs": {"temperature": q(320.0, "K")}}, {"id": "S", "type": "splitter", "specs": {"split_out1": q(0.3, "1")}}, {"id": "P", "type": "product"}],
           "streams": [{"id": "f", "from": {"unit": "F", "port": "out"}, "to": {"unit": "M", "port": "in1"},
                        "state": {"temperature": q(320.0, "K"), "pressure": q(2e5, "Pa"), "molar_flow": q(10.0, "mol/s"), "mole_fractions": {"a": 1.0, "b": 0.0}}},
                       {"id": "m", "from": {"unit": "M", "port": "out"}, "to": {"unit": "R", "port": "in"}}, {"id": "r", "from": {"unit": "R", "port": "out"}, "to": {"unit": "H", "port": "in"}},
                       {"id": "h", "from": {"unit": "H", "port": "out"}, "to": {"unit": "S", "port": "in"}},
                       {"id": "rec", "from": {"unit": "S", "port": "out1"}, "to": {"unit": "M", "port": "in2"},
                        "state": {"temperature": q(320.0, "K"), "pressure": q(2e5, "Pa"), "molar_flow": q(4.0, "mol/s"), "mole_fractions": {"a": 0.5, "b": 0.5}}},
                       {"id": "p", "from": {"unit": "S", "port": "out2"}, "to": {"unit": "P", "port": "in"}}]}
JACKET = {"UA": 3000.0, "coolant_temperature": 300.0, "coolant_heat_capacity": 1e6, "coolant_capacity_flow": 5000.0}


def test_reactor_with_recycle_jacket_and_control():
    r = ask(RECYCLE, units={"R": JACKET}, streams={"p": {"model": "tank", "diameter": 1.5, "length": 3}}, duration=7200, changes=[{"target": "feed:f:temperature", "value": 330, "time": 60, "ramp": 300}],
            controllers=[{"measure": "unit:R:temperature", "output": "unit:R:coolant_temperature", "gain": 3, "integral_time": 600, "derivative_time": 60, "lower": 280, "upper": 330, "dead_time": 20, "sensor_time": 10}])
    assert not r["issues"] and ends(r, "unit:R:temperature") == pytest.approx((330, 330), abs=1e-3)
    assert max(r["columns"]["unit:R:temperature"]["values"]) > 330.3 and ends(r, "output:0")[1] < 295
    x, y = (r["columns"][f"stream:{s}:x:b"]["values"] for s in ("p", "p'"))
    assert max(y) < max(x)  # the tank evens the product out


def test_settling_first():
    """The coarse reactor is not at rest with the flowsheet's numbers; after settling it is."""
    r = ask(example("ethane-cracking-pfr.opd.json"), units={"R-1": {"cells": 8}}, duration=1, settle=2)
    assert not [i for i in r["issues"] if i.code in ("inventory_difference", "inventory_drift")]
    low, high = ends(r, "stream:S2:x:ethylene")
    assert high == pytest.approx(low, abs=1e-6)


@pytest.mark.parametrize("request_, code", [
    ({"units": {}}, "inventory_needed"), ({"units": {"F": {}}}, "inventory_unit"), ({"units": {"R": {}}, "streams": {"p": {"model": "x"}}}, "inventory_stream"),
    ({"units": {"R": {}}, "changes": [{"target": "nothing", "value": 1, "time": 0}]}, "inventory_key"), ({"units": {"R": {}}, "outlets": {"f": {}}}, "inventory_outlet"),
    ({"units": {"R": {"UA": 100}}}, "missing_value"), ({"units": {"R": {"fill": 2}}}, "out_of_range"),
    ({"units": {"R": {}}, "outlets": {"r": {"kind": "valve", "pressure_behind": 3e5}}}, "inventory_valve"),
])
def test_requests_that_cannot_run(request_, code):
    assert ask(RECYCLE, ok=False, duration=10, **request_) == [code]


def test_vessel_fills_up():
    r = ask(RECYCLE, units={"R": {"fill": 0.9}}, outlets={"r": {"kind": "flow"}}, duration=1e5, changes=[{"target": "feed:f:flow", "value": 20, "time": 0}])
    assert r["stopped"] == "inventory_full" and r["values"]["end_time"]["value"] < 1e4
    assert ends(r, "unit:R:filled")[1] == pytest.approx(1, abs=1e-5)  # T1271: the end of the step was up to 3 % above full


REQUESTS = json.loads((Path(__file__).parent / "data" / "dynamic_plant_requests.json").read_text())


@pytest.mark.parametrize("entry", REQUESTS, ids=[e["file"].split(".")[0] for e in REQUESTS])
def test_requests_of_the_web_app(entry):
    """The file is written by `web/src/analysis/dynamicPlant.test.tsx`; its keys must exist here."""
    ask(example(entry["file"]), **entry["request"])


def test_answer_is_json():
    from opd_engine.runtime import dynamic_plant_json

    entry = REQUESTS[0]
    r = json.loads(dynamic_plant_json(json.dumps(example(entry["file"])), json.dumps(entry["request"])))
    assert r["ok"] and r["columns"]["time"]["values"][-1] == 1200
