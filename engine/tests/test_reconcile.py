"""Measurement reconciliation and gross error tests (T292)."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from opd_engine.runtime import reconcile, reconcile_json

Q = lambda v, u: {"value": v, "unit": u}  # noqa: E731


def mixer(h=(1000.0, 3000.0, None), flows=(1.0, 2.0, 3.0), duty=False):
    """FEED-1 and FEED-2 into M-1 (S1, S2), S3 to PROD-1; enthalpies per kg fixed by the run."""
    h3 = h[2] if h[2] is not None else (flows[0] * h[0] + flows[1] * h[1]) / flows[2]
    streams = [{"id": "S1", "from": {"unit": "FEED-1", "port": "out"}, "to": {"unit": "M-1", "port": "in1"}},
               {"id": "S2", "from": {"unit": "FEED-2", "port": "out"}, "to": {"unit": "M-1", "port": "in2"}},
               {"id": "S3", "from": {"unit": "M-1", "port": "out"}, "to": {"unit": "PROD-1", "port": "in"}}]
    hs = (h[0], h[1], h3)
    return {"units": [{"id": "FEED-1", "type": "feed"}, {"id": "FEED-2", "type": "feed"}, {"id": "M-1", "type": "mixer"}, {"id": "PROD-1", "type": "product"}],
            "streams": streams,
            "results": {"streams": {f"S{k + 1}": {"mass_flow": Q(f, "kg/s"), "enthalpy_flow": Q(f * hh, "W")} for k, (f, hh) in enumerate(zip(flows, hs))},
                        "units": {"M-1": {"duty": Q(0.0, "W")} if duty else {}}}}


def ok(doc, **request):
    result = reconcile(doc, request)
    assert result["ok"], result["issues"]
    return result


def rows(result):
    return {r["id"]: r for r in result["reconciliation"]["measured"]}


def test_one_mass_balance_by_hand():
    """g = [1, 1, −1]: the imbalance is shared in proportion to each variance."""
    y, s = np.array([1.1, 2.0, 3.0]), np.array([0.05, 0.1, 0.1])
    result = ok(mixer(), energy=False, measurements={f"S{k + 1}": {"value": y[k], "sigma": s[k]} for k in range(3)})
    g = np.array([1.0, 1.0, -1.0])
    r = g @ y
    adjust = -(s ** 2) * g * r / (g @ (s ** 2 * g))
    found = rows(result)
    for k in range(3):
        assert found[f"S{k + 1}"]["reconciled"]["value"] == pytest.approx(y[k] + adjust[k])
    gamma = r ** 2 / (g @ (s ** 2 * g))
    assert result["values"]["global_test"]["value"] == pytest.approx(gamma)
    assert result["values"]["degrees_of_freedom"]["value"] == 1
    # One constraint: every measurement test equals √γ.
    assert all(f["z"]["value"] == pytest.approx(math.sqrt(gamma)) for f in found.values())


def test_gross_error_is_flagged():
    result = ok(mixer(), energy=False, measurements={"S1": {"value": 1.5, "sigma": 0.01}, "S2": {"value": 2.0, "sigma": 0.01},
                                                     "S3": {"value": 3.0, "sigma": 0.01}})
    assert result["values"]["p_value"]["value"] < 0.05
    assert [i["code"] for i in result["issues"]] == ["reconcile_gross_error"]


def test_unmeasured_flow_is_estimated_and_no_redundancy_is_said():
    result = ok(mixer(), energy=False, measurements={"S1": {"value": 1.0, "sigma": 0.05}, "S2": {"value": 2.0, "sigma": 0.1}})
    est = {e["id"]: e for e in result["reconciliation"]["unmeasured"]}
    assert est["S3"]["observable"] and est["S3"]["estimate"]["value"] == pytest.approx(3.0)
    assert not any(r["redundant"] for r in result["reconciliation"]["measured"])
    assert "reconcile_no_redundancy" in {i["code"] for i in result["issues"]}


def test_the_energy_balance_of_an_adiabatic_mixer_adds_redundancy():
    """With one flow unmeasured the mass balance alone has no redundancy; the energy balance gives one."""
    doc = mixer(h=(1000.0, 3000.0, None))
    meas = {"S1": {"value": 1.05, "sigma": 0.05}, "S2": {"value": 2.0, "sigma": 0.05}}
    without, with_energy = ok(doc, energy=False, measurements=meas), ok(doc, energy=True, measurements=meas)
    assert without["values"]["degrees_of_freedom"]["value"] == 0
    assert with_energy["values"]["degrees_of_freedom"]["value"] == 1
    found = rows(with_energy)
    # Both balances: m1 + m2 = m3 and 1000 m1 + 3000 m2 = h3 m3 with h3 = 7000/3, so 1000 m1 = 500 m2... m2 = 2 m1.
    assert found["S2"]["reconciled"]["value"] == pytest.approx(2 * found["S1"]["reconciled"]["value"])


def test_a_measured_duty_and_unobservable_flows():
    doc = mixer(duty=True)
    result = ok(doc, measurements={"S1": {"value": 1.0, "sigma": 0.05}}, duties={"M-1": {"value": 0.0, "sigma": 10.0}})
    assert {e["id"]: e["observable"] for e in result["reconciliation"]["unmeasured"]} == {"S2": True, "S3": True}
    alone = ok(mixer(duty=True), measurements={"S1": {"value": 1.0, "sigma": 0.05}})
    assert "reconcile_unobservable" in {i["code"] for i in alone["issues"]}


def test_a_solved_plant_measured_exactly_needs_no_adjustment():
    pytest.importorskip("thermo")
    from opd_engine.runtime import simulate

    doc = simulate(json.loads((Path(__file__).parents[2] / "examples" / "hda-recycle-loop.opd.json").read_text()))["document"]
    flows = doc["results"]["streams"]
    meas = {s: {"value": flows[s]["mass_flow"]["value"], "sigma": 0.02 * flows[s]["mass_flow"]["value"]} for s in flows}
    result = ok(doc, measurements=meas)
    assert result["values"]["global_test"]["value"] < 1e-9
    assert all(abs(r["adjustment"]["value"]) < 1e-6 * r["measured"]["value"] for r in result["reconciliation"]["measured"])
    # Duties come back from the energy balances.
    est = {e["id"]: e["estimate"]["value"] for e in result["reconciliation"]["unmeasured"]}
    h1 = doc["results"]["units"]["H-1"]["duty"]["value"]
    assert est["H-1"] == pytest.approx(h1, rel=1e-6)
    out = json.loads(reconcile_json(json.dumps(doc), json.dumps({"measurements": meas})))
    assert out["ok"]


@pytest.mark.parametrize("example", ["benzene-toluene-rigorous-column", "ethane-cracking-pfr", "hda-benzene-plant-template"])
def test_columns_and_reactors_are_not_taken_as_adiabatic(example):
    """The heat of a column or a reaction is unknown, not zero: exact measurements stay as they are."""
    pytest.importorskip("thermo")
    from opd_engine.runtime import simulate

    doc = simulate(json.loads((Path(__file__).parents[2] / "examples" / f"{example}.opd.json").read_text()))["document"]
    flows = {s: r["mass_flow"]["value"] for s, r in doc["results"]["streams"].items() if r["mass_flow"]["value"] > 0}
    result = ok(doc, measurements={s: {"value": f, "sigma": 0.02 * f} for s, f in flows.items()})
    assert result["values"]["global_test"]["value"] < 1e-3
    if example.startswith("benzene"):
        column = doc["results"]["units"]["T-1"]
        heat = {e["id"]: e["estimate"]["value"] for e in result["reconciliation"]["unmeasured"]}["T-1"]
        assert heat == pytest.approx(column["condenser_duty"]["value"] + column["reboiler_duty"]["value"], rel=1e-3)


@pytest.mark.parametrize("request_, code", [
    ({}, "reconcile_need_measurements"),
    ({"measurements": {"S9": {"value": 1, "sigma": 1}}}, "invalid_option"),
    ({"measurements": {"S1": {"value": 1, "sigma": 0}}}, "out_of_range"),
    ({"measurements": {"S1": {"value": 1, "sigma": 1}}, "confidence": 2}, "out_of_range"),
])
def test_invalid(request_, code):
    result = reconcile(mixer(), request_)
    assert not result["ok"] and result["issues"][0]["code"] == code
    assert reconcile({**mixer(), "results": {}}, {"measurements": {"S1": {"value": 1, "sigma": 1}}})["issues"][0]["code"] == "reconcile_need_results"
