"""Property methods in use (T588 to T591, T594 to T607): two phases, streams, activity models, given K-values, enthalpy and units of another method."""

import copy
import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc, omega
from scipy.optimize import brentq
from test_reference_adapter import ENGINE, FLASH_DRUM
from test_unit_method import drum, solved
from test_unit_models import simulate
from test_units_t09 import one_unit, q, st
from test_val_equations import CAS, PURE, kij, method


R, ATM = 8.31446261815324, 101325.0
CURVES = [{"component": n, "pressure": ATM, "coefficients": c, "t_min": 280.0, "t_max": 420.0}
          for n, c in (("benzene", [10.5, -3710.0]), ("toluene", [10.2, -3910.0]), ("hexane", [9.9, -3385.0]))]

# method: components, feed, pressure, options
MIXTURES = {
    "PRSV": (("methanol", "water"), (.3, .7), ATM, {}), "TCPR": (("propane", "butane"), (.4, .6), 1e6, {}), "BWRS": (("methane", "propane"), (.3, .7), 2e6, {}),
    "LKP": (("propane", "butane", "pentane"), (.3, .4, .3), 1e6, {}), "PSRK": (("methanol", "water"), (.3, .7), 5e5, {}),
    "GRAYSON": (("hexane", "benzene", "toluene"), (.3, .3, .4), 3e5, {}), "KVALUE": (("benzene", "toluene", "hexane"), (.3, .4, .3), ATM, {"k_values": CURVES}),
    "GERG2008": (("methane", "ethane", "propane"), (.3, .3, .4), 2e6, {}), "MARGULES": (("acetone", "methanol"), (.3, .7), ATM, {}),
    "VANLAAR": (("ethanol", "water"), (.3, .7), ATM, {}), "REGULAR": (("benzene", "cyclohexane", "heptane"), (.3, .3, .4), ATM, {}),
    "FLORY": (("toluene", "nonane"), (.4, .6), ATM, {}),
}


@pytest.fixture(scope="module", params=MIXTURES)
def mixture(request):
    names, z, P, options = MIXTURES[request.param]
    th = method(request.param, *names, **options)
    return request.param, th, list(z), P, th.flash_raw(list(z), P=P, VF=0.0).T, th.flash_raw(list(z), P=P, VF=1.0).T


def test_phases_share_the_fugacity_and_add_up(mixture):
    _, th, z, P, bubble, dew = mixture
    state = th.flash_raw(z, T=(bubble + dew) / 2, P=P)
    x, y, V = np.array(state.liquid0.zs), np.array(state.gas.zs), state.VF
    assert 0 < V < 1 and V * y + (1 - V) * x == pytest.approx(z, abs=1e-8)
    assert y == pytest.approx(x * np.exp(np.array(state.liquid0.lnphis()) - np.array(state.gas.lnphis())), rel=1e-5)


def test_specifications_find_the_same_state(mixture):
    _, th, z, P, bubble, dew = mixture
    state = th.flash_raw(z, T=(bubble + dew) / 2, P=P)
    for given in ({"P": P, "VF": state.VF}, {"T": state.T, "VF": state.VF}, {"P": P, "H": state.H()}):
        again = th.flash_raw(z, **given)
        assert (again.T, again.P, again.VF) == pytest.approx((state.T, P, state.VF), rel=1e-5), given


def test_a_phase_appears_at_bubble_and_dew_point(mixture):
    _, th, z, P, bubble, dew = mixture
    d = 1e-3 * (dew - bubble)
    assert bubble < dew
    assert th.flash_raw(z, T=bubble - d, P=P).VF == 0 and th.flash_raw(z, T=dew + d, P=P).VF == 1
    assert 0 < th.flash_raw(z, T=bubble + d, P=P).VF < 0.02 and 0.98 < th.flash_raw(z, T=dew - d, P=P).VF < 1


def test_order_of_the_components_does_not_matter(mixture):
    package, th, z, P, bubble, dew = mixture
    names, _, _, options = MIXTURES[package]
    other = method(package, *names[::-1], **options).flash_raw(z[::-1], T=(bubble + dew) / 2, P=P)
    state = th.flash_raw(z, T=(bubble + dew) / 2, P=P)
    assert (other.VF, other.H()) == pytest.approx((state.VF, state.H()), rel=1e-6)
    assert other.gas.zs[::-1] == pytest.approx(state.gas.zs, rel=1e-6)


def test_gibbs_duhem_in_the_liquid(mixture):
    package, th, z, P, bubble, _ = mixture
    z, h = np.array(z), 1e-5
    d = np.array([1.0, -1.0] if len(z) == 2 else [1.0, -.4, -.6])
    up, down = (np.array(th.flasher.liquid.to(T=bubble - 5, P=P, zs=(z + s * h * d).tolist()).lnphis()) for s in (1, -1))
    assert float(z @ (up - down)) / (2 * h) == pytest.approx(0, abs=1e-5)
    if package != "KVALUE":
        assert max(abs(up - down)) > 0


def test_valve_keeps_the_energy(mixture):
    package, th, z, P, bubble, _ = mixture
    names, _, _, options = MIXTURES[package]
    case = one_unit({"id": "U", "type": "valve", "specs": {"pressure": q(P / 2, "Pa")}}, [{"id": n, "name": n, "cas": CAS[n]} for n in names],
                    {"in": st(bubble - 0.5, P, 1, dict(zip(names, z)))}, ["out"], package)
    case["thermo"].update(options)
    r = simulate(case)
    assert r["converged"], r["issues"]
    out = r["document"]["results"]["streams"]["OUT0"]
    direct = th.flash_raw(z, P=P / 2, H=th.flash_raw(z, T=bubble - 0.5, P=P).H())
    assert 0 < direct.VF < 1 and direct.T < bubble
    assert (out["temperature"]["value"], out["vapor_fraction"]["value"]) == pytest.approx((direct.T, direct.VF), rel=1e-6)


def test_enthalpy_counts_from_the_ideal_gas_at_25_degrees(mixture):
    """Each component is zero as an ideal gas at 298.15 K, so streams of two methods can be compared."""
    package, th, z, *_ = mixture
    gas = th.flasher.gas.to(T=298.15, P=1.0, zs=z)
    assert gas.H() == pytest.approx(0, abs=0.05)
    assert gas.V() * 1.0 / (R * 298.15) == pytest.approx(1, abs=1e-5) and gas.lnphis() == pytest.approx([0] * len(z), abs=1e-5)


@pytest.mark.parametrize("package", ["PRSV", "TCPR", "BWRS", "LKP", "PSRK", "GERG2008"])
def test_enthalpy_follows_from_the_fugacities(package):
    """Gibbs–Helmholtz, and Z from the pressure slope: caloric and equilibrium side of an equation belong together."""
    names, z, P, options = MIXTURES[package]
    th, T, z = method(package, *names, **options), 480.0, np.array(z)

    def mean(T, P):
        return float(z @ np.array(th.flasher.gas.to(T=T, P=P, zs=z.tolist()).lnphis()))
    state = th.flasher.gas.to(T=T, P=P, zs=z.tolist())
    assert -R * T**2 * (mean(T + .05, P) - mean(T - .05, P)) / .1 == pytest.approx(state.H_dep(), rel=1e-4)
    assert P * (mean(T, P * 1.0001) - mean(T, P * .9999)) / (2e-4 * P) == pytest.approx(state.V() * P / (R * T) - 1, rel=1e-4)


# ------------------------------------------------------------------ activity models


def constants(name, i, j, a, b):
    return [{"i": i, "j": j, "name": name, "value": a, "source": "user"}, {"i": j, "j": i, "name": name, "value": b, "source": "user"}]


def ln_gamma(th, x, T=330.0):
    return np.log(th.flasher.liquid.to(T=T, P=ATM, zs=[float(v) for v in x]).gammas())


@pytest.mark.parametrize("package, name", [("MARGULES", "margules_a"), ("VANLAAR", "vanlaar_a")])
@pytest.mark.parametrize("a, b", [(1.6, .9), (-.8, -1.1), (.02, .03)])
def test_two_constant_models_from_dilution_to_dilution(package, name, a, b):
    """Published equations of ln γ over the whole range, for positive, negative and nearly ideal pairs; the constants are ln γ∞."""
    th = method(package, "ethanol", "water", binary_parameters=constants(name, "ethanol", "water", a, b))
    for x in (1e-9, .05, .3, .5, .8, 1 - 1e-9):
        y = 1 - x
        if package == "MARGULES":
            expected = y**2 * (a + 2 * (b - a) * x), x**2 * (b + 2 * (a - b) * y)
        else:
            expected = a / (1 + a * x / (b * y)) ** 2, b / (1 + b * y / (a * x)) ** 2
        for T in (280.0, 400.0):
            assert list(ln_gamma(th, (x, y), T)) == pytest.approx(expected, abs=1e-7)


@pytest.mark.parametrize("package, name", [("MARGULES", "margules_a"), ("VANLAAR", "vanlaar_a")])
@pytest.mark.parametrize("a", [.9, -.9])
def test_azeotrope_of_a_symmetric_pair(package, name, a):
    """With A12 = A21 = A both models are ln γ1 = A x2²; the azeotrope lies at x1 = (1 + ln(P1/P2)/A)/2 with P = P1 exp(A x2²)."""
    th = method(package, "benzene", "cyclohexane", binary_parameters=constants(name, "benzene", "cyclohexane", a, a))
    P1, P2 = (th.flash_raw(x, T=345.0, VF=0.0).P for x in ([1.0, 0.0], [0.0, 1.0]))
    x = (1 + math.log(P1 / P2) / a) / 2
    assert 0.3 < x < 0.7
    richer = []
    for z in (x - .01, x, x + .01):  # one part in a million beside it: at the point itself `thermo` finds no bubble pressure (T515, #308)
        state = th.flash_raw([z + 1e-6, 1 - z - 1e-6], T=345.0, VF=0.0)
        P = z * P1 * math.exp(a * (1 - z) ** 2) + (1 - z) * P2 * math.exp(a * z**2)
        assert state.P == pytest.approx(P, rel=1e-6)
        richer.append(state.gas.zs[0] - state.liquid0.zs[0])
    assert richer[1] == pytest.approx(0, abs=1e-6) and richer[0] * a > 1e-5 and richer[2] * a < -1e-5


def test_van_laar_with_published_constants():
    """Ethanol and n-hexane, A12 = 2.409, A21 = 1.970 (Orye and Prausnitz, in Seader and Henley, Separation Process Principles, section 2.6).
    Sinor and Weber measured the azeotrope at 1 atm at x = 0.332 and 58 °C."""
    th = method("VANLAAR", "ethanol", "hexane", binary_parameters=constants("vanlaar_a", "ethanol", "hexane", 2.409, 1.970))
    dilute = np.exp([ln_gamma(th, (1e-9, 1 - 1e-9))[0], ln_gamma(th, (1 - 1e-9, 1e-9))[1]])
    assert list(dilute) == pytest.approx([11.12, 7.17], abs=.01)
    state = th.flash_raw([.332, .668], P=ATM, VF=0.0)
    assert state.T == pytest.approx(273.15 + 58, abs=1.0)
    lean, rich = (th.flash_raw([x, 1 - x], P=ATM, VF=0.0).gas.zs[0] - x for x in (.25, .45))
    assert lean > 0 > rich


@pytest.mark.parametrize("package, name", [("MARGULES", "margules_a"), ("VANLAAR", "vanlaar_a")])
@pytest.mark.parametrize("P", [2e4, 1e6])
def test_two_constant_models_boil_by_modified_raoult(package, name, P):
    names, a, b = ("acetone", "methanol"), .7, .55
    th = method(package, *names, binary_parameters=constants(name, *names, a, b))
    state = th.flash_raw([.35, .65], P=P, VF=0.0)
    pure = [th.props.VaporPressures[k](state.T) for k in (0, 1)]
    partial = np.array([.35, .65]) * np.exp(ln_gamma(th, (.35, .65), state.T)) * pure
    assert float(partial.sum()) == pytest.approx(P, rel=2e-3)
    assert state.gas.zs == pytest.approx(partial / partial.sum(), abs=1e-3)


def test_no_constants_are_reported_and_give_raoult():
    for package in ("MARGULES", "VANLAAR"):
        th = method(package, "hydrogen", "decane")
        assert "missing_binary_parameter" in {i.code for i in th.issues}
        assert list(ln_gamma(th, (.4, .6))) == pytest.approx([0, 0], abs=1e-12)


@pytest.mark.parametrize("package, published", [("REGULAR", 1.212), ("FLORY", 1.179)])
def test_worked_example_heptane_and_toluene(package, published):
    """Seader and Henley, Separation Process Principles, example 2.7: γ of n-heptane at 104.52 °C and x = 0.2681, from
    V = 147.5 and 106.8 cm³/mol, δ = 7.43 and 8.914 (cal/cm³)^½."""
    model = method(package, "heptane", "toluene").flasher.liquid.GibbsExcessModel.to_T_xs(377.67, [.2681, .7319])
    assert [v * 1e6 for v in model.Vs] == pytest.approx([147.5, 106.8], rel=.005)
    assert [d / math.sqrt(4.184e6) for d in model.SPs] == pytest.approx([7.43, 8.914], rel=.005)
    assert model.gammas()[0] == pytest.approx(published, abs=.003)


@pytest.mark.parametrize("package", ["REGULAR", "FLORY"])
@pytest.mark.parametrize("T", [290.0, 350.0, 450.0])
def test_solubility_models_of_three_components(package, T):
    """RT ln γ_i = V_i (δ_i − δ̄)², and with Flory–Huggins the size term; the deviation fades with 1/T, the size term does not."""
    names, x = ("hexane", "benzene", "decane"), np.array([.2, .5, .3])
    model = method(package, *names).flasher.liquid.GibbsExcessModel.to_T_xs(T, x.tolist())
    V, delta = np.array(model.Vs), np.array(model.SPs)
    share = V / (x @ V)
    expected = V * (delta - (x * share) @ delta) ** 2 / (R * T)
    if package == "FLORY":
        expected = expected + np.log(share) + 1 - share
    assert list(np.log(model.gammas())) == pytest.approx(list(expected), rel=1e-6)
    slope = (model.to_T_xs(T + .01, x.tolist()).GE() / (T + .01) - model.to_T_xs(T - .01, x.tolist()).GE() / (T - .01)) / .02
    assert -T**2 * slope == pytest.approx(model.HE(), rel=1e-5)


@pytest.mark.parametrize("package", ["REGULAR", "FLORY"])
def test_solubility_models_at_the_ends_of_composition(package):
    th = method(package, "hexane", "decane")
    assert ln_gamma(th, (1 - 1e-9, 1e-9))[0] == pytest.approx(0, abs=1e-8) and ln_gamma(th, (1e-9, 1 - 1e-9))[1] == pytest.approx(0, abs=1e-8)
    same = method(package, "hexane", "decane").flasher.liquid.GibbsExcessModel
    V, d = same.Vs, same.SPs
    dilute = V[0] * (d[0] - d[1]) ** 2 / (R * 330.0) + (math.log(V[0] / V[1]) + 1 - V[0] / V[1] if package == "FLORY" else 0)
    assert ln_gamma(th, (1e-9, 1 - 1e-9))[0] == pytest.approx(dilute, rel=1e-6)


@pytest.mark.parametrize("package", ["REGULAR", "FLORY"])
def test_solubility_models_refuse_a_component_without_a_liquid(package):
    with pytest.raises(ValueError, match="nitrogen"):
        method(package, "nitrogen", "hexane")


# ------------------------------------------------------------------ Grayson–Streed

# Constants as printed in Torres, de Hemptinne and Machin, Oil Gas Sci. Technol. 68 (2013) 217, table 1 (doi 10.2516/ogst/2012061): simple fluid and hydrogen.
SIMPLE = (2.05135, -2.10899, 0.0, -.19396, .02282, .08852, 0.0, -.00872, -.00353, .00203)
HYDROGEN = (1.50709, 2.74283, -.0211, .00011, 0.0, .008585, 0.0, 0.0, 0.0, 0.0)


def grayson(names, x, T, P, solubility):
    """ln (ν γ): log ν = log ν0 + ω log ν1 (Chao and Seader, AIChE J. 7 (1961) 598) and regular solutions."""
    V, delta = (np.array(v) for v in zip(*solubility))
    mean = np.dot(x, V * delta) / np.dot(x, V)
    out = []
    for k, n in enumerate(names):
        t, p = T / Tc(CAS[n]), P / Pc(CAS[n])
        A = HYDROGEN if n == "hydrogen" else SIMPLE
        value = A[0] + A[1] / t + A[2] * t + A[3] * t**2 + A[4] * t**3 + (A[5] + A[6] * t + A[7] * t**2) * p + (A[8] + A[9] * t) * p**2 - math.log10(p)
        if n != "hydrogen" and t < 1:
            value += omega(CAS[n]) * (-4.23893 + 8.65808 * t - 1.2206 / t - 3.15224 * t**3 - .025 * (p - .6))
        out.append(value * math.log(10) + V[k] * (delta[k] - mean) ** 2 / (R * T))
    return out


@pytest.mark.parametrize("T, P", [(300.0, 1e6), (322.0, 3.344e6), (420.0, 1e5), (480.0, 1.5e7), (600.0, 5e6)],
                         ids=["cold", "drum", "low pressure", "high pressure", "above critical"])
def test_grayson_streed_agrees_with_a_second_calculation(T, P):
    from opd_engine.adapters.k_models import solubility
    names, x = ("hydrogen", "hexane", "benzene", "toluene"), (.05, .15, .4, .4)
    th = method("GRAYSON", *names)
    ours = th.flasher.liquid.to(T=T, P=P, zs=list(x)).lnphis()
    assert ours == pytest.approx(grayson(names, x, T, P, solubility(th.constants, th.props)), abs=1e-3)


@pytest.mark.parametrize("name", ["hexane", "toluene"])
def test_grayson_streed_boils_a_pure_liquid(name):
    """The acentric factor is defined at 0.7 Tc, so ν P is the vapour pressure there; the terms of T in log ν1 must stand in the right order.
    At 0.9 Tc the pressure is 6 % high, outside the usual 5 %: a known gap of the correlation, which must not grow."""
    th = method("GRAYSON", name)
    for (T, (P, *_)), limit in zip(PURE[name].items(), (.05, .05, .065)):
        assert th.flash_raw([1.0], T=T, VF=0.5).P == pytest.approx(P, rel=limit)


def test_grayson_streed_vapour_is_redlich_kwong():
    names, y, T, P = ("hydrogen", "hexane", "toluene"), np.array([.7, .2, .1]), 450.0, 3e6
    T_c, P_c = (np.array([f(CAS[n]) for n in names]) for f in (Tc, Pc))
    a, b = .427480233540 * R**2 * T_c**2.5 / P_c, .0866403499650 * R * T_c / P_c
    root, mean = y @ np.sqrt(a), y @ b
    A, B = root**2 * P / (R**2 * T**2.5), mean * P / (R * T)
    Z = max(z.real for z in np.roots([1, -1, A - B - B**2, -A * B]) if abs(z.imag) < 1e-9)
    expected = b / mean * (Z - 1) - math.log(Z - B) - A / B * (2 * np.sqrt(a) / root - b / mean) * math.log(1 + B / Z)
    assert method("GRAYSON", *names).flasher.gas.to(T=T, P=P, zs=y.tolist()).lnphis() == pytest.approx(list(expected), abs=1e-4)


def test_grayson_streed_in_the_drum_of_a_hydrodealkylation_plant():
    """Seader and Henley, example 2.6: 1,778 H2, 3,299 CH4, 400 benzene and 120 toluene (kmol/h) at 120 °F and 485 psia. SRK, PR and LKP condense 86.7 to
    88.2 % of the aromatics with K = 0.0151 to 0.0170 and 0.0054 to 0.0061; hydrogen differs widely among them (50 to 466)."""
    names, z = ("hydrogen", "methane", "benzene", "toluene"), [.3177, .5894, .0715, .0214]
    state = method("GRAYSON", *names).flash_raw(z, T=322.04, P=3.344e6)
    K = [y / x for y, x in zip(state.gas.zs, state.liquid0.zs)]
    condensed = 1 - state.VF * sum(state.gas.zs[2:]) / sum(z[2:])
    assert condensed == pytest.approx(.875, abs=.03)
    assert 50 < K[0] < 466 and 11 < K[1] < 17.5
    assert K[2:] == pytest.approx([.0160, .0058], rel=.2)


@pytest.mark.parametrize("package", ["SRK", "PR", "TCPR", "PRSV", "PSRK"])
def test_hydrodealkylation_drum_with_the_equations_of_state(package):
    """The same example; heavy K-values and the share condensed are those of the published equations. Methane is less soluble here than in the book:
    its interaction with benzene is fitted to measurements at 278 to 348 K (doi 10.1016/j.jct.2014.12.031), of which the coefficient that was
    used before (0.081) gives bubble pressures 10 % too low on average, 0.101 only 3 % off."""
    state = method(package, "hydrogen", "methane", "benzene", "toluene").flash_raw([.3177, .5894, .0715, .0214], T=322.04, P=3.344e6)
    K = [y / x for y, x in zip(state.gas.zs, state.liquid0.zs)]
    assert 1 - state.VF * sum(state.gas.zs[2:]) / .0929 == pytest.approx(.875, abs=.015)
    assert K[2:] == pytest.approx([.0160, .0058], rel=.1)
    assert K[1] == (pytest.approx(14.5, rel=.1) if package == "PSRK" else pytest.approx(16.3, rel=.03))


# ------------------------------------------------------------------ K-values of the user


def rachford_rice(z, K):
    return brentq(lambda V: sum(a * (k - 1) / (1 + V * (k - 1)) for a, k in zip(z, K)), 0, 1)


@pytest.mark.parametrize("T, P", [(362.0, ATM), (340.0, 5e4), (403.0, 3e5)])
def test_given_k_values_in_a_drum(T, P):
    """ln K = A + B/T + C ln T + D T + E T² at 1 atm, K ∝ 1/P; the split is that of Rachford and Rice by hand."""
    z = [.3, .4, .3]
    rows = copy.deepcopy(CURVES)
    rows[1]["coefficients"] = [4.7, -3700.0, .8, 1e-3, -1e-6]
    K = [math.exp(sum(c * f for c, f in zip(r["coefficients"], (1, 1 / T, math.log(T), T, T * T)))) * ATM / P for r in rows]
    names = ("benzene", "toluene", "hexane")
    case = one_unit({"id": "U", "type": "flash", "specs": {"temperature": q(T, "K"), "pressure": q(P, "Pa")}}, [{"id": n, "name": n, "cas": CAS[n]} for n in names],
                    {"in": st(T, P, 1, dict(zip(names, z)))}, ["vapor", "liquid"], "KVALUE")
    case["thermo"]["k_values"] = rows
    r = simulate(case)
    assert r["converged"], r["issues"]
    gas, liquid = (r["document"]["results"]["streams"][s] for s in ("OUT0", "OUT1"))
    assert gas["molar_flow"]["value"] == pytest.approx(rachford_rice(z, K), abs=1e-6)
    assert [gas["mole_fractions"][n] / liquid["mole_fractions"][n] for n in names] == pytest.approx(K, rel=1e-6)


def test_range_of_an_equation_is_checked_at_both_ends():
    def codes(T):
        case = copy.deepcopy(FLASH_DRUM)
        rows = [{"component": c["id"], "pressure": ATM, "coefficients": [10.5 - .3 * k, -3800.0], "t_min": 350.0, "t_max": 380.0} for k, c in enumerate(case["components"])]
        case["thermo"] = {"package": "KVALUE", "k_values": rows}
        case["units"][1]["specs"] = {"temperature": q(T, "K"), "pressure": q(ATM, "Pa")}
        case["streams"][0]["state"]["temperature"] = q(365.0, "K")
        case["streams"][0]["state"]["pressure"] = q(ATM, "Pa")
        return {i.code for i in ENGINE.simulate(case).issues}
    assert "k_value_range" not in codes(365.0)
    assert "k_value_range" in codes(345.0) and "k_value_range" in codes(385.0)


def table(name, temperatures, k):
    return {"component": name, "pressure": ATM, "points": [{"temperature": float(T), "k": k(T)} for T in temperatures]}


@pytest.mark.parametrize("step", [40, 20, 10])
def test_error_of_a_table_falls_with_the_square_of_its_step(step):
    """Straight lines of ln K over 1/T through a curved function: at most h² max|f''|/8 in 1/T, and exact at the points."""
    def k(T):
        return math.exp(60 - 6000 / T - 7 * math.log(T))
    from opd_engine.adapters.k_models import KCurve
    from opd_engine.models import KValue
    points = list(range(300, 421, step))
    curve = KCurve(KValue(**table("a", points, k)))
    for low, high in zip(points, points[1:]):
        h, worst = 1 / low - 1 / high, 0.0
        for s in np.linspace(0, 1, 21):
            u = 1 / high + s * h
            worst = max(worst, abs(curve.ln_k(1 / u) - math.log(k(1 / u))))
        assert worst <= 7 * high**2 * h**2 / 8 * 1.0001  # f(u) = 60 − 6000 u + 7 ln u, f'' = −7/u²
        assert worst > 0.5 * 7 * low**2 * h**2 / 8
        assert curve.ln_k(low) == pytest.approx(math.log(k(low)), abs=1e-12)


def test_a_table_and_its_equation_give_one_drum():
    names, z = ("benzene", "toluene"), [.5, .5]
    rows = [table(n, range(330, 411, 10), lambda T, c=c["coefficients"]: math.exp(c[0] + c[1] / T)) for n, c in zip(names, CURVES)]
    a, b = (method("KVALUE", *names, k_values=r).flash_raw(z, T=368.0, P=ATM) for r in (rows, CURVES[:2]))
    assert (a.VF, a.gas.zs[0], a.H()) == pytest.approx((b.VF, b.gas.zs[0], b.H()), rel=1e-6)


@pytest.mark.parametrize("T, warned", [(335.0, True), (365.0, False), (395.0, True)])
def test_a_table_is_continued_with_a_warning(T, warned):
    case = copy.deepcopy(FLASH_DRUM)
    ids = [c["id"] for c in case["components"]]
    case["thermo"] = {"package": "KVALUE", "k_values": [table(n, (340, 360, 390), lambda T, k=k: math.exp(10.5 - .4 * k - 3800 / T)) for k, n in enumerate(ids)]}
    case["units"][1]["specs"] = {"temperature": q(T, "K"), "pressure": q(ATM, "Pa")}
    case["streams"][0]["state"].update(temperature=q(365.0, "K"), pressure=q(ATM, "Pa"))
    result = ENGINE.simulate(case)
    assert result.converged and ("k_value_range" in {i.code for i in result.issues}) is warned


# ------------------------------------------------------------------ enthalpy of another method


@pytest.mark.parametrize("package, enthalpy, names, P", [("NRTL", "PR", ("ethanol", "water"), ATM), ("UNIFAC", "SRK", ("acetone", "methanol"), 5e5), ("PR", "LKP", ("propane", "butane"), 1e6),
                                                         ("SRK", "BWRS", ("methane", "propane"), 2e6), ("PRSV", "IDEAL", ("methanol", "water"), ATM), ("PSRK", "TCPR", ("acetone", "hexane"), 3e5)])
def test_equilibrium_of_one_method_with_the_enthalpy_of_another(package, enthalpy, names, P):
    plain, split, caloric = method(package, *names), method(package, *names, enthalpy=enthalpy), method(enthalpy, *names)
    a, b = (th.flash_raw([.4, .6], P=P, VF=.5) for th in (plain, split))
    assert b.T == pytest.approx(a.T, abs=1e-4) and b.gas.zs == pytest.approx(a.gas.zs, abs=1e-6)
    for phase, model in ((b.gas, caloric.flasher.gas), (b.liquid0, caloric.flasher.liquid)):
        assert phase.H() == pytest.approx(model.to(T=b.T, P=P, zs=phase.zs).H(), rel=1e-6)
    back = split.flash_raw([.4, .6], P=P, H=b.H())
    assert (back.T, back.VF) == pytest.approx((b.T, .5), rel=1e-5)


def test_heat_balance_with_the_enthalpy_of_another_method():
    """A heater across the boiling range: the duty is the enthalpy difference of the caloric method, and no energy is lost."""
    names, z = ("benzene", "toluene"), {"benzene": .5, "toluene": .5}
    case = one_unit({"id": "U", "type": "heater", "specs": {"temperature": q(420.0, "K"), "pressure": q(ATM, "Pa")}}, [{"id": n, "name": n, "cas": CAS[n]} for n in names],
                    {"in": st(300.0, ATM, 10, z)}, ["out"], "NRTL")
    case["thermo"]["enthalpy"] = "SRK"
    r = simulate(case)
    assert r["converged"], r["issues"]
    results, caloric = r["document"]["results"], method("SRK", *names)
    duty = 10 * (caloric.flasher.gas.to(T=420.0, P=ATM, zs=[.5, .5]).H() - caloric.flasher.liquid.to(T=300.0, P=ATM, zs=[.5, .5]).H())
    assert results["units"]["U"]["duty"]["value"] == pytest.approx(duty, rel=1e-6)
    assert abs(results["balance"]["overall"]["energy_error"]["value"]) < 1e-9


def test_an_unknown_enthalpy_method_is_refused():
    with pytest.raises(ValueError):
        method("NRTL", "ethanol", "water", enthalpy="NRTL")
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "PR", "enthalpy": "GERG2008"}
    assert "gerg_component" in {i.code for i in ENGINE.simulate(case).issues}


# ------------------------------------------------------------------ methods and parameters of one unit


@pytest.mark.parametrize("own", ["PRSV", "TCPR", "PSRK", "NRTL", "GRAYSON"])
def test_a_drum_with_any_method_of_its_own(own):
    (mixed, _), (whole, _) = solved(drum({"package": own})), solved(drum(flowsheet=own))
    for name in ("duty", "vapor_fraction"):
        assert mixed["units"]["F-101"][name]["value"] == pytest.approx(whole["units"]["F-101"][name]["value"], rel=1e-8)
    assert abs(mixed["balance"]["overall"]["energy_error"]["value"]) < 1e-9


def test_the_change_of_method_is_the_difference_of_the_two_enthalpies():
    """The unit reports what the streams gain when they are read in the other method: outlets minus inlets of both sides."""
    results, _ = solved(drum({"package": "SRK"}))
    unit, streams = results["units"]["F-101"], results["streams"]
    names = list(streams["S1"]["mole_fractions"])
    pr = method("PR", *names)

    def flow(s):
        z = [streams[s]["mole_fractions"][n] for n in names]
        return streams[s]["molar_flow"]["value"] * pr.flash_raw(z, T=streams[s]["temperature"]["value"], P=streams[s]["pressure"]["value"]).H()
    outside = flow("S2") + flow("S3") - flow("S1")
    assert unit["duty"]["value"] + unit["method_change"]["value"] == pytest.approx(outside, rel=1e-6)


PAIR = [(-.01, .0), (.03, .0), (.0, .06)]


@pytest.mark.parametrize("own, outside", PAIR)
def test_parameters_of_the_unit_win_inside_it(own, outside):
    case = drum({"package": "PR", "binary_parameters": kij(["benzene", "toluene"], own)})
    case["thermo"]["binary_parameters"] = kij(["benzene", "toluene"], outside)
    results, _ = solved(case)
    gas, liquid = (results["streams"][s]["mole_fractions"] for s in ("S2", "S3"))
    state = results["units"]["F-101"]
    th = method("PR", "benzene", "toluene", binary_parameters=kij(["benzene", "toluene"], own))
    feed = [results["streams"]["S1"]["mole_fractions"][n] for n in ("benzene", "toluene")]
    direct = th.flash_raw(feed, T=state["temperature"]["value"], P=state["pressure"]["value"])
    assert [gas["benzene"], liquid["benzene"]] == pytest.approx([direct.gas.zs[0], direct.liquid0.zs[0]], rel=1e-8)


def test_sets_of_two_models_do_not_mix():
    """A k_ij beside NRTL and NRTL constants beside PR are ignored by the method that does not use them."""
    nrtl = [*constants("nrtl_b", "ethanol", "water", 50.0, 600.0), {"i": "ethanol", "j": "water", "name": "nrtl_alpha", "value": .3, "source": "user"}]
    both = nrtl + kij(["ethanol", "water"], -.09)
    for package, own in (("NRTL", nrtl), ("PR", both[-1:])):
        a, b = (method(package, "ethanol", "water", binary_parameters=rows).flash_raw([.3, .7], P=ATM, VF=.4) for rows in (own, both))
        assert a.T == b.T and a.gas.zs == b.gas.zs
        none = method(package, "ethanol", "water").flash_raw([.3, .7], P=ATM, VF=.4)
        assert abs(none.T - a.T) > 1e-3


def test_two_units_with_two_sets_in_one_flowsheet():
    """Two drums in series, each with its own k_ij: each is the drum that a flowsheet with only that value would have."""
    pair, z = ["methane", "propane"], [.4, .6]
    sets, T, P = (.0, .08), (280.0, 255.0), (3e6, 1e6)
    case = one_unit({"id": "A", "type": "flash", "specs": {"temperature": q(T[0], "K"), "pressure": q(P[0], "Pa")}, "thermo": {"package": "PR", "binary_parameters": kij(pair, sets[0])}},
                    [{"id": n, "name": n, "cas": CAS[n]} for n in pair], {"in": st(T[0], P[0], 1, dict(zip(pair, z)))}, ["vapor", "liquid"], "PR")
    case["units"] = [u for u in case["units"] if u["id"] != "PROD1"] + [
        {"id": "B", "type": "flash", "specs": {"temperature": q(T[1], "K"), "pressure": q(P[1], "Pa")}, "thermo": {"package": "PR", "binary_parameters": kij(pair, sets[1])}},
        {"id": "V", "type": "product"}, {"id": "L", "type": "product"}]
    case["streams"][-1]["to"] = {"unit": "B", "port": "in"}
    case["streams"] += [{"id": s, "from": {"unit": "B", "port": p}, "to": {"unit": s, "port": "in"}} for s, p in (("V", "vapor"), ("L", "liquid"))]
    r = simulate(case)
    assert r["converged"], r["issues"]
    streams = r["document"]["results"]["streams"]
    feed = z
    for k, (gas, liquid) in enumerate((("OUT0", "OUT1"), ("V", "L"))):
        direct = method("PR", *pair, binary_parameters=kij(pair, sets[k])).flash_raw(feed, T=T[k], P=P[k])
        assert streams[gas]["mole_fractions"]["methane"] == pytest.approx(direct.gas.zs[0], rel=1e-8)
        assert streams[liquid]["mole_fractions"]["methane"] == pytest.approx(direct.liquid0.zs[0], rel=1e-8)
        feed = direct.liquid0.zs


def test_liquid_constants_of_the_light_hydrocarbons():
    """Volumes and solubility parameters printed by Chao and Seader for butane to hexane are those of the real liquids at 25 °C, so the data bank
    must agree; heavier gases of the table are fitted values, which grow steadily along the series."""
    from opd_engine.adapters.k_models import solubility
    names = ("ethane", "propane", "butane", "pentane", "hexane")
    th = method("GRAYSON", *names)
    volumes, deltas = zip(*solubility(th.constants, th.props))
    assert list(volumes) == sorted(volumes) and list(deltas) == sorted(deltas)
    for k in (2, 3, 4):
        V, H = th.props.VolumeLiquids[k](298.15, 5e5), th.props.EnthalpyVaporizations[k](298.15)
        assert volumes[k] == pytest.approx(V, rel=.015)
        assert deltas[k] == pytest.approx(math.sqrt((H - R * 298.15) / V), rel=.02)


def test_gases_of_psrk_carry_their_own_group():
    """Each gas is one group of the published table; the name of the group must be the formula of the gas."""
    from thermo.unifac import PSRKSG

    from opd_engine.adapters.psrk import GASES
    formula = {"7664-41-7": "NH3", "630-08-0": "CO", "1333-74-0": "H2", "7783-06-4": "H2S", "7727-37-9": "N2", "7440-37-1": "Ar", "74-82-8": "CH4", "7782-44-7": "O2",
               "7446-09-5": "SO2", "10102-43-9": "NO", "10024-97-2": "N2O", "2551-62-4": "SF6", "7440-01-9": "Ne", "7439-90-9": "Kr", "7440-63-3": "Xe",
               "7647-01-0": "HCl", "463-58-1": "COS", "7440-59-7": "He"}
    assert set(formula) <= set(GASES)
    assert {cas: PSRKSG[GASES[cas]].group.upper() for cas in formula} == {cas: name.upper() for cas, name in formula.items()}
