"""Phase equilibrium against measurements, closed forms and an own cubic equation of state (T521, T523, T525, VAL-TH, VAL-PH).

The equations of Peng–Robinson (Ind. Eng. Chem. Fundam. 15 (1976) 59) and Soave (Chem. Eng. Sci. 27 (1972) 1197) are written out
again here with their mixing rules, so the engine is compared with a second calculation and not with itself.
"""

import json
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc, omega
from chemicals.exceptions import PhaseCountReducedError
from test_unit_models import simulate
from test_units_t09 import one_unit, q, st

from opd_engine.adapters.pressure_search import at_temperature
from opd_engine.adapters.reference import _Thermo
from opd_engine.benchmark import _boil_two_liquids, benchmark
from opd_engine.models import load
from opd_engine.runtime import diagram

R = 8.31446261815324
ATM = 101325.0
CAS = {"methane": "74-82-8", "ethane": "74-84-0", "propane": "74-98-6", "butane": "106-97-8", "pentane": "109-66-0", "hexane": "110-54-3",
       "heptane": "142-82-5", "benzene": "71-43-2", "toluene": "108-88-3", "water": "7732-18-5", "ethanol": "64-17-5",
       "acetone": "67-64-1", "methanol": "67-56-1", "co2": "124-38-9", "nitrogen": "7727-37-9", "butanol": "71-36-3"}
CASES = Path(__file__).resolve().parents[2] / "validation"


def components(names):
    return [{"id": n, "name": n, "cas": CAS[n]} for n in names]


def thermo(package, *names, kij=0.0):
    pairs = [{"i": a, "j": b, "name": "kij", "value": kij, "source": "user"} for k, a in enumerate(names) for b in names[k + 1:]] \
        if kij is not None and package in ("PR", "SRK") else []
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": components(names),
                         "thermo": {"package": package, "binary_parameters": pairs}, "units": [], "streams": []}))


# ------------------------------------------------------------------ an own cubic equation of state


class Cubic:
    """P = RT/(V−b) − a(T)/((V+δ₁b)(V+δ₂b)) with the classical mixing rules."""

    def __init__(self, package, names, kij=0.0):
        self.Tc, self.Pc, w = (np.array([f(CAS[n]) for n in names]) for f in (Tc, Pc, omega))
        if package == "PR":
            r = math.sqrt(2)
            self.d1, self.d2, A, B = 1 + r, 1 - r, 0.457235528921, 0.0777960739039
            self.m = 0.37464 + 1.54226 * w - 0.26992 * w**2
        else:
            self.d1, self.d2, A, B = 1.0, 0.0, 0.427480233540, 0.0866403499650
            self.m = 0.48 + 1.574 * w - 0.176 * w**2
        self.ac, self.b = A * (R * self.Tc) ** 2 / self.Pc, B * R * self.Tc / self.Pc
        self.k = 1 - kij * (1 - np.eye(len(names)))

    def pairs(self, T):
        a = self.ac * (1 + self.m * (1 - np.sqrt(T / self.Tc))) ** 2
        return np.sqrt(np.outer(a, a)) * self.k

    def solve(self, T, P, z, phase):
        """Z, ln φ and the departure enthalpy of the vapour ("g") or liquid ("l") root."""
        z = np.asarray(z, dtype=float)
        aij = self.pairs(T)
        a, b = float(z @ aij @ z), float(z @ self.b)
        A, B = a * P / (R * T) ** 2, b * P / (R * T)
        u, w = self.d1 + self.d2, self.d1 * self.d2
        roots = np.roots([1, (u - 1) * B - 1, A + w * B**2 - u * B - u * B**2, -(A * B + w * B**2 + w * B**3)])
        real = sorted(x.real for x in roots if abs(x.imag) < 1e-9 and x.real > B)
        Z = real[-1] if phase == "g" else real[0]
        log = math.log((Z + self.d1 * B) / (Z + self.d2 * B)) / (self.d1 - self.d2)
        lnphi = self.b / b * (Z - 1) - math.log(Z - B) - A / B * log * (2 * aij @ z / a - self.b / b)
        h = 1e-3 * T
        slope = float(z @ (self.pairs(T + h) - self.pairs(T - h)) @ z) / (2 * h)
        return Z, lnphi, R * T * (Z - 1) + (T * slope - a) / b * log


STATES = [("methane propane", (.7, .3), 230.0, 1e6), ("methane propane", (.2, .8), 300.0, 2e6), ("propane butane pentane", (.3, .4, .3), 340.0, 1e6),
          ("nitrogen methane ethane", (.1, .8, .1), 170.0, 1.5e6), ("benzene toluene", (.5, .5), 380.0, 1.5e5)]


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("names, z, T, P", STATES)
def test_cubic_phases_agree_with_a_second_calculation(package, names, z, T, P):
    names = names.split()
    res, own = thermo(package, *names).flash_raw(list(z), T=T, P=P), Cubic(package, names)
    assert 0.02 < res.VF < 0.98
    fugacity = []
    for state, phase in ((res.gas, "g"), (res.liquid0, "l")):
        Z, lnphi, dep = own.solve(T, P, state.zs, phase)
        assert state.Z() == pytest.approx(Z, rel=1e-4)
        assert state.lnphis() == pytest.approx(list(lnphi), abs=2e-4)
        assert state.H_dep() == pytest.approx(dep, rel=1e-3)
        fugacity.append(np.array(state.zs) * np.exp(lnphi))
    assert fugacity[0] == pytest.approx(fugacity[1], rel=3e-4)  # equilibrium, by the second calculation


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("T, P, phase", [(150.0, 2e6, "l"), (600.0, 1e5, "g"), (300.0, 100.0, "g"), (450.0, 3e7, "g")])
def test_cubic_at_the_ends_of_temperature_and_pressure(package, T, P, phase):
    names, z = ["methane", "ethane", "propane"], [.2, .3, .5]
    if phase == "l":
        z = [.01, .29, .7]
    res = thermo(package, *names).flash_raw(z, T=T, P=P)
    assert len(res.phases) == 1
    Z, lnphi, dep = Cubic(package, names).solve(T, P, z, phase)
    assert res.phases[0].Z() == pytest.approx(Z, rel=1e-4)
    assert res.phases[0].lnphis() == pytest.approx(list(lnphi), abs=2e-4)
    assert res.phases[0].H_dep() == pytest.approx(dep, rel=1e-3, abs=0.01)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_cubic_interaction_parameter_and_thin_gas(package):
    names, z = ["co2", "propane"], [.4, .6]
    for kij in (0.0, 0.12):
        state = thermo(package, *names, kij=kij).flash_raw(z, T=350.0, P=2e6).phases[0]
        assert state.lnphis() == pytest.approx(list(Cubic(package, names, kij).solve(350.0, 2e6, z, "g")[1]), abs=2e-4)
    thin = thermo(package, *names).flash_raw(z, T=350.0, P=1.0).phases[0]
    assert thin.Z() == pytest.approx(1, abs=1e-6) and thin.lnphis() == pytest.approx([0, 0], abs=1e-6)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_cubic_gibbs_duhem_and_the_slope_of_fugacity(package):
    th, z, T, P = thermo(package, "methane", "propane"), np.array([.6, .4]), 320.0, 2e6

    def state(x=z, T=T, P=P):
        return th.flash_raw(list(x), T=T, P=P).phases[0]

    h = 1e-4
    dx = np.array([h, -h])
    slope = (np.array(state(z + dx).lnphis()) - np.array(state(z - dx).lnphis())) / (2 * h)
    assert float(z @ slope) == pytest.approx(0, abs=1e-6)  # Gibbs–Duhem at constant T and P
    up, down = (float(z @ np.array(state(T=T + d).lnphis())) for d in (.05, -.05))
    assert -R * T**2 * (up - down) / .1 == pytest.approx(state().H_dep(), rel=1e-4)  # Gibbs–Helmholtz
    up, down = (float(z @ np.array(state(P=P + d).lnphis())) for d in (100.0, -100.0))
    assert P * (up - down) / 200.0 == pytest.approx(state().Z() - 1, rel=1e-4)


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("name", ["propane", "benzene"])
def test_cubic_boils_where_both_phases_have_one_fugacity(package, name):
    T = 0.8 * Tc(CAS[name])
    P = thermo(package, name).flash_raw([1.0], T=T, VF=0.5).P
    own = Cubic(package, [name])
    assert own.solve(T, P, [1.0], "g")[1][0] == pytest.approx(own.solve(T, P, [1.0], "l")[1][0], abs=1e-4)


# ------------------------------------------------------------------ activity models, written out again


def activity(package, x, T, b, alpha=0.3, r=None, qs=None):
    """ln γ from the published equations with b_ij in K: NRTL τ = b/T; Wilson Λ = exp(b/T); UNIQUAC τ = exp(b/T)."""
    x = np.asarray(x, dtype=float)
    if package == "NRTL":  # Renon and Prausnitz, AIChE J. 14 (1968) 135
        tau = b / T
        G = np.exp(-alpha * tau)
        S, C = x @ G, x @ (tau * G)
        return C / S + (G * x / S * (tau - C / S)).sum(axis=1)
    if package == "WILSON":  # Wilson, J. Am. Chem. Soc. 86 (1964) 127
        L = np.exp(b / T)
        S = L @ x
        return 1 - np.log(S) - (L * (x / S)[:, None]).sum(axis=0)
    tau = np.exp(b / T)  # UNIQUAC: Abrams and Prausnitz, AIChE J. 21 (1975) 116
    phi, theta = x * r / (x @ r), x * qs / (x @ qs)
    el = 5 * (r - qs) - (r - 1)
    S = theta @ tau
    return np.log(phi / x) + 5 * qs * np.log(theta / phi) + el - phi / x * (x @ el) + qs * (1 - np.log(S) - (tau * (theta / S)).sum(axis=1))


TERNARY = ["acetone", "methanol", "water"]
B = np.array([[0.0, 90.0, 320.0], [100.0, 0.0, -25.0], [600.0, 250.0, 0.0]])


def activity_thermo(package, names=TERNARY, scale=1.0):
    n = len(names)
    rows = [{"i": names[i], "j": names[j], "name": f"{package.lower()}_b", "value": (-scale if package != "NRTL" else scale) * B[i, j], "source": "user"}
            for i in range(n) for j in range(n) if i != j]
    if package == "NRTL":
        rows += [{"i": names[i], "j": names[j], "name": "nrtl_alpha", "value": 0.3, "source": "user"} for i in range(n) for j in range(i + 1, n)]
    if package == "WILSON":
        rows += [{**row, "name": "wilson_a", "value": 0.0} for row in rows]
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": components(names),
                         "thermo": {"package": package, "binary_parameters": rows}, "units": [], "streams": []}))


def ln_gamma(th, x, T):
    return np.log(np.array(th.flasher.liquid.to(T=T, P=ATM, zs=[float(v) for v in x]).gammas()))


MODELS = ["NRTL", "WILSON", "UNIQUAC"]


@pytest.mark.parametrize("package", MODELS)
@pytest.mark.parametrize("x, T", [((.2, .3, .5), 330.0), ((.6, .1, .3), 330.0), ((.2, .3, .5), 275.0), ((.2, .3, .5), 420.0), ((.001, .004, .995), 330.0)])
def test_activity_agrees_with_the_published_equation(package, x, T):
    th = activity_thermo(package)
    sign = 1 if package == "NRTL" else -1
    model = th.flasher.liquid.GibbsExcessModel
    sizes = {"r": np.array(model.rs), "qs": np.array(model.qs)} if package == "UNIQUAC" else {}
    assert ln_gamma(th, x, T) == pytest.approx(activity(package, x, T, sign * B, **sizes), abs=1e-8)


@pytest.mark.parametrize("package", [*MODELS, "UNIFAC", "UNIFAC_DORTMUND"])
def test_activity_limits_and_consistency(package):
    th = activity_thermo(package) if package in MODELS else thermo(package, *TERNARY)
    pure = 1 - 2e-9
    assert ln_gamma(th, (1e-9, pure, 1e-9), 330.0)[1] == pytest.approx(0, abs=1e-7)
    x, d, T, h = np.array([.2, .3, .5]), np.array([1.0, -.4, -.6]), 330.0, 1e-5
    assert float(x @ (ln_gamma(th, x + h * d, T) - ln_gamma(th, x - h * d, T))) / (2 * h) == pytest.approx(0, abs=1e-6)  # Gibbs–Duhem
    excess = [float(x @ ln_gamma(th, x, T + t)) for t in (-.05, .05)]
    model = th.flasher.liquid.to(T=T, P=ATM, zs=list(x)).GibbsExcessModel
    assert -R * T**2 * (excess[1] - excess[0]) / .1 == pytest.approx(model.HE(), rel=1e-4, abs=0.05)  # Gibbs–Helmholtz


@pytest.mark.parametrize("package", [*MODELS, "UNIFAC", "UNIFAC_DORTMUND"])
@pytest.mark.parametrize("P", [2e4, 1e6])
def test_vapour_over_an_activity_model_is_that_of_modified_raoult(package, P):
    """At 20 kPa and at 1 MPa: y P = x γ Psat, with the vapour pressures of the pure components from the same method."""
    # With 600 K the UNIQUAC liquid would split, so a quarter of the parameters is used for it.
    th = activity_thermo(package, scale=0.25 if package == "UNIQUAC" else 1.0) if package in MODELS else thermo(package, *TERNARY)
    pure = [thermo("IDEAL", n) for n in TERNARY]
    x = [.2, .3, .5]
    state = th.flash_raw(x, P=P, VF=0.0)
    partial = np.array(x) * np.exp(ln_gamma(th, x, state.T)) * [p.flash_raw([1.0], T=state.T, VF=0.0).P for p in pure]
    assert float(partial.sum()) == pytest.approx(P, rel=2e-3)
    assert state.gas.zs == pytest.approx(partial / partial.sum(), abs=1e-3)


# ------------------------------------------------------------------ two phases

MIXTURES = [("PR", "propane butane pentane", (.3, .4, .3), 5e5), ("SRK", "methane propane", (.3, .7), 2e6), ("IDEAL", "benzene toluene", (.5, .5), ATM),
            ("NRTL", "ethanol water", (.3, .7), ATM), ("UNIFAC", "acetone methanol water", (.2, .3, .5), ATM), ("PSRK", "acetone water", (.3, .7), 1e6),
            ("UNIQUAC", " ".join(TERNARY), (.2, .3, .5), ATM), ("WILSON", " ".join(TERNARY), (.2, .3, .5), ATM)]
IDS = [m[0] for m in MIXTURES]


@pytest.fixture(params=MIXTURES, ids=IDS)
def mixture(request):
    package, names, z, P = request.param
    # both without open parameters for the pairs: those of the activity tests, a quarter of them for UNIQUAC, whose liquid would split
    th = activity_thermo(package, scale=0.25 if package == "UNIQUAC" else 1.0) if package in ("UNIQUAC", "WILSON") else thermo(package, *names.split(), kij=None)
    return th, list(z), P, th.flash_raw(list(z), P=P, VF=0.0).T, th.flash_raw(list(z), P=P, VF=1.0).T


def test_phases_add_up_to_the_feed_and_share_the_fugacity(mixture):
    th, z, P, bubble, dew = mixture
    res = th.flash_raw(z, T=(bubble + dew) / 2, P=P)
    x, y, V = np.array(res.liquid0.zs), np.array(res.gas.zs), res.VF
    assert V * y + (1 - V) * x == pytest.approx(z, abs=1e-8)
    assert x.sum() == pytest.approx(1, abs=1e-9) and y.sum() == pytest.approx(1, abs=1e-9)
    K = np.exp(np.array(res.liquid0.lnphis()) - np.array(res.gas.lnphis()))
    assert y == pytest.approx(K * x, rel=1e-5)
    assert float(sum(zi * (k - 1) / (1 + V * (k - 1)) for zi, k in zip(z, K))) == pytest.approx(0, abs=1e-5)  # Rachford and Rice


def test_more_vapour_when_hotter_and_less_when_pressed(mixture):
    th, z, P, bubble, dew = mixture
    hotter = [th.flash_raw(z, T=bubble + s * (dew - bubble), P=P).VF for s in (.2, .4, .6, .8)]
    assert hotter == sorted(hotter) and hotter[0] > 0 and hotter[-1] < 1
    pressed = [th.flash_raw(z, T=(bubble + dew) / 2, P=P * s).VF for s in (.98, 1.0, 1.02)]
    assert pressed == sorted(pressed, reverse=True)


def test_a_phase_appears_at_the_bubble_and_the_dew_point(mixture):
    th, z, P, bubble, dew = mixture
    d = 1e-3 * (dew - bubble)
    assert th.flash_raw(z, T=bubble - d, P=P).VF == 0 and th.flash_raw(z, T=dew + d, P=P).VF == 1
    assert 0 < th.flash_raw(z, T=bubble + d, P=P).VF < 0.02
    assert 0.98 < th.flash_raw(z, T=dew - d, P=P).VF < 1


def test_every_pair_of_specifications_gives_the_same_state(mixture):
    th, z, P, bubble, dew = mixture
    res = th.flash_raw(z, T=(bubble + dew) / 2, P=P)
    for given in ({"P": P, "VF": res.VF}, {"T": res.T, "VF": res.VF}, {"P": P, "H": res.H()}):
        again = th.flash_raw(z, **given)
        assert (again.T, again.P, again.VF) == pytest.approx((res.T, P, res.VF), rel=1e-5), given


def test_bubble_and_dew_pressures_give_the_temperatures_back(mixture):
    th, z, P, bubble, dew = mixture
    assert th.flash_raw(z, T=bubble, VF=0.0).P == pytest.approx(P, rel=1e-5)
    assert th.flash_raw(z, T=dew, VF=1.0).P == pytest.approx(P, rel=1e-5)
    assert th.flash_raw(z, T=bubble, VF=1.0).P < P


def test_first_bubble_and_last_drop_are_in_equilibrium(mixture):
    th, z, P, bubble, dew = mixture
    first, last = th.flash_raw(z, P=P, VF=0.0), th.flash_raw(z, P=P, VF=1.0)
    assert first.liquid0.zs == pytest.approx(z, abs=1e-7) and last.gas.zs == pytest.approx(z, abs=1e-7)
    for res in (first, last):
        K = np.exp(np.array(res.liquid0.lnphis()) - np.array(res.gas.lnphis()))
        assert res.gas.zs == pytest.approx(K * np.array(res.liquid0.zs), rel=2e-4)


def test_boiling_range_closes_for_a_nearly_pure_liquid(mixture):
    th, z, P, _, _ = mixture
    almost = [1e-7] * len(z)
    almost[-1] = 1 - 1e-7 * (len(z) - 1)
    bubble, dew = (th.flash_raw(almost, P=P, VF=v).T for v in (0.0, 1.0))
    assert 0 <= dew - bubble < 0.01


@pytest.mark.parametrize("package, names, z", [("PR", "propane butane", (.5, .5)), ("NRTL", "ethanol water", (.4, .6)), ("SRK", "methane propane", (.5, .5))])
@pytest.mark.parametrize("ratio", [0.3, 0.6])
def test_letdown_keeps_the_enthalpy_and_cools(package, names, z, ratio):
    """A valve is an isenthalpic flash; its outlet is a flash of the same enthalpy, and less pressure gives more vapour."""
    names = names.split()
    P, th = 1.5e6, thermo(package, *names, kij=None)
    start = th.flash_raw(list(z), P=P, VF=0.0)
    r = simulate(one_unit({"id": "U", "type": "valve", "specs": {"pressure": q(P * ratio, "Pa")}}, components(names),
                          {"in": st(start.T - 0.5, P, 1, dict(zip(names, z)))}, ["out"], package))
    assert r["converged"], r["issues"]
    out = r["document"]["results"]["streams"]["OUT0"]
    direct = th.flash_raw(list(z), P=P * ratio, H=th.flash_raw(list(z), T=start.T - 0.5, P=P).H())
    assert out["temperature"]["value"] == pytest.approx(direct.T, abs=1e-3) and direct.T < start.T - 0.5
    assert out["vapor_fraction"]["value"] == pytest.approx(direct.VF, abs=1e-6)
    assert direct.VF > th.flash_raw(list(z), P=P * (ratio + 0.2), H=direct.H()).VF


# ------------------------------------------------------------------ dense phases


DRUM = {"id": "U", "type": "flash"}


@pytest.mark.parametrize("package", ["PR", "PSRK"])
@pytest.mark.parametrize("T, P", [(323.15, 10.021e6), (323.15, 17.533e6), (373.15, 17.07e6), (423.15, 10.014e6)])
def test_dense_carbon_dioxide_leaves_as_gas_and_nothing_is_lost(package, T, P):
    """T1293: `thermo` calls dense carbon dioxide a liquid; it used to vanish from the outlets."""
    r = simulate(one_unit({**DRUM, "specs": {"temperature": q(T, "K"), "pressure": q(P, "Pa")}}, components(["co2", "water"]),
                          {"in": st(T, P, 1, {"co2": .5, "water": .5})}, ["vapor", "liquid"], package))
    assert r["converged"] and not [i for i in r["issues"] if i["severity"] != "info"], r["issues"]
    gas, water = (r["document"]["results"]["streams"][k] for k in ("OUT0", "OUT1"))
    assert gas["molar_flow"]["value"] + water["molar_flow"]["value"] == pytest.approx(1, abs=1e-8)
    assert gas["mole_fractions"]["co2"] > 0.85 and water["mole_fractions"]["water"] > 0.95
    assert sum(s["molar_flow"]["value"] * s["mole_fractions"]["co2"] for s in (gas, water)) == pytest.approx(.5, abs=1e-8)


def test_two_real_liquids_leave_a_drum_together_with_a_warning():
    # Hou et al.: at 298.15 K and above 6.4 MPa the second phase is liquid carbon dioxide.
    r = simulate(one_unit({**DRUM, "specs": {"temperature": q(298.15, "K"), "pressure": q(13e6, "Pa")}}, components(["co2", "water"]),
                          {"in": st(298.15, 13e6, 1, {"co2": .5, "water": .5})}, ["vapor", "liquid"], "PR"))
    streams = r["document"]["results"]["streams"]
    assert "flash_two_liquids" in {i["code"] for i in r["issues"]}
    assert streams["OUT0"]["molar_flow"]["value"] == 0 and streams["OUT1"]["molar_flow"]["value"] == pytest.approx(1, abs=1e-8)
    assert streams["OUT1"]["mole_fractions"] == pytest.approx({"co2": .5, "water": .5}, abs=1e-8)


@pytest.mark.parametrize("names, z, split", [(["hexane", "water"], (.3, .7), True), (["ethanol", "water"], (.3, .7), False)])
def test_a_drum_boils_two_liquids_together_and_says_so(names, z, split):
    """T1294, T514: hexane and water boil together at 334.6 K; with one liquid the drum gave 309.3 K."""
    r = simulate(one_unit({**DRUM, "specs": {"vapor_fraction": q(.3, "1"), "pressure": q(ATM, "Pa")}}, components(names),
                          {"in": st(300, ATM, 1, dict(zip(names, z)))}, ["vapor", "liquid"], "UNIFAC"))
    codes = {i["code"] for i in r["issues"]}
    assert ("flash_two_liquids" in codes) is split and "flash_one_liquid" not in codes
    if split:
        boiling = _boil_two_liquids(thermo("UNIFAC", *names), list(z), ATM)
        assert boiling.T == pytest.approx(334.6, abs=.1)
        assert r["document"]["results"]["streams"]["OUT1"]["temperature"]["value"] == pytest.approx(boiling.T, abs=.01)


def test_water_in_dense_carbon_dioxide_with_association():
    """The CPA method, which knows hydrogen bonds: the gap that the measured case shows for PSRK is that of the method."""
    measured = [(323.15, 10.021e6, .00403), (373.15, 10.235e6, .01747), (373.15, 17.07e6, .01712), (423.15, 10.014e6, .07499)]
    cpa, psrk = (thermo(p, "co2", "water") for p in ("CPA", "PSRK"))
    for T, P, y in measured:
        assert cpa.flash_raw([.5, .5], T=T, P=P).gas.zs[1] == pytest.approx(y, rel=0.12)
        assert psrk.flash_raw([.5, .5], T=T, P=P).gas.zs[1] > y


def test_pressure_is_found_at_a_given_temperature_and_vapour_share():
    """T1293: `thermo` fails here for PSRK; 1 % CO₂ in water at 100 °C lies between two measured solubilities."""
    th = thermo("PSRK", "co2", "water")
    P = th.flash_raw([.01, .99], T=373.15, VF=0.0).P
    assert 2.426e6 < P < 10.235e6
    assert th.flash_raw([.01, .99], P=P, VF=0.0).T == pytest.approx(373.15, abs=1e-3)
    with pytest.raises(ValueError):  # water does not dissolve 30 % at any pressure searched
        th.flash_raw([.3, .7], T=373.15, VF=0.0)


@pytest.mark.parametrize("failing", ["the middle", "close to the edge"])
def test_bubble_point_when_thermo_cannot_flash_near_it(monkeypatch, failing):
    """T1321: on some processors `thermo` raises PhaseCountReducedError at a temperature of the bisection, which ended the flash."""
    from chemicals.exceptions import PhaseCountReducedError

    th = thermo("PSRK", "co2", "water")
    P, z = 6960296.64, [.01, .99]
    edge = th._flash_PVF_edge(z, P, 0.0).T
    flash, refused = th.flasher.flash, []

    def unstable(**spec):
        T = spec["T"]
        if (abs(T - edge) < 1e-4) if failing == "close to the edge" else (abs(T - edge) < 5 and not refused):
            refused.append(T)
            raise PhaseCountReducedError("one phase")
        return flash(**spec)

    monkeypatch.setattr(th.flasher, "flash", unstable)
    assert th._flash_PVF_edge(z, P, 0.0).T == pytest.approx(edge, abs=1e-3)
    assert refused


def test_pressure_search_reports_every_failure_as_a_value_error():
    def flash(zs, P, VF):
        raise PhaseCountReducedError("no positive-composition solution")

    with pytest.raises(ValueError, match="no state at"):
        at_temperature(flash, [.3, .7], 373.15, 0.0)


# ------------------------------------------------------------------ two liquids and a vapour


VLLE = json.loads((CASES / "water-ethanol-hexane-vlle.case.json").read_text(encoding="utf-8"))
# Measured hexane-rich and water-rich liquids (water, ethanol) at the points of the case.
LIQUIDS = [((.002, .015), (.893, .106)), ((.003, .028), (.791, .208)), ((.006, .065), (.674, .322)), ((.010, .101), (.524, .461))]


@pytest.mark.parametrize("package", ["UNIFAC", "UNIFAC_DORTMUND"])
def test_liquids_that_boil_together_against_the_measured_ones(package):
    th = thermo(package, "water", "ethanol", "hexane")
    for point, (organic, aqueous) in zip(VLLE["points"], LIQUIDS):
        z = list(point["x"].values())
        res = th.multiphase_flash(z, point["temperature"] - 1.0, 1e6)
        light, heavy = sorted(res.liquids, key=lambda p: p.rho_mass())
        assert light.zs[:2] == pytest.approx(organic, abs=0.05)
        assert heavy.zs[:2] == pytest.approx(aqueous, abs=0.075)


@pytest.mark.parametrize("package", ["UNIFAC", "UNIFAC_DORTMUND"])
def test_three_phases_in_the_unit_are_those_of_the_boiling_liquids(package):
    names = ["water", "ethanol", "hexane"]
    th = thermo(package, *names)
    z = [.4, .2, .4]
    boil = _boil_two_liquids(th, z, ATM)
    unit = {"id": "U", "type": "three_phase_flash"}

    def run(T):
        r = simulate(one_unit({**unit, "specs": {"temperature": q(T, "K"), "pressure": q(ATM, "Pa")}}, components(names),
                              {"in": st(T, ATM, 1, dict(zip(names, z)))}, ["vapor", "light_liquid", "heavy_liquid"], package))
        assert r["converged"], r["issues"]
        return [r["document"]["results"]["streams"][f"OUT{k}"] for k in range(3)]

    below, above = run(boil.T - 0.02), run(boil.T + 0.02)
    assert below[0]["molar_flow"]["value"] == 0 and above[0]["molar_flow"]["value"] > 0
    assert list(above[0]["mole_fractions"].values()) == pytest.approx(boil.gas.zs, abs=5e-3)
    for streams in (below, above):
        for n, zi in zip(names, z):
            assert sum(s["molar_flow"]["value"] * s.get("mole_fractions", {}).get(n, 0) for s in streams) == pytest.approx(zi, abs=1e-7)


def test_boiling_two_liquids_says_when_there_is_only_one():
    with pytest.raises(ValueError, match="one liquid"):
        _boil_two_liquids(thermo("UNIFAC", "water", "ethanol", "hexane"), [.1, .8, .1], ATM)


# ------------------------------------------------------------------ diagrams


@pytest.mark.parametrize("package, i, j", [("IDEAL", "benzene", "toluene"), ("NRTL", "methanol", "water"), ("PR", "propane", "pentane")])
def test_diagram_points_are_flashes(package, i, j):
    th = thermo(package, i, j, kij=None)
    document = {"components": components([i, j]), "thermo": {"package": package}}
    for kind, given, value, solved in (("txy", "pressure", 2 * ATM, "T"), ("pxy", "temperature", 330.0, "P")):
        r = diagram(document, {"type": kind, "i": i, "j": j, given: value})
        x, bubble, y = (r["columns"][k]["values"] for k in ("x", "bubble", "y"))
        for k in (len(x) // 4, len(x) // 2, 3 * len(x) // 4):
            state = th.flash_raw([x[k], 1 - x[k]], **{given[0].upper(): value, "VF": 0.0})
            assert bubble[k] == pytest.approx(getattr(state, solved), rel=1e-5)
            assert y[k] == pytest.approx(state.gas.zs[0], abs=1e-5)


@pytest.mark.parametrize("P", [0.5 * ATM, ATM, 3 * ATM])
def test_ideal_diagram_follows_raoult(P):
    r = diagram({"components": components(["benzene", "toluene"]), "thermo": {"package": "IDEAL"}},
                {"type": "txy", "i": "benzene", "j": "toluene", "pressure": P})
    pure = [thermo("IDEAL", n) for n in ("benzene", "toluene")]
    for x, T, y in list(zip(*(r["columns"][k]["values"] for k in ("x", "bubble", "y"))))[5:-5:20]:
        p1, p2 = (th.flash_raw([1.0], T=T, VF=0.0).P for th in pure)
        assert x * p1 + (1 - x) * p2 == pytest.approx(P, rel=2e-3)
        assert y == pytest.approx(x * p1 / P, abs=2e-3)


# ------------------------------------------------------------------ the cases of the Validation Center


@pytest.mark.parametrize("case, inside", [
    ("natural-gas-density-11-components", 9), ("natural-gas-density-hydrogen", 9), ("carbonate-buffer-ph", 6),
    ("natural-gas-dew-points", 3), ("co2-water-high-pressure", 15), ("water-ethanol-hexane-vlle", 33)])
def test_values_inside_the_tolerance_do_not_become_fewer(case, inside):
    data = json.loads((CASES / f"{case}.case.json").read_text(encoding="utf-8"))
    rows = benchmark(data.get("document"), data)["rows"]
    assert sum(r["status"] == "pass" for r in rows) == inside and all(r["status"] in ("pass", "gap") for r in rows)
