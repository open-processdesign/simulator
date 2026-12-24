"""Response of a flowsheet over time (T159F2)."""

import copy
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import dynamics, dynamics_json, simulate

EXAMPLES = Path(__file__).parents[2] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.opd.json").read_text())


def var(kind, id_, field):
    return {"kind": kind, "id": id_, "field": field}


def col(r, name):
    return r["columns"][name]["values"]


def codes(r):
    return [i["code"] for i in r["issues"]]


FLASH = example("flash-drum")
FEED = next(s for s in FLASH["streams"] if s.get("state"))["id"]
FLOW = var("stream", FEED, "molar_flow")
F0 = next(s for s in FLASH["streams"] if s["id"] == FEED)["state"]["molar_flow"]["value"]


def ask(**changes):
    return {"vessels": [{"stream": FEED, "residence_time": 100.0}], "changes": [{"variable": FLOW, "value": 1.5 * F0}],
            "outputs": [FLOW], "duration": 500.0, "steps": 50, **changes}


def test_one_vessel_is_a_first_order_lag():
    r = dynamics(FLASH, ask())
    assert r["ok"] and not r["issues"]
    for t, f in zip(col(r, "time"), col(r, "output_0")):
        assert f == pytest.approx(F0 * (1.5 - 0.5 * math.exp(-t / 100)), rel=1e-9)


def test_change_waits_for_its_time():
    r = dynamics(FLASH, ask(changes=[{"variable": FLOW, "value": 1.5 * F0, "time": 200.0}]))
    values = col(r, "output_0")
    assert values[:21] == pytest.approx([F0] * 21)
    assert values[-1] == pytest.approx(F0 * (1.5 - 0.5 * math.exp(-3)), rel=1e-9)


def two_in_series():
    """FEED → heater (no duty) → product, with a vessel on both streams."""
    doc = {k: v for k, v in copy.deepcopy(FLASH).items() if k not in ("results", "study", "layout")}
    feed = next(s for s in doc["streams"] if s["id"] == FEED)
    doc["units"] = [u for u in doc["units"] if u["id"] == feed["from"]["unit"]] + [
        {"id": "H", "type": "heater", "specs": {"duty": {"value": 0.0, "unit": "W"}, "pressure_drop": {"value": 0.0, "unit": "Pa"}}},
        {"id": "END", "type": "product"}]
    feed["to"] = {"unit": "H", "port": "in"}
    doc["streams"] = [feed, {"id": "OUT", "from": {"unit": "H", "port": "out"}, "to": {"unit": "END", "port": "in"}}]
    return doc


def test_two_vessels_in_series():
    """Equal lags in series: 1 − (1 + t/τ) e^(−t/τ), of second order in the step."""
    out = var("stream", "OUT", "molar_flow")
    vessels = [{"stream": s, "residence_time": 100.0} for s in (FEED, "OUT")]
    worst = []
    for steps in (50, 100):
        r = dynamics(two_in_series(), ask(vessels=vessels, outputs=[out], steps=steps))
        assert r["ok"], r["issues"]
        worst.append(max(abs(f / F0 - 1.5 + 0.5 * (1 + t / 100) * math.exp(-t / 100)) for t, f in zip(col(r, "time"), col(r, "output_0"))))
    assert worst[0] < 1e-3 and worst[1] < worst[0] / 3


def test_recycle_reaches_the_new_steady_state():
    doc = example("hda-recycle-loop")
    toluene = next(s for s in doc["streams"] if s["from"]["unit"] == "FEED-1")
    new = 1.1 * toluene["state"]["molar_flow"]["value"]
    product = next(s["id"] for s in doc["streams"] if s["to"]["unit"] == "PROD-2")
    recycle = next(s["id"] for s in doc["streams"] if s["from"]["unit"] == "C-1")
    change = {"variable": var("stream", toluene["id"], "molar_flow"), "value": new}
    outputs = [var("stream", s, f) for s, f in ((product, "molar_flow"), (recycle, "molar_flow"), (recycle, "temperature"))]
    r = dynamics(doc, {"vessels": [{"stream": recycle, "residence_time": 60.0}], "changes": [change], "outputs": outputs,
                       "duration": 1800.0, "steps": 60})
    assert r["ok"], r["issues"]
    toluene["state"]["molar_flow"]["value"] = new
    steady = simulate(doc)["document"]["results"]["streams"]
    for k, v in enumerate(outputs):
        assert col(r, f"output_{k}")[-1] == pytest.approx(steady[v["id"]][v["field"]]["value"], rel=2e-4)


def test_controller_returns_to_the_setpoint():
    """Temperature behind a heater with hold-up, held by the duty while the feed gets colder."""
    doc = two_in_series()
    doc["units"][1]["specs"]["duty"]["value"] = 5e4
    T0 = next(s for s in doc["streams"] if s["id"] == FEED)["state"]["temperature"]["value"]
    out = var("stream", "OUT", "temperature")
    request = ask(vessels=[{"stream": "OUT", "residence_time": 100.0}], outputs=[out],
                  changes=[{"variable": var("stream", FEED, "temperature"), "value": T0 - 10}], duration=3000.0, steps=150)
    free, held = dynamics(doc, request), dynamics(doc, {**request, "controllers": [
        {"measure": out, "manipulate": var("unit", "H", "duty"), "gain": 5e4, "integral_time": 100.0}]})
    assert free["ok"] and held["ok"], held["issues"]
    start = col(free, "output_0")[0]
    assert col(free, "output_0")[-1] < start - 1
    assert col(held, "output_0")[-1] == pytest.approx(start, abs=0.01)
    assert min(col(held, "output_0")) > col(free, "output_0")[-1]
    assert col(held, "manipulated_0")[-1] > 5e4 and held["setpoints"] == [pytest.approx(start)]
    limited = dynamics(doc, {**request, "controllers": [
        {"measure": out, "manipulate": var("unit", "H", "duty"), "gain": 5e4, "integral_time": 100.0, "upper": 6e4}]})
    assert max(col(limited, "manipulated_0")) == 6e4


def test_stops_where_the_flowsheet_fails():
    drum = next(u["id"] for u in FLASH["units"] if u["type"] == "flash")
    r = dynamics(FLASH, ask(changes=[{"variable": var("unit", drum, "pressure"), "value": -1.0, "time": 100.0}]))
    assert r["ok"] and codes(r) == ["dynamics_stopped"]
    assert len(col(r, "time")) == len(col(r, "output_0")) == 11


@pytest.mark.parametrize("change", [
    {"vessels": []}, {"vessels": [{"stream": "nope", "residence_time": 1.0}]}, {"vessels": [{"stream": FEED, "residence_time": 0}]},
    {"changes": [{"variable": var("stream", "nope", "molar_flow"), "value": 1.0}]},
    {"changes": [{"variable": FLOW, "value": 1.0, "time": 600.0}]}, {"outputs": [var("unit", "nope", "duty")]},
    {"controllers": [{"measure": FLOW, "manipulate": FLOW, "gain": 1.0}]}, {"duration": -1}, {"steps": 5}])
def test_refusals(change):
    r = json.loads(dynamics_json(json.dumps(FLASH), json.dumps(ask(**change))))
    assert not r["ok"] and codes(r) == ["dynamics_request"] and r["issues"][0]["params"]["detail"]


def test_coarse_steps_are_flagged():
    assert codes(dynamics(FLASH, ask(vessels=[{"stream": FEED, "residence_time": 5.0}]))) == ["dynamics_coarse"]


# T232–T238: controller extensions, ramps and response measures.

def heaters_in_series(duty1=5e4, duty2=0.0):
    """FEED → H1 → MID → H2 → OUT → END."""
    doc = two_in_series()
    doc["units"] = [doc["units"][0], {"id": "H1", "type": "heater", "specs": {"duty": {"value": duty1, "unit": "W"}, "pressure_drop": {"value": 0.0, "unit": "Pa"}}},
                    {"id": "H2", "type": "heater", "specs": {"duty": {"value": duty2, "unit": "W"}, "pressure_drop": {"value": 0.0, "unit": "Pa"}}},
                    {"id": "END", "type": "product"}]
    feed = doc["streams"][0]
    feed["to"] = {"unit": "H1", "port": "in"}
    doc["streams"] = [feed, {"id": "MID", "from": {"unit": "H1", "port": "out"}, "to": {"unit": "H2", "port": "in"}},
                      {"id": "OUT", "from": {"unit": "H2", "port": "out"}, "to": {"unit": "END", "port": "in"}}]
    return doc


T_FEED = var("stream", FEED, "temperature")
T_MID, T_OUT = var("stream", "MID", "temperature"), var("stream", "OUT", "temperature")
COLDER = [{"variable": T_FEED, "value": next(s for s in FLASH["streams"] if s["id"] == FEED)["state"]["temperature"]["value"] - 10}]


def test_sensor_lag_and_delay_follow_the_output():
    """With no gain the controller only measures: a dead time of two steps, then a first-order filter."""
    vessels = [{"stream": "OUT", "residence_time": 100.0}]
    r = dynamics(two_in_series(), ask(vessels=vessels, outputs=[var("stream", "OUT", "molar_flow")], controllers=[
        {"measure": var("stream", "OUT", "molar_flow"), "manipulate": var("unit", "H", "duty"), "gain": 0.0,
         "measurement_time": 30.0, "measurement_delay": 20.0}]))
    assert r["ok"], r["issues"]
    y, seen, dt = col(r, "output_0"), col(r, "measured_0"), 10.0
    filtered = y[0]
    for k in range(1, len(y)):
        delayed = y[k - 2] if k - 2 >= 1 else y[0]
        filtered += (1 - math.exp(-dt / 30.0)) * (delayed - filtered)
        assert seen[k] == pytest.approx(filtered, rel=1e-12)
    assert col(r, "manipulated_0") == [0.0] * len(y)


def test_actuator_lag_rate_limit_and_feedforward():
    doc = heaters_in_series()
    base = {"vessels": [{"stream": "OUT", "residence_time": 100.0}], "changes": COLDER, "outputs": [T_OUT, T_FEED],
            "duration": 600.0, "steps": 60}
    # Feedforward only: the duty follows the feed temperature at once.
    ff = dynamics(doc, {**base, "controllers": [{"measure": T_OUT, "manipulate": var("unit", "H1", "duty"), "gain": 0.0,
                                                 "feedforward": {"measure": T_FEED, "gain": -2000.0}}]})
    assert ff["ok"], ff["issues"]
    d0 = col(ff, "output_1")[0]
    for d, u in zip(col(ff, "output_1"), col(ff, "manipulated_0")):
        assert u == pytest.approx(5e4 - 2000.0 * (d - d0), rel=1e-12)
    # Through an actuator with a lag and a rate limit the duty moves no faster than 50 W/s.
    slow = dynamics(doc, {**base, "controllers": [{"measure": T_OUT, "manipulate": var("unit", "H1", "duty"), "gain": 0.0,
                                                   "feedforward": {"measure": T_FEED, "gain": -2000.0},
                                                   "actuator_time": 60.0, "rate_limit": 50.0}]})
    moves = [b - a for a, b in zip(col(slow, "manipulated_0"), col(slow, "manipulated_0")[1:])]
    assert max(moves) <= 50.0 * 10.0 + 1e-6 and max(moves) > 0
    assert col(slow, "manipulated_0")[-1] < col(ff, "manipulated_0")[-1]


def test_cascade_master_moves_the_inner_setpoint():
    doc = heaters_in_series()
    request = {"vessels": [{"stream": "MID", "residence_time": 50.0}, {"stream": "OUT", "residence_time": 200.0}],
               "changes": COLDER, "outputs": [T_OUT, T_MID], "duration": 4000.0, "steps": 200,
               "controllers": [{"measure": T_MID, "manipulate": var("unit", "H1", "duty"), "gain": 1e4, "integral_time": 60.0,
                                "master": {"measure": T_OUT, "gain": 0.5, "integral_time": 300.0}}]}
    r = dynamics(doc, request)
    assert r["ok"], r["issues"]
    start = col(r, "output_0")[0]
    assert col(r, "output_0")[-1] == pytest.approx(start, abs=0.05)
    inner = col(r, "setpoint_0")
    assert inner[0] == pytest.approx(col(r, "output_1")[0]) and abs(inner[-1] - inner[0]) < 0.5
    assert col(r, "manipulated_0")[-1] > 5e4
    with pytest.raises(AssertionError):
        assert dynamics(doc, {**request, "controllers": [{**request["controllers"][0], "setpoint": 300.0}]})["ok"]


def test_split_range_moves_the_second_heater_only_after_the_first_is_full():
    doc = heaters_in_series()
    ranges = [{"manipulate": var("unit", "H1", "duty"), "signal_low": 0.0, "signal_high": 0.5, "value_low": 0.0, "value_high": 1e5},
              {"manipulate": var("unit", "H2", "duty"), "signal_low": 0.5, "signal_high": 1.0, "value_low": 0.0, "value_high": 1e5}]
    r = dynamics(doc, {"vessels": [{"stream": "OUT", "residence_time": 100.0}],
                       "changes": COLDER, "outputs": [T_OUT],
                       "duration": 3000.0, "steps": 150,
                       "controllers": [{"measure": T_OUT, "ranges": ranges, "gain": 0.02, "integral_time": 100.0}]})
    assert r["ok"], r["issues"]
    signal, first, second = col(r, "manipulated_0"), col(r, "range_0_0"), col(r, "range_0_1")
    assert signal[0] == pytest.approx(0.25)
    assert max(signal) > 0.5 and max(second) > 0
    for s, a, b in zip(signal, first, second):
        assert 0 <= s <= 1
        assert b == 0 or a == pytest.approx(1e5)
    assert col(r, "output_0")[-1] == pytest.approx(col(r, "output_0")[0], abs=0.05)
    bad = dynamics(doc, {"vessels": [{"stream": "OUT", "residence_time": 100.0}], "changes": COLDER, "outputs": [T_OUT],
                         "duration": 300.0, "steps": 30, "controllers": [{"measure": T_OUT, "ranges": [
                             {**ranges[0], "value_low": 6e4}, ranges[1]], "gain": 0.02}]})
    assert not bad["ok"] and "outside its range" in bad["issues"][0]["params"]["detail"]


def test_ramp_follows_the_first_order_response_to_a_ramp():
    """Inflow ramping from F0 to 1.5 F0 over R into one vessel: F0 + a (t − τ (1 − e^(−t/τ))) while it ramps."""
    R, tau = 200.0, 100.0
    r = dynamics(FLASH, ask(changes=[{"variable": FLOW, "value": 1.5 * F0, "time": 0.0, "ramp": R}], duration=500.0, steps=50))
    assert r["ok"], r["issues"]
    a = 0.5 * F0 / R
    for t, f in zip(col(r, "time"), col(r, "output_0")):
        if t <= R:
            assert f == pytest.approx(F0 + a * (t - tau * (1 - math.exp(-t / tau))), rel=1e-9)
        else:
            at_end = F0 + a * (R - tau * (1 - math.exp(-R / tau)))
            assert f == pytest.approx(1.5 * F0 - (1.5 * F0 - at_end) * math.exp(-(t - R) / tau), rel=1e-9)


def test_response_measures():
    r = dynamics(FLASH, ask(duration=1000.0, steps=100))
    m = r["metrics"][0]
    y, t = col(r, "output_0"), col(r, "time")
    assert m["final"]["value"] == y[-1] and m["overshoot"]["value"] == 0.0
    assert m["max_deviation"]["value"] == pytest.approx(y[-1] - F0)
    # First-order lag: within 2 % of the change after τ ln 50 ≈ 391 s.
    assert 380 <= m["settling_time"]["value"] <= 410
    # ∫ (y_final − y) dt = 0.5 F0 [τ (1 − e^(−T/τ)) − T e^(−T/τ)], by trapezoids on 100 steps.
    exact = 0.5 * F0 * (100 * (1 - math.exp(-10)) - 1000 * math.exp(-10))
    assert m["iae"]["value"] == pytest.approx(exact, rel=2e-3)


def test_rows_are_reported_while_it_runs(monkeypatch):
    monkeypatch.setattr("opd_engine.dynamics.PROGRESS_INTERVAL", 0.0)
    events = []
    doc, request = json.dumps(example("flash-drum")), ask(steps=10)
    answer = json.loads(dynamics_json(doc, json.dumps(request), lambda text: events.append(json.loads(text))))
    assert answer == json.loads(dynamics_json(doc, json.dumps(request)))
    assert [(e["step"], e["steps"]) for e in events] == [(k, 10) for k in range(11)]
    for name, column in answer["columns"].items():  # the parts joined are the whole
        assert [v for e in events for v in e["columns"][name]["values"]] == column["values"]


def test_reports_wait_for_the_interval(monkeypatch):
    monkeypatch.setattr("opd_engine.dynamics.PROGRESS_INTERVAL", 1e9)
    events = []
    dynamics(example("flash-drum"), ask(steps=10), progress=events.append)
    assert [e["step"] for e in events] == [0]
