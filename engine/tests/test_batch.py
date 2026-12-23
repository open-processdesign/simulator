"""Batch reactor and simple batch distillation (T151A)."""

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import Flowsheet
from opd_engine.runtime import batch, batch_json

R = 8.314462618
ATM = 101325.0
CAS = {"nbutane": "106-97-8", "ibutane": "75-28-5", "ethane": "74-84-0", "ethylene": "74-85-1", "hydrogen": "1333-74-0",
       "benzene": "71-43-2", "toluene": "108-88-3", "ethanol": "64-17-5", "water": "7732-18-5"}
ISOM = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 0.01, "orders": {"nbutane": 1}}


def document(package, *names):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names], "thermo": {"package": package}}


def thermo(package, *names):
    return _Thermo(Flowsheet.model_validate({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [],
                                             "streams": [], **document(package, *names)}))


def reactor(**change):
    return {"type": "reactor", "charge": {"nbutane": 10.0}, "temperature": 400.0, "pressure": 2e5, "time": 100.0,
            "reactions": [ISOM], **change}


def column(result, name):
    return result["columns"][name]["values"]


def ok(result):
    assert result["ok"], result["issues"]
    return result


def test_first_order_isothermal_reactor():
    r = ok(batch(document("IDEAL", "nbutane", "ibutane"), reactor()))
    assert r["values"]["conversion_nbutane"]["value"] == pytest.approx(1 - math.exp(-1.0), rel=1e-6)
    assert column(r, "n_nbutane")[30] == pytest.approx(10 * math.exp(-0.5), rel=1e-6)
    assert column(r, "volume")[0] == pytest.approx(10 * R * 400 / 2e5, rel=1e-6)


def test_second_order_reactor_with_a_given_volume():
    # 1/c = 1/c0 + kt
    law = {**ISOM, "k0": 1e-3, "orders": {"nbutane": 2}}
    r = ok(batch(document("IDEAL", "nbutane", "ibutane"), reactor(volume=0.05, reactions=[law])))
    c0 = 10 / 0.05
    assert column(r, "n_nbutane")[-1] / 0.05 == pytest.approx(1 / (1 / c0 + 1e-3 * 100), rel=1e-6)
    assert column(r, "pressure")[0] == pytest.approx(c0 * R * 400, rel=1e-6)


def test_moles_change_pressure_or_volume():
    crack = {"stoichiometry": {"ethane": -1, "ethylene": 1, "hydrogen": 1}, "k0": 0.05, "orders": {"ethane": 1}}
    d = document("IDEAL", "ethane", "ethylene", "hydrogen")
    request = reactor(charge={"ethane": 1.0}, temperature=1000.0, time=400.0, reactions=[crack])
    v, p = (ok(batch(d, {**request, "constant": c})) for c in ("volume", "pressure"))
    X = 1 - math.exp(-20.0)
    assert column(v, "pressure")[-1] == pytest.approx(2e5 * (1 + X), rel=1e-6)
    assert column(p, "volume")[-1] == pytest.approx(column(p, "volume")[0] * (1 + X), rel=1e-6)
    # Heat supplied: ΔH at constant pressure, ΔU = ΔH − Δn R T at constant volume.
    assert column(p, "heat")[-1] - column(v, "heat")[-1] == pytest.approx(X * R * 1000.0, rel=1e-6)
    assert column(p, "heat")[-1] == pytest.approx(144e3, rel=0.02)


@pytest.mark.parametrize("constant", ["pressure", "volume"])
def test_adiabatic_reactor_follows_the_energy_balance(constant):
    r = ok(batch(document("IDEAL", "nbutane", "ibutane"), reactor(energy="duty", duty=0.0, constant=constant, time=1500.0)))
    T, X = column(r, "temperature")[-1], r["values"]["conversion_nbutane"]["value"]
    assert X > 0.999 and T > 401
    th = thermo("IDEAL", "nbutane", "ibutane")
    before, after = ((th.flasher.gas.to(T=t, P=2e5, zs=z), z) for t, z in ((400.0, [1.0, 0.0]), (T, [1 - X, X])))
    change = after[0].H() + th.Hf(after[1]) - before[0].H() - th.Hf(before[1])
    if constant == "volume":
        change -= R * (T - 400.0)
    assert change == pytest.approx(0, abs=0.5)


def test_rate_per_catalyst_mass():
    r = ok(batch(document("IDEAL", "nbutane", "ibutane"), reactor(
        catalyst_mass=2.0, volume=0.1, reactions=[{**ISOM, "k0": 0.0005, "per": "catalyst_mass"}])))
    assert r["values"]["conversion_nbutane"]["value"] == pytest.approx(1 - math.exp(-0.0005 * 2.0 / 0.1 * 100), rel=1e-6)


def distillation(**change):
    return {"type": "distillation", "charge": {"benzene": 60.0, "toluene": 40.0}, "pressure": ATM, "stop": {"distilled": 0.5}, **change}


def test_rayleigh_equation_and_balances():
    r = ok(batch(document("IDEAL", "benzene", "toluene"), distillation(boilup=0.1)))
    x, y = column(r, "x_benzene"), column(r, "y_benzene")
    # ln(L0/L) = ∫ dx / (y − x) from x to x0, integrated from the reported curves.
    integral = sum(0.5 * (1 / (y[k] - x[k]) + 1 / (y[k + 1] - x[k + 1])) * (x[k] - x[k + 1]) for k in range(len(x) - 1))
    assert integral == pytest.approx(math.log(2), rel=1e-3)
    # Closed form for a constant relative volatility, about 2.5 for this pair.
    a = 2.45
    formula = (math.log(x[0] * (1 - x[-1]) / (x[-1] * (1 - x[0])))) / (a - 1) + math.log((1 - x[-1]) / (1 - x[0]))
    assert formula == pytest.approx(math.log(2), rel=0.03)
    D, W = r["values"]["distillate"]["value"], r["values"]["residue"]["value"]
    assert D * column(r, "distillate_benzene")[-1] + W * x[-1] == pytest.approx(60.0)
    assert column(r, "time")[-1] == pytest.approx(500.0)
    # About one heat of vaporization per mole distilled, plus warming of the still.
    assert 31e3 < r["values"]["heat"]["value"] / D < 36e3


def test_stop_at_a_still_composition():
    r = ok(batch(document("IDEAL", "benzene", "toluene"), distillation(stop={"component": "benzene", "still_fraction": 0.3})))
    assert column(r, "x_benzene")[-1] == pytest.approx(0.3, abs=1e-6)


def test_an_azeotrope_limits_the_still():
    # Ethanol–water richer in water than the azeotrope: the still only loses ethanol.
    d = document("WILSON", "ethanol", "water")
    r = batch(d, distillation(charge={"ethanol": 50.0, "water": 50.0}, stop={"component": "ethanol", "still_fraction": 0.7}))
    assert [i["code"] for i in r["issues"]] == ["batch_stop_unreachable"]


@pytest.mark.parametrize("request_,code", [
    (reactor(charge={}), "batch_charge"),
    (reactor(charge={"argon": 1}), "unknown_component"),
    (reactor(reactions=[]), "missing_spec"),
    (reactor(time=0), "out_of_range"),
    (reactor(constant="mass"), "invalid_option"),
    (reactor(reactions=[{**ISOM, "stoichiometry": {"nbutane": -1, "ibutane": 2}}]), "unbalanced_reaction"),
    (distillation(charge={"nbutane": 1}), "batch_mixture"),
    (distillation(charge={"nbutane": 1, "ibutane": 1}, stop={}), "batch_stop"),
    ({"type": "x"}, "invalid_option"),
])
def test_invalid_requests(request_, code):
    r = json.loads(batch_json(json.dumps(document("IDEAL", "nbutane", "ibutane")), json.dumps(request_)))
    assert not r["ok"] and code in {i["code"] for i in r["issues"]}
