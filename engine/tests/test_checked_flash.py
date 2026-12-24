"""Flashes of activity models near narrow boiling ranges and with an entropy given (T515, T516).

No reference values: the phase rule, the balances and the bubble and dew conditions, written out here from
the liquid model alone, decide what is right."""

import math
import random

import pytest

from opd_engine import runtime
from opd_engine.adapters.reference import _Thermo, _vapor_fraction
from opd_engine.models import load

CAS = {"acetone": "67-64-1", "methanol": "67-56-1", "ethanol": "64-17-5", "water": "7732-18-5", "benzene": "71-43-2",
       "toluene": "108-88-3", "butanol": "71-36-3"}


def document(package, fractions):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "flash", "components": [{"id": c, "name": c, "cas": CAS[c]} for c in fractions],
            "thermo": {"package": package}, "units": [], "streams": []}


def model(package, **fractions):
    return _Thermo(load(document(package, fractions))), list(fractions.values())


def ln_k(th, T, P, x):
    """ln(γ Psat / P), from the liquid alone."""
    liquid = th.flasher.liquid.to(T=T, P=P, zs=x)
    return [math.log(g * p.T_dependent_property(T) / P) for g, p in zip(liquid.gammas(), th.props.VaporPressures)]


MIXTURES = [("WILSON", {"acetone": 0.5, "methanol": 0.5}, 651065.0), ("WILSON", {"acetone": 0.5, "methanol": 0.5}, 418298.0),
            ("NRTL", {"ethanol": 0.88, "water": 0.12}, 101325.0), ("UNIFAC", {"ethanol": 0.3, "water": 0.4, "benzene": 0.3}, 372119.0)]


@pytest.mark.parametrize("package, z, P", MIXTURES)
def test_every_temperature_of_a_narrow_boiling_range_has_two_phases(package, z, P):
    th, zs = model(package, **z)
    low, high = (th.flash(zs, P=P, VF=v).T for v in (0.0, 1.0))
    shares = []
    for k in range(1, 25):
        T = low + (high - low) * k / 25
        found = th.flash_raw(zs, T=T, P=P)
        v = _vapor_fraction(found)
        assert 0 < v < 1, T
        x, y = found.liquid0.zs, found.gas.zs
        assert [v * b + (1 - v) * a for a, b in zip(x, y)] == pytest.approx(zs, abs=1e-9)
        assert [math.log(b / a) for a, b in zip(x, y)] == pytest.approx(ln_k(th, T, P, x), abs=1e-6)
        shares.append(v)
    assert shares == sorted(shares)
    assert _vapor_fraction(th.flash_raw(zs, T=low - 1e-3, P=P)) == 0.0
    assert _vapor_fraction(th.flash_raw(zs, T=high + 1e-3, P=P)) == 1.0


@pytest.mark.parametrize("package, z, P", [*MIXTURES, ("NRTL", {"butanol": 0.1, "water": 0.9}, 387078.0)])
def test_all_ways_to_state_a_flash_agree(package, z, P):
    th, zs = model(package, **z)
    rng = random.Random(0)
    low, high = (th.flash(zs, P=P, VF=v).T for v in (0.0, 1.0))
    for T in [low - 20, high + 20, *(rng.uniform(low, high) for _ in range(8))]:
        known = th.flash_raw(zs, T=T, P=P)
        v = _vapor_fraction(known)
        for spec in ({"H": known.H()}, {"S": known.S()}, *([{"VF": v}] if 0 < v < 1 else [])):
            found = th.flash(zs, P=P, **spec)
            assert found.T == pytest.approx(T, abs=1e-5), spec
            assert found.VF == pytest.approx(v, abs=2e-4), spec


def test_the_enthalpy_decides_at_an_azeotrope():
    """At the azeotrope the mixture boils at one temperature: only the vapour fraction tells the states apart."""
    from scipy.optimize import brentq

    th, _ = model("NRTL", ethanol=0.5, water=0.5)
    P = 101325.0

    def gap(x):
        T = th.flash([x, 1 - x], P=P, VF=0.0).T
        a, b = ln_k(th, T, P, [x, 1 - x])
        return a - b

    x = brentq(gap, 0.7, 0.99, xtol=1e-14)
    zs = [x, 1 - x]
    liquid, vapour = (th.flash(zs, P=P, VF=v) for v in (0.0, 1.0))
    assert vapour.T == pytest.approx(liquid.T, abs=1e-6)
    for share in (0.1, 0.5, 0.9):
        found = th.flash(zs, P=P, H=liquid.H + share * (vapour.H - liquid.H))
        assert found.VF == pytest.approx(share, abs=1e-6) and found.T == pytest.approx(liquid.T, abs=1e-6)


@pytest.mark.parametrize("package, z", [("NRTL", {"ethanol": 0.4, "water": 0.6}), ("PR", {"benzene": 0.5, "toluene": 0.5})])
def test_isentropic_flash_over_the_whole_range(package, z):
    th, zs = model(package, **z)
    for P in (101325.0, 415356.0, 850490.0):
        for T in (330.0, 380.0, 395.5, 442.9, 500.0):
            known = th.flash_raw(zs, T=T, P=P)
            found = th.flash_raw(zs, P=P, S=known.S())
            assert found.T == pytest.approx(T, abs=1e-5) and found.H() == pytest.approx(known.H(), rel=1e-6)


def test_a_turbine_may_condense_part_of_an_activity_model_mixture():
    doc = document("NRTL", {"ethanol": 0.4, "water": 0.6})
    doc["units"] = [{"id": "F", "type": "feed"}, {"id": "K", "type": "expander", "specs": {"pressure": {"value": 1e5, "unit": "Pa"}, "efficiency": {"value": 0.8, "unit": "1"}}},
                    {"id": "P", "type": "product"}]
    ends = lambda a, b: {"from": {"unit": a, "port": "out"}, "to": {"unit": b, "port": "in"}}
    state = {"temperature": {"value": 440.0, "unit": "K"}, "pressure": {"value": 8e5, "unit": "Pa"}, "molar_flow": {"value": 10.0, "unit": "mol/s"},
             "mole_fractions": {"ethanol": 0.4, "water": 0.6}}
    doc["streams"] = [{"id": "S1", **ends("F", "K"), "state": state}, {"id": "S2", **ends("K", "P")}]
    answer = runtime.simulate(doc)
    assert answer["converged"], answer["issues"]
    result = answer["document"]["results"]
    assert 0.8 < result["streams"]["S2"]["vapor_fraction"]["value"] < 1
    th, zs = model("NRTL", ethanol=0.4, water=0.6)
    before, after = (th.flash_raw(zs, T=s["temperature"]["value"], P=s["pressure"]["value"]) for s in (result["streams"][k] for k in ("S1", "S2")))
    assert result["units"]["K"]["power"]["value"] == pytest.approx(10 * (before.H() - after.H()), rel=1e-5)
    assert after.S() > before.S()
