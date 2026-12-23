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
