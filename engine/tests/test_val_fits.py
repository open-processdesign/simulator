"""Binary parameters fitted to data, petroleum cuts from assays and the Hayden–O'Connell virial equation (T562, T581, T583 to T586).

The data for the fits come from the equations of NRTL, Wilson, UNIQUAC, Peng–Robinson and Soave written out again in
`test_val_phases.py`, so a fit has to find the parameters of a second calculation and not those of the engine; or from the
measurements of the validation cases.
"""

import json
import math
import random
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Lee_Kesler
from scipy.optimize import brentq
from test_val_phases import CAS, Cubic, activity, thermo

from opd_engine.adapters.hoc import second_virial, vapor
from opd_engine.assay import Assay, characterize
from opd_engine.regression import _bubble, _with_parameters
from opd_engine.models import BinaryParameter, load
from opd_engine.runtime import assay, regress

R = 8.31446261815324
ATM = 101325.0
CASES = Path(__file__).resolve().parents[2] / "validation"

# ------------------------------------------------------------------ activity models (T583 to T585)

ACTIVITY = {"NRTL": ("nrtl_b", (150.0, 420.0)), "WILSON": ("wilson_b", (-120.0, -380.0)), "UNIQUAC": ("uniquac_b", (-50.0, -210.0))}
XS = (0.05, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9)
PAIR = ("ethanol", "heptane")
_PURE = {}


def psat(name, T):
    if name not in _PURE:
        _PURE[name] = thermo("IDEAL", name)
    return _PURE[name].flash_raw([1.0], T=T, VF=0.0).P


def sizes(package, names):
    if package != "UNIQUAC":
        return {}
    model = thermo("UNIQUAC", *names).flasher.liquid.GibbsExcessModel
    return {"r": np.array(model.rs), "qs": np.array(model.qs)}


def bubble(package, b, names, x, T, **size):
    """Pressure and vapour fraction over the second calculation: P = Σ x γ Psat."""
    matrix = np.array([[0.0, b[0]], [b[1], 0.0]])
    gamma = np.exp(activity(package, [x, 1 - x], T, matrix, **size))
    p = np.array([x, 1 - x]) * gamma * [psat(n, T) for n in names]
    return float(p.sum()), float(p[0] / p.sum())


def points(package, b, names, T=None, P=None, xs=XS):
    size = sizes(package, names)
    rows = []
    for x in xs:
        t = T or brentq(lambda t: bubble(package, b, names, x, t, **size)[0] - P, 230, 480, xtol=1e-9)
        p, y = bubble(package, b, names, x, t, **size)
        rows.append({"temperature": t, "pressure": p, "x": x, "y": y})
    return rows


def WILSON_A(names):
    """Λ = exp(b/T) as in the second calculation; else the engine takes a_ij from the liquid volumes."""
    return [{"i": a, "j": b, "name": "wilson_a", "value": 0.0, "source": "user"} for a, b in (names, names[::-1])]


def document(package, names):
    return {"components": [{"id": n, "name": n, "cas": {**CAS, "acetonitrile": "75-05-8"}[n]} for n in names],
            "thermo": {"package": package, "binary_parameters": WILSON_A(names) if package == "WILSON" else []}}


def fit(package, names, data, **more):
    r = regress(document(package, names), {"i": names[0], "j": names[1], "data": data, **({"alpha": 0.3} if package == "NRTL" else {}), **more})
    assert r["ok"], r["issues"]
    return r


def fitted(r, name):
    return [p["value"] for p in r["parameters"] if p["name"] == name]


@pytest.mark.parametrize("package", ACTIVITY)
@pytest.mark.parametrize("condition", [{"T": 260.0}, {"T": 430.0}, {"P": 2e3}, {"P": 1e6}], ids=["cold", "hot", "2kPa", "1MPa"])
def test_parameters_of_a_second_calculation_are_found(package, condition):
    name, b = ACTIVITY[package]
    r = fit(package, PAIR, points(package, b, PAIR, **condition))
    assert fitted(r, name) == pytest.approx(b, rel=2e-3)
    assert r["pressure_deviation"] < 1e-4 and r["vapor_deviation"] < 1e-4
    assert r["consistency"]["index"] <= 2


@pytest.mark.parametrize("package", ACTIVITY)
def test_many_parameters_are_found(package):
    """Six pairs of parameters of a miscible liquid, drawn at random."""
    rng = random.Random(0)
    name, b = ACTIVITY[package]
    for _ in range(6):
        true = tuple(v * rng.uniform(0.2, 1.1) for v in b)
        assert fitted(fit(package, PAIR, points(package, true, PAIR, T=340.0)), name) == pytest.approx(true, rel=5e-3, abs=0.5)


@pytest.mark.parametrize("package", ACTIVITY)
def test_ideal_data_give_an_ideal_liquid(package):
    """Raoult's law for benzene and toluene: whatever the parameters are, γ∞ is 1 within 0.5 %."""
    names, T = ("benzene", "toluene"), 350.0
    p1, p2 = (psat(n, T) for n in names)
    data = [{"temperature": T, "pressure": x * p1 + (1 - x) * p2, "x": x, "y": x * p1 / (x * p1 + (1 - x) * p2)} for x in XS]
    r = fit(package, names, data)
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], **document(package, names)})
    th = _with_parameters(fs, "none", (), [BinaryParameter(**p) for p in r["parameters"]])
    ends = [th.flasher.liquid.to(T=T, P=ATM, zs=[x, 1 - x]).gammas()[k] for k, x in ((0, 1e-9), (1, 1 - 1e-9))]
    assert ends == pytest.approx([1, 1], abs=5e-3)


@pytest.mark.parametrize("package", ACTIVITY)
def test_exchanged_components_exchange_the_parameters(package):
    name, b = ACTIVITY[package]
    data = points(package, b, PAIR, T=340.0)
    turned = [{**d, "x": 1 - d["x"], "y": 1 - d["y"]} for d in data]
    r = fit(package, PAIR[::-1], turned)
    assert fitted(r, name) == pytest.approx(b[::-1], rel=2e-3)


@pytest.mark.parametrize("package", ACTIVITY)
def test_azeotrope_of_the_fit_is_that_of_the_data(package):
    """Data on one side of the azeotrope only: the fit puts it where the second calculation has it (y = x)."""
    name, b = ACTIVITY[package]
    size, T = sizes(package, PAIR), 340.0
    azeotrope = brentq(lambda x: bubble(package, b, PAIR, x, T, **size)[1] - x, 0.02, 0.98)
    r = fit(package, PAIR, points(package, b, PAIR, T=T, xs=[azeotrope * f for f in (0.05, 0.15, 0.3, 0.5, 0.7, 0.9)]))
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], **document(package, PAIR)})
    th = _with_parameters(fs, "none", (), [BinaryParameter(**p) for p in r["parameters"]])
    assert brentq(lambda x: _bubble(th, T, x)[1] - x, 0.02, 0.98) == pytest.approx(azeotrope, abs=2e-3)


@pytest.mark.parametrize("package", ACTIVITY)
def test_standard_errors_are_those_of_the_second_calculation(package):
    """Scatter of 0.5 % in P and 0.003 in y. Covariance s² (JᵀJ)⁻¹ with the derivatives of the second calculation at the fitted
    values; and the true parameters lie within four standard errors."""
    name, b = ACTIVITY[package]
    rng = random.Random(1)
    data = [{**d, "pressure": d["pressure"] * (1 + rng.gauss(0, 0.005)), "y": d["y"] + rng.gauss(0, 0.003)} for d in points(package, b, PAIR, T=340.0)]
    r = fit(package, PAIR, data)
    found, size = np.array(fitted(r, name)), sizes(package, PAIR)

    def residuals(p):
        out = []
        for d in data:
            P, y = bubble(package, p, PAIR, d["x"], d["temperature"], **size)
            out += [(P / d["pressure"] - 1) / 0.01, (y - d["y"]) / 0.01]
        return np.array(out)

    J = np.column_stack([(residuals(found + h) - residuals(found - h)) / 0.02 for h in np.eye(2) * 0.01])
    variance = float(residuals(found) @ residuals(found)) / (len(J) - 2)
    expected = np.sqrt(np.diag(np.linalg.inv(J.T @ J)) * variance)
    errors = np.array([e["value"] for e in r["standard_errors"]])
    assert errors == pytest.approx(expected, rel=0.01)
    assert (np.abs(found - b) < 4 * errors).all()
    assert np.abs(J.T @ residuals(found)).max() < 0.05 * np.abs(J).max()  # the fit is a minimum of the second calculation too


def measured(case):
    data = json.loads((CASES / f"{case}.case.json").read_text(encoding="utf-8"))
    ids = [c["id"] for c in data["components"]]
    rows = []
    for p in data["points"]:
        T = p.get("temperature") or data["fixed"]["temperature"]["value"]
        P = (p.get("pressure") or data["fixed"]["pressure"]["value"]) * 1e3
        rows.append({"temperature": T, "pressure": P, "x": p["x"][ids[0]], "y": p["y"][ids[0]]})
    return tuple(ids), rows


@pytest.mark.parametrize("package", ACTIVITY)
@pytest.mark.parametrize("case", ["acetone-methanol-1atm", "methanol-acetonitrile-1atm"])
def test_fit_to_measured_mixtures(package, case):
    """Data of NIST ThermoML (sources in the cases): P within 1.5 % and y within 0.01 on average, the scatter of such measurements."""
    names, data = measured(case)
    r = fit(package, names, data)
    assert r["pressure_deviation"] < 0.015 and r["vapor_deviation"] < 0.01


@pytest.mark.parametrize("package", ACTIVITY)
@pytest.mark.parametrize("change, code", [({"data": []}, "regression_too_few"), ({"data": [{"temperature": -1, "pressure": 1e5, "x": .5}]}, "regression_data"),
                                          ({"data": [{"temperature": 300, "pressure": 1e5, "x": True}]}, "regression_data"),
                                          ({"data": [{"temperature": 300, "pressure": 1e5, "x": v} for v in (0, 1, 0, 1)]}, "regression_too_few"),
                                          ({"j": "argon"}, "unknown_component")])
def test_unusable_data_are_refused(package, change, code):
    name, b = ACTIVITY[package]
    r = regress(document(package, PAIR), {"i": PAIR[0], "j": PAIR[1], "data": points(package, b, PAIR, T=340.0, xs=(.2, .5, .8)), **change})
    assert not r["ok"] and code in {i["code"] for i in r["issues"]}


# ------------------------------------------------------------------ cubic equations of state (T586)


def cubic_bubble(eos, T, x, P):
    """Bubble pressure and vapour by successive substitution on the second calculation."""
    z = np.array([x, 1 - x])
    y = z.copy()
    for step in range(3000):
        liquid = eos.solve(T, P, z, "l")[1]
        if step == 0:
            y = z * eos.Pc / P * np.exp(5.4 * (1 - eos.Tc / T))
            y /= y.sum()
        K = np.exp(liquid - eos.solve(T, P, y, "g")[1])
        total = float((z * K).sum())
        new = z * K / total
        change = abs(total - 1) + float(np.abs(new - y).max())
        P, y = P * total**0.7, new
        if change < 1e-12:
            return P, float(y[0])
    raise AssertionError("no bubble point")


def cubic_points(package, k, names, T, xs, start):
    eos = Cubic(package, names, k)
    rows = []
    for x in xs:
        P, y = cubic_bubble(eos, T, x, start)
        rows.append({"temperature": T, "pressure": P, "x": x, "y": y})
        start = P
    return rows


STATES = {"cold": (("ethane", "propane"), 180.0, 0.03, 4e4), "hot": (("propane", "pentane"), 390.0, 0.02, 1.2e6), "thin": (("butane", "hexane"), 230.0, 0.01, 2e3),
          "dense": (("methane", "propane"), 250.0, 0.04, 1.5e6), "negative": (("propane", "benzene"), 330.0, -0.03, 2e5)}


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("state", STATES)
def test_interaction_parameter_of_a_second_calculation_is_found(package, state):
    names, T, k, start = STATES[state]
    data = cubic_points(package, k, names, T, (.1, .2, .3, .45, .6), start)
    if state == "thin":
        assert data[0]["pressure"] < 1e4
    if state == "dense":
        assert data[-1]["pressure"] > 5e6
    r = fit(package, names, data)
    assert fitted(r, "kij") == pytest.approx([k], abs=2e-4)
    assert r["pressure_deviation"] < 1e-4


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_interaction_parameter_does_not_depend_on_the_order(package):
    names, T, k, start = STATES["cold"]
    data = cubic_points(package, k, names, T, (.1, .3, .6), start)
    turned = [{**d, "x": 1 - d["x"], "y": 1 - d["y"]} for d in data]
    assert fitted(fit(package, names[::-1], turned), "kij") == pytest.approx(fitted(fit(package, names, data), "kij"), abs=1e-5)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_two_alike_molecules_need_no_parameter(package):
    """Propane and n-butane at 313 K, measured (Seong, Yoo and Lim 2008): k_ij is zero within 0.02."""
    names, data = measured("propane-butane-313k")
    r = fit(package, names, data)
    assert abs(fitted(r, "kij")[0]) < 0.02
    assert r["pressure_deviation"] < 0.02 and r["vapor_deviation"] < 0.01


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("case", ["co2-propane-273k", "co2-propane-303k"])
def test_fit_to_carbon_dioxide_and_propane(package, case):
    """Measured by Kim and Kim (2005); at 303.15 K just below the critical temperature of carbon dioxide. The k_ij of the literature are
    0.12 to 0.15 (0.1315 in the ChemSep table for PR), and the fit stays within 3 % in pressure and 0.015 in y."""
    names, data = measured(case)
    r = fit(package, names, data)
    assert 0.11 < fitted(r, "kij")[0] < 0.15
    assert r["pressure_deviation"] < 0.03 and r["vapor_deviation"] < 0.015
    assert r["standard_errors"][0]["value"] < 0.01


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_standard_error_of_the_interaction_parameter(package):
    names, T, k, start = STATES["cold"]
    rng = random.Random(2)
    exact = cubic_points(package, k, names, T, (.1, .2, .3, .45, .6), start)
    data = [{**d, "pressure": d["pressure"] * (1 + rng.gauss(0, 0.005)), "y": d["y"] + rng.gauss(0, 0.003)} for d in exact]
    r = fit(package, names, data)
    found = fitted(r, "kij")[0]

    def residuals(value):
        eos, out = Cubic(package, names, value), []
        for d in data:
            P, y = cubic_bubble(eos, T, d["x"], d["pressure"])
            out += [(P / d["pressure"] - 1) / 0.01, (y - d["y"]) / 0.01]
        return np.array(out)

    J = (residuals(found + 1e-4) - residuals(found - 1e-4)) / 2e-4
    expected = math.sqrt(residuals(found) @ residuals(found) / (len(J) - 1) / (J @ J))
    error = r["standard_errors"][0]["value"]
    assert error == pytest.approx(expected, rel=0.02)
    assert abs(found - k) < 4 * error


# ------------------------------------------------------------------ petroleum cuts (T581)

FRACTIONS = (0, .1, .3, .5, .7, .9, 1.0)


def kelvin(F):
    return (F + 459.67) / 1.8


def test_gasoline_example_of_the_school_of_mines():
    """J. Jechura, Colorado School of Mines, CBEN 409, feedstocks and products, "D86 conversion example", °F, read on 24 December 2026.
    A second textbook (Fahim, Al-Sahhaf and Elkilani 2010) prints 0.7750 for the exponent from 70 to 90 %; these slides (0.75497)
    agree with the module."""
    d86 = (91, 128, 174, 218, 267, 330, 415)
    tbp = (14.3, 79.5, 155.6, 218.4, 279.9, 349.3, 538.0)
    result = characterize(Assay(basis="ASTM_D86", curve=[(x, kelvin(t)) for x, t in zip(FRACTIONS, d86)], cut_boundaries=[.5, 1], specific_gravity=.78))
    assert [t * 1.8 - 459.67 for _, t in result["tbp_curve"]] == pytest.approx(tbp, abs=0.3)


def test_conversion_by_hand_in_fahrenheit():
    """The constants as published, for differences in °F: TBP50 = 0.8718 T50^1.0258 and ΔTBP = A ΔT^B."""
    A = (7.4012, 4.9004, 3.0305, 2.5282, 3.0419, .11798)
    B = (.60244, .71644, .80076, .82002, .75497, 1.6606)
    rng = random.Random(0)
    for _ in range(20):
        steps = [rng.uniform(5, limit) for limit in (90, 200, 200, 140, 90, 90)]
        d86 = [rng.uniform(60, 120)]
        for step in steps:
            d86.append(d86[-1] + step)
        if d86[3] > 590:
            continue
        gaps = [a * s**b for a, b, s in zip(A, B, steps)]
        middle = .8718 * d86[3] ** 1.0258
        expected = [middle - sum(gaps[k:3]) for k in range(3)] + [middle + sum(gaps[3:k]) for k in range(3, 7)]
        curve = [(x, kelvin(t)) for x, t in zip(FRACTIONS, d86)]
        result = characterize(Assay(basis="ASTM_D86", curve=curve, cut_boundaries=[.45, .55], specific_gravity=.8))
        assert [t * 1.8 - 459.67 for _, t in result["tbp_curve"]] == pytest.approx(expected, abs=0.4)


# Boiling point K, relative density 60/60 °F, molar mass g/mol, Tc K, Pc bar (CRC Handbook of Chemistry and Physics, as shipped with
# `chemicals`; relative densities from its liquid densities at 15.6 °C)
PURE_CUTS = {"n-heptane": (371.6, .6883, 100.20, 540.2, 27.4), "toluene": (383.7, .8719, 92.14, 591.8, 41.1),
             "n-hexadecane": (559.9, .7777, 226.44, 723.0, 14.0), "n-eicosane": (617.2, .7844, 282.55, 768.0, 10.7)}


@pytest.mark.parametrize("name", PURE_CUTS)
def test_narrow_cuts_have_the_constants_of_real_compounds(name):
    """The correlations are averages over oil fractions; single compounds lie within 8 % in molar mass and 10 % in Pc, and 2 % in Tc."""
    Tb, gravity, M, Tc, Pc = PURE_CUTS[name]
    cut, = characterize(Assay(basis="TBP", curve=[(0, Tb - .5), (1, Tb + .5)], cut_boundaries=[0, 1], specific_gravity=gravity))["cuts"]
    assert cut["molar_mass_kg_mol"] * 1000 == pytest.approx(M, rel=0.08)
    assert cut["critical_temperature_K"] == pytest.approx(Tc, rel=0.02)
    assert cut["critical_pressure_Pa"] / 1e5 == pytest.approx(Pc, rel=0.10)


#: CAS number and relative density 60/60 °F of single compounds from C6 to C20
COMPOUNDS = {"110-54-3": .6641, "142-82-5": .6883, "111-65-9": .7069, "124-18-5": .7346, "112-40-3": .7535, "544-76-3": .7777, "112-95-8": .7844,
             "71-43-2": .8845, "108-88-3": .8719, "110-82-7": .7836, "100-41-4": .8716}


def test_constants_of_eleven_compounds_are_right_on_average():
    """Against the critical constants of `chemicals` (CRC Handbook, NIST): no constant is off by more than 3 % on average."""
    import chemicals

    sums = dict.fromkeys(("molar_mass_kg_mol", "critical_temperature_K", "critical_pressure_Pa", "critical_volume_m3_mol"), 0.0)
    for cas, gravity in COMPOUNDS.items():
        Tb = chemicals.Tb(cas)
        cut, = characterize(Assay(basis="TBP", curve=[(0, Tb), (1, Tb)], cut_boundaries=[0, 1], specific_gravity=gravity))["cuts"]
        for name, value in zip(sums, (chemicals.MW(cas) / 1000, chemicals.Tc(cas), chemicals.Pc(cas), chemicals.Vc(cas))):
            sums[name] += (cut[name] / value - 1) / len(COMPOUNDS)
    assert all(abs(v) < 0.03 for v in sums.values()), sums


def test_a_flat_curve_is_one_substance():
    result = characterize(Assay(basis="TBP", curve=[(0, 420.0), (1, 420.0)], cut_boundaries=[0, .3, .7, 1], specific_gravity=.76))
    first, *others = result["cuts"]
    assert first["mean_boiling_point_K"] == pytest.approx(420)
    for cut, width in zip(others, (.4, .3)):
        assert cut["molar_mass_kg_mol"] == pytest.approx(first["molar_mass_kg_mol"]) and cut["mole_fraction_within_cuts"] == pytest.approx(width)


def test_mole_fractions_follow_from_volume_density_and_molar_mass():
    result = characterize(Assay(basis="TBP", curve=[(0, 350), (.5, 425), (1, 510)], cut_boundaries=[0, .4, 1], specific_gravity=[.70, .82]))
    moles = [width * gravity / cut["molar_mass_kg_mol"] for width, gravity, cut in zip((.4, .6), (.70, .82), result["cuts"])]
    assert list(result["mole_fractions"].values()) == pytest.approx([m / sum(moles) for m in moles])
    denser = characterize(Assay(basis="TBP", curve=[(0, 350), (.5, 425), (1, 510)], cut_boundaries=[0, .4, 1], specific_gravity=[.70, .90]))
    assert denser["cuts"][1]["critical_pressure_Pa"] > result["cuts"][1]["critical_pressure_Pa"]
    assert denser["cuts"][1]["molar_mass_kg_mol"] < result["cuts"][1]["molar_mass_kg_mol"]


def test_more_cuts_keep_the_mean_boiling_point():
    request = {"basis": "TBP", "curve": [[0, 350], [.2, 390], [.5, 425], [.8, 470], [1, 510]], "specific_gravity": .78}
    exact = sum((b - a) * (s + t) / 2 for (a, s), (b, t) in zip(request["curve"], request["curve"][1:]))
    masses = []
    for count in (1, 5, 10, 20):
        result = assay({**request, "cut_count": count})
        assert result["values"]["boiling_point"]["value"] == pytest.approx(exact, rel=1e-9)
        masses.append(result["values"]["molar_mass"]["value"])
    assert abs(masses[3] - masses[2]) < 0.4 * abs(masses[2] - masses[1])  # and the molar mass converges


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("P", [1e4, ATM, 1e6])
def test_a_narrow_cut_boils_where_lee_and_kesler_say(package, P):
    """Its acentric factor comes from their vapour-pressure equation, so at 1 atm the cut boils at its mean boiling point. At 10 kPa and
    1 MPa the cubic equation follows theirs within 2.5 K."""
    from opd_engine.adapters.reference import _Thermo

    result = characterize(Assay(basis="TBP", curve=[(0, 449.5), (1, 450.5)], cut_boundaries=[0, 1], specific_gravity=.77))
    cut, = result["cuts"]
    th = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": result["components"], "thermo": {"package": package},
                       "units": [], "streams": []}))
    constants = cut["critical_temperature_K"], cut["critical_pressure_Pa"], cut["acentric_factor"]
    expected = brentq(lambda T: Lee_Kesler(T, *constants) - P, 300, 0.99 * constants[0])
    assert expected == pytest.approx(450, abs=0.1) or P != ATM
    assert th.flash([1.0], P=P, VF=0.0).T == pytest.approx(expected, abs=1.0 if P == ATM else 2.5)


# ------------------------------------------------------------------ Hayden and O'Connell (T562)

#: Lawrence Berkeley Laboratory report, escholarship.org/uc/item/2d2148bx, Tables 3 and 4, read on 24 December 2026: contributions to
#: the second virial coefficient, cm³/mol: free, metastable with bound, associated, sum. Critical data in K and bar, radius of
#: gyration in Å, dipole moment in debye. The scan is hard to read in places (its value for the free term of water at 363 K is
#: 0.5 away from ours; the other terms agree within 0.3 % and the sums within 2.5).
ETHANOL, WATER = (516.26, 63.835, 2.250, 1.69, 1.40), (647.37, 221.20, .615, 1.83, 1.70)
SOLVATION = 1.55
VIRIAL = {("ethanol", 303.15): (-121.8, -450.9, -1400.3, -1973.0), ("ethanol", 333.15): (-88.6, -365.2, -749.8, -1203.6),
          ("ethanol", 363.15): (-62.2, -306.4, -444.9, -813.5), ("cross", 303.15): (-90.5, -243.1, -1427.3, -1760.9),
          ("cross", 333.15): (-57.2, -202.0, -715.1, -974.3), ("cross", 363.15): (-33.7, -173.1, -401.5, -608.3),
          ("water", 333.15): (-36.6, -198.9, -697.0, -932.5), ("water", 363.15): (-18.3, -166.9, -370.2, -555.4)}


def effective(Tc, Pc, radius, dipole, eta):
    """Parameters of a pure component after the angle averaging of the paper: ε/k, σ (Å), shape, reduced dipole."""
    shape = .006026 * radius + .02096 * radius**2 - .001366 * radius**3
    sigma = (2.44 - shape) * (1.0133 * Tc / Pc) ** (1 / 3)
    energy = Tc * (.748 + .91 * shape - .4 * eta / (2 + 20 * shape))
    if dipole > 1.45:
        xi = 1.7941e7 * dipole**4 / ((2.882 - 1.882 * shape / (.03 + shape)) * Tc * sigma**6 * energy)
        c1, c2 = (16 + 400 * shape) / (10 + 400 * shape), 3 / (10 + 400 * shape)
        energy, sigma = energy * (1 - xi * c1 * (1 - xi * (1 + c1) / 2)), sigma * (1 + xi * c2) ** (1 / 3)
    return energy, sigma, shape


def record(energy, sigma, shape, dipoles, eta):
    return {"epsilon_over_k": energy, "sigma": sigma * 1e-10, "shape": shape, "reduced_dipole": 7243.8 * dipoles / (energy * sigma**3), "association": eta}


def pair_records():
    a, w = effective(*ETHANOL), effective(*WATER)
    cross = .7 * math.sqrt(a[0] * w[0]) + .6 / (1 / a[0] + 1 / w[0]), math.sqrt(a[1] * w[1]), (a[2] + w[2]) / 2
    return {"ethanol": record(*a, ETHANOL[3] ** 2, ETHANOL[4]), "water": record(*w, WATER[3] ** 2, WATER[4]),
            "cross": record(*cross, ETHANOL[3] * WATER[3], SOLVATION)}


@pytest.mark.parametrize("pair, T", VIRIAL)
def test_published_virial_coefficients_of_ethanol_and_water(pair, T):
    terms = second_virial(T, **pair_records()[pair])
    free, bound, associated, total = VIRIAL[pair, T]
    assert terms["free"] * 1e6 == pytest.approx(free, abs=0.6)
    assert terms["bound"] * 1e6 == pytest.approx(bound, abs=1.0)
    assert terms["chemical"] * 1e6 == pytest.approx(associated, rel=0.005)
    assert terms["total"] * 1e6 == pytest.approx(total, rel=0.004)


def hoc_mixture(T, P, y):
    p = pair_records()
    return vapor(T, P, list(y), [{"i": 0, "j": 0, **p["ethanol"]}, {"i": 0, "j": 1, **p["cross"]}, {"i": 1, "j": 1, **p["water"]}])


@pytest.mark.parametrize("P, limit", [(1.0, 1e-6), (2e4, 1e-3), (1e5, 5e-3)])
def test_fugacity_from_the_published_coefficients(P, limit):
    """ln φ1 = (2 y1 B11 + 2 y2 B12 − B) P/RT with the printed sums at 333 K."""
    y, T = (.3, .7), 333.15
    b11, b12, b22 = (VIRIAL[k, T][3] * 1e-6 for k in ("ethanol", "cross", "water"))
    b = y[0] ** 2 * b11 + 2 * y[0] * y[1] * b12 + y[1] ** 2 * b22
    r = hoc_mixture(T, P, y)
    assert r["Z"] == pytest.approx(1 + b * P / (R * T), abs=limit)
    assert r["ln_phi"] == pytest.approx([(2 * (y[0] * b11 + y[1] * b12) - b) * P / (R * T), (2 * (y[0] * b12 + y[1] * b22) - b) * P / (R * T)], abs=limit)


def test_fugacity_is_the_derivative_of_the_residual_gibbs_energy():
    """ln φ_i = ∂(n B P/RT)/∂n_i, and one component alone has ln φ = B P/RT."""
    T, P, n, h = 350.0, 5e4, np.array([.4, .6]), 1e-5

    def energy(moles):
        r = hoc_mixture(T, P, moles / moles.sum())
        return moles.sum() * r["B_m3_mol"] * P / (R * T)

    slopes = [(energy(n + d) - energy(n - d)) / (2 * h) for d in np.eye(2) * h]
    assert hoc_mixture(T, P, n)["ln_phi"] == pytest.approx(slopes, abs=1e-8)
    alone = hoc_mixture(T, P, (1.0, 0.0))
    assert alone["ln_phi"][0] == pytest.approx(second_virial(T, **pair_records()["ethanol"])["total"] * P / (R * T), rel=1e-12)


def test_saturated_vapour_and_the_end_of_the_virial_equation():
    """Ethanol at its boiling point, 351.4 K and 1 atm: accepted, with Z a few per cent below 1; refused once Z would be negative."""
    p = [{"i": 0, "j": 0, **pair_records()["ethanol"]}]
    r = vapor(351.4, ATM, [1.0], p)
    assert 0.95 < r["Z"] < 0.98 and r["abs_Bp_RT"] < 0.05
    with pytest.raises(ValueError):
        vapor(351.4, 40 * ATM, [1.0], p)


@pytest.mark.parametrize("change", [{"association": 4.5}, {"association": -1}, {"sigma": 0}, {"epsilon_over_k": -5}, {"reduced_dipole": -1}, {"shape": math.nan}])
def test_wrong_pair_data_are_refused(change):
    """An association parameter of 4.5 is that of the carboxylic acids, whose pairs need another theory."""
    with pytest.raises(ValueError):
        second_virial(350.0, **{**pair_records()["ethanol"], **change})


def test_scaling_of_the_units():
    """B is a volume: molecules twice as large have eight times the B; without association only T and ε/k in a ratio count."""
    p = {**pair_records()["ethanol"], "association": 0.0}
    b = second_virial(350.0, **p)["total"]
    assert second_virial(350.0, **{**p, "sigma": 2 * p["sigma"]})["total"] == pytest.approx(8 * b, rel=1e-12)
    assert second_virial(700.0, **{**p, "epsilon_over_k": 2 * p["epsilon_over_k"]})["total"] == pytest.approx(b, rel=1e-12)


#: Density at 300 K and 1 bar from reference equations of state (Wolfram ThermodynamicData, 24 December 2026), kg/m³; molar mass g/mol,
#: Tc K, Pc bar, acentric factor (CRC Handbook)
GASES = {"methane": (.6442543, 16.0425, 190.56, 45.99, .0115), "propane": (1.795962, 44.0956, 369.83, 42.48, .152), "butane": (2.399795, 58.1222, 425.12, 37.96, .200)}


@pytest.mark.parametrize("name", GASES)
def test_non_polar_gases_against_reference_equations(name):
    """For a molecule without a dipole the shape is the acentric factor; B from the measured density within 6 % or 4 cm³/mol, a spread usual for the
    correlation, and at 1 bar that is 0.2 % of the density at most."""
    density, M, Tc, Pc, omega = GASES[name]
    T, P = 300.0, 1e5
    measured_b = (P * M / 1000 / (density * R * T) - 1) * R * T / P
    sigma, energy = (2.44 - omega) * (1.0133 * Tc / Pc) ** (1 / 3), Tc * (.748 + .91 * omega)
    assert second_virial(T, **record(energy, sigma, omega, 0.0, 0.0))["total"] == pytest.approx(measured_b, rel=0.06, abs=4e-6)
