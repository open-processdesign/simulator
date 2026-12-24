"""Reactors against published examples, tables and measurements (T734 to T769).

- NIST-JANAF tables (janaf.nist.gov: CO C-093, CO2 C-095, H2O H-064, H2 H-050, NH3 H-083), 1 bar standard state.
- H. S. Fogler, Elements of Chemical Reaction Engineering, web pages of the University of Michigan: summary of chapter 5 (2 A → B),
  lecture 14 (adiabatic isomerization of butane), summary example 3-4 (benzene diazonium chloride), R12-2 (fluidised bed).
- O. Levenspiel, Chemical Reaction Engineering, example 21.2, and Fogler's hydrodemethylation of toluene, both as worked in the
  lecture notes CHE-S402 of CSJM University (chapters 9 and 6).
- Ammonia: Haber and co-workers at 30 atm, and observations at 300 and 600 atm, as tabulated at nitrogen.atomistry.com.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from opd_engine import catalyst  # noqa: E402
from opd_engine.adapters.equilibrium import ln_k  # noqa: E402
from opd_engine.adapters.reference import _Thermo  # noqa: E402
from opd_engine.calc import run  # noqa: E402
from opd_engine.fluidised_bed import fluidised_bed  # noqa: E402
from opd_engine.kinetic_regression import fit_kinetics  # noqa: E402
from opd_engine.models import load  # noqa: E402
from opd_engine.packed_bed import packed_bed  # noqa: E402
from opd_engine.runtime import batch, catalyst_life  # noqa: E402
from test_equilibrium_reactor import NH3, NH3_RXN, WGS, WGS_RXN, doc  # noqa: E402
from test_gibbs_reactor import gibbs_doc  # noqa: E402
from test_kinetic_reactors import ENGINE, HDA, q, reactor_doc, solve  # noqa: E402

R, ATM, DAY = 8.314462618, 101325.0, 86400.0

# H − H(298.15 K) and enthalpy of formation at 298.15 K, kJ/mol (NIST-JANAF)
GRID = (500, 600, 700, 800, 900, 1000, 1100)
HEAT = {"co": (5.931, 8.942, 12.023, 15.177, 18.401, 21.690, 25.035), "co2": (8.305, 12.907, 17.754, 22.806, 28.030, 33.397, 38.884),
        "h2o": (6.925, 10.501, 14.192, 18.002, 21.938, 26.000, 30.191), "h2": (5.882, 8.811, 11.749, 14.702, 17.676, 20.680, 23.719)}
FORMATION = {"co": -110.527, "co2": -393.522, "h2o": -241.826, "h2": 0.0}
# log10 of the formation constant at 600 to 1000 K
LOG_KF = {"co": (14.320, 12.948, 11.916, 11.109, 10.461), "co2": (34.404, 29.505, 25.829, 22.969, 20.679), "h2o": (18.631, 15.582, 13.287, 11.496, 10.060)}


def enthalpy(name, T):
    """J/mol from the table, by cubic interpolation."""
    import numpy as np
    from scipy.interpolate import CubicSpline

    return 1e3 * (FORMATION[name] + float(CubicSpline(np.array(GRID, float), HEAT[name])(T)))


def total(flows, T):
    return sum(n * enthalpy(c, T) for c, n in flows.items())


def constant(comps, reaction, nu, T):
    return math.exp(ln_k(_Thermo(load(doc(comps, [reaction], {comps[0]["id"]: 0.5, comps[1]["id"]: 0.5}, {"temperature": q(T, "K")}))), nu, T))


# ---- conversion and energy (T734, T739)


def test_heat_of_reaction_at_temperature():
    """CO + H2O → CO2 + H2 at 1000 K, complete: the duty is the heat of reaction there."""
    reaction = {**WGS_RXN, "key": "co", "conversion": 1.0}
    res = solve(reactor_doc("conversion_reactor", {"temperature": q(1000, "K")}, [reaction], comps=WGS, z={"co": 0.5, "h2o": 0.5}, T=1000.0, P=1e5, F=2.0))
    expected = total({"co2": 1, "h2": 1}, 1000) - total({"co": 1, "h2o": 1}, 1000)
    assert expected == pytest.approx(-34782, abs=1)
    assert res["units"]["R-1"]["duty"]["value"] == pytest.approx(expected, rel=0.01)


@pytest.mark.parametrize("share", [0.3, 0.9])
def test_adiabatic_outlet_temperature(share):
    reaction = {**WGS_RXN, "key": "co", "conversion": share}
    res = solve(reactor_doc("conversion_reactor", {"duty": q(0, "W")}, [reaction], comps=WGS, z={"co": 0.4, "h2o": 0.6}, T=600.0, P=1e5, F=1.0))
    x, T = 0.4 * share, res["streams"]["S2"]["temperature"]["value"]
    before, after = total({"co": 0.4, "h2o": 0.6}, 600), total({"co": 0.4 - x, "h2o": 0.6 - x, "co2": x, "h2": x}, T)
    assert T > 700
    assert after - before == pytest.approx(0, abs=40)  # J/mol, about 1 K


# ---- stirred tank and plug flow (T736 to T739, T744)

DIMER = [{"id": "a", "name": "ethylene", "cas": "74-85-1"}, {"id": "b", "name": "1-butene", "cas": "106-98-9"}]
HOT, C0 = 500.0, 200.0  # 0.2 mol/dm³ at 500 K and 8.2 atm


def dimerization(kind, volume, k, F, reverse=None):
    """2 A → B with the constants of the examples, which are per mole of A."""
    law = {"stoichiometry": {"a": -1, "b": 0.5}, "k0": k, "orders": {"a": 2}, **({"reverse": reverse} if reverse else {})}
    res = solve(reactor_doc(kind, {"volume": q(volume, "m3"), "temperature": q(HOT, "K")}, [law], comps=DIMER, z={"a": 1.0, "b": 0.0}, T=HOT, P=C0 * R * HOT, F=F))
    return res["units"]["R-1"]["extent_1"]["value"] / F, res


@pytest.mark.parametrize("kind,volume", [("cstr", 0.6806), ("pfr", 0.0907)])
def test_second_order_reactors_of_fogler(kind, volume):
    """k = 0.5 dm³/(mol s), F_A0 = 0.5 mol/s: 680.6 dm³ stirred or 90.7 dm³ in plug flow for 90 %."""
    assert dimerization(kind, volume, 0.5e-3, 0.5)[0] == pytest.approx(0.90, abs=5e-4)


def test_reversible_plug_flow_of_fogler():
    """k = 2 dm³/(mol min), K_C = 100 dm³/mol, F_A0 = 5 mol/min: 94 dm³ (read from a plot and
    rounded up; the integral is 92.9) for 71.1 %, 80 % of the equilibrium of 0.89."""
    k, K = 2e-3 / 60, 0.1
    back = {"k0": k / K, "orders": {"b": 1}}
    assert dimerization("pfr", 0.094, k, 5 / 60, back)[0] == pytest.approx(0.711, abs=0.004)
    assert dimerization("pfr", 20.0, k, 5 / 60, back)[0] == pytest.approx(0.89, abs=0.003)


def test_profile_is_that_of_a_shorter_reactor():
    whole, res = dimerization("pfr", 0.08, 0.5e-3, 0.5)
    half, _ = dimerization("pfr", 0.04, 0.5e-3, 0.5)
    profile = res["profiles"]["R-1"]
    k = profile["axis"]["values"].index(pytest.approx(0.04))
    names = [n for n in profile["series"] if n.endswith("_a") or n.endswith(".a") or n == "a"]
    y = profile["series"][names[0]]["values"][k]
    assert y == pytest.approx((1 - half) / (1 - half / 2), rel=1e-6)
    assert whole > half


def test_ethane_cracking():
    """300 million lb/yr of ethylene: 0.425 lbmol/s of ethane, 1100 K, 6 atm, k = 0.072 1/s at 1000 K, E = 82 kcal/mol, 80 %.
    Volume from the integral of the first-order law with ε = 1."""
    comps = [{"id": n, "name": n, "cas": c} for n, c in (("ethane", "74-84-0"), ("ethylene", "74-85-1"), ("hydrogen", "1333-74-0"))]
    F, E, T, P = 0.425 * 453.59237, 82e3 * 4.184, 1100.0, 6 * ATM
    k = 0.072 * math.exp(E / R * (1 / 1000 - 1 / T))
    volume = F / (k * P / (R * T)) * (2 * math.log(5) - 0.8)
    law = {"stoichiometry": {"ethane": -1, "ethylene": 1, "hydrogen": 1}, "k0": 0.072 * math.exp(E / (R * 1000)), "Ea": E, "orders": {"ethane": 1}}
    res = solve(reactor_doc("pfr", {"volume": q(volume, "m3"), "temperature": q(T, "K")}, [law], comps=comps, z={"ethane": 1.0}, T=T, P=P, F=F))
    assert res["units"]["R-1"]["extent_1"]["value"] / F == pytest.approx(0.8, abs=1e-6)
    y = res["streams"]["S2"]["mole_fractions"]
    assert y["ethylene"] == pytest.approx(0.8 / 1.8) and y["hydrogen"] == pytest.approx(0.8 / 1.8)


def test_adiabatic_stirred_tank_with_an_equilibrium_limit():
    """The outlet satisfies the energy balance of the JANAF tables and the reversible law at its own temperature."""
    F, V, k = 1.0, 1.0, 2e-3
    law = {**WGS_RXN, "k0": k, "orders": {"co": 1, "h2o": 1}, "equilibrium": {}}
    res = solve(reactor_doc("cstr", {"volume": q(V, "m3"), "duty": q(0, "W")}, [law], comps=WGS, z={"co": 0.4, "h2o": 0.6}, T=700.0, P=1e5, F=F))
    x, T = res["units"]["R-1"]["extent_1"]["value"], res["streams"]["S2"]["temperature"]["value"]
    flows = {"co": 0.4 - x, "h2o": 0.6 - x, "co2": x, "h2": x}
    assert 0.05 < x < 0.4 and total(flows, T) - total({"co": 0.4, "h2o": 0.6}, 700) == pytest.approx(0, abs=40)
    c = 1e5 / (R * T)
    K = constant(WGS, WGS_RXN, [-1, -1, 1, 1], T)
    assert k * c**2 * (flows["co"] * flows["h2o"] - flows["co2"] * flows["h2"] / K) * V == pytest.approx(x, rel=1e-5)


BUTANE = {"stoichiometry": {"n": -1, "i": 1}, "k0": 31.1 / 3600 * math.exp(65.7e3 / (R * 360)), "Ea": 65.7e3, "orders": {"n": 1}, "heat_of_reaction": -6900}


def test_adiabatic_isomerization_of_butane():
    """Liquid, 163 kmol/h with 10 % of isopentane, 330 K, 9.3 kmol/m³ of butane, k(360 K) = 31.1 1/h, E = 65.7 kJ/mol,
    ΔH = −6900 J/mol, K_C(60 °C) = 3.03: 1.408 m³ of plug flow for 50 %, at 330 + 43.4 X kelvin."""
    # the reverse constant carries K_C(T) = 3.03 exp(−ΔH/R (1/333 − 1/T))
    reverse = {"k0": BUTANE["k0"] / (3.03 * math.exp(-6900 / (R * 333))), "Ea": 65.7e3 + 6900, "orders": {"i": 1}}
    n, F = 146.7e3 / 3600, 163e3 / 3600
    area, volume = 0.5, 1.408
    out = packed_bed({"length": volume / area, "diameter": math.sqrt(4 * area / math.pi), "particle_diameter": 0.01, "voidage": 0.5, "temperature": 330, "pressure": 1e6, "phase": "liquid",
                      "density": 1000, "mass_flow": 1000 * n / 9300, "viscosity": 1e-4, "molar_cp": 0.9 * 159, "pressure_drop": False,
                      "inlet_flows": {"n": n, "i": 0.0, "c5": F - n}, "reactions": [{**BUTANE, "reverse": reverse}]})
    assert out["ok"], out
    assert out["conversion"]["n"] == pytest.approx(0.50, abs=0.005)
    assert out["profiles"]["temperature"][-1] == pytest.approx(330 + 43.4 * out["conversion"]["n"], abs=0.05)


# ---- equilibrium (T740, T742)


@pytest.mark.parametrize("k", range(5))
def test_shift_constant_of_the_janaf_tables(k):
    table = LOG_KF["co2"][k] - LOG_KF["co"][k] - LOG_KF["h2o"][k]
    assert constant(WGS, WGS_RXN, [-1, -1, 1, 1], 600.0 + 100 * k) == pytest.approx(10**table, rel=0.01)


def test_ammonia_constant():
    """½ N2 + 3/2 H2 → NH3: measured at 30 atm by Haber and others, and the JANAF table, 5 to 7 % above these."""
    for t, measured in ((700, 6.8e-4), (801, 3.56e-4), (901, 2.13e-4), (974, 1.48e-4)):
        per_atm = math.sqrt(constant(NH3, NH3_RXN, [-1, -3, 2], t + 273.15)) * 1.01325
        assert per_atm == pytest.approx(measured, rel=0.03)
    for T, table in ((600, -1.382), (800, -2.524), (1000, -3.234)):
        assert math.sqrt(constant(NH3, NH3_RXN, [-1, -3, 2], float(T))) == pytest.approx(10**table, rel=0.075)


def ammonia(t, atm, package):
    res = solve(doc(NH3, [NH3_RXN], {"n2": 0.25, "h2": 0.75}, {"temperature": q(t + 273.15, "K")}, T=700.0, P=atm * ATM, package=package))
    return res["streams"]["S2"]["mole_fractions"]["nh3"]


@pytest.mark.parametrize("t,measured", [(450, 0.355), (475, 0.310), (500, 0.262)])
def test_ammonia_observed_at_300_atm(t, measured):
    """Fugacities are needed: the ideal gas is 13 to 15 % low, the cubic equations 3 to 7 %."""
    for package in ("SRK", "PR"):
        assert ammonia(t, 300, package) == pytest.approx(measured, rel=0.075)
    assert ammonia(t, 300, "IDEAL") < 0.88 * measured


@pytest.mark.parametrize("t,atm,table", [(500, 30, 0.0362), (500, 100, 0.104), (700, 30, 0.0066), (400, 30, 0.107)])
def test_gibbs_reactor_makes_the_ammonia_of_haber(t, atm, table):
    """Percentages calculated by Haber for an ideal gas; the largest difference is that of the constant, 6 % at 400 °C."""
    res = solve(gibbs_doc(NH3, {"n2": 0.25, "h2": 0.75}, t + 273.15, P=atm * ATM))
    assert res["streams"]["S2"]["mole_fractions"]["nh3"] == pytest.approx(table, rel=0.07)


@pytest.mark.parametrize("T,k,reforming", [(900.0, 3, 1.306), (1000.0, 4, 26.56)])
def test_gibbs_reactor_of_steam_reforming(T, k, reforming):
    """Outlet against constants of others: shift of JANAF; reforming of Wagman et al., J. Res. NBS 34 (1945) 143 (atm)."""
    comps = [*WGS, {"id": "ch4", "name": "methane", "cas": "74-82-8"}]
    y = solve(gibbs_doc(comps, {"ch4": 0.25, "h2o": 0.75}, T, P=5 * ATM))["streams"]["S2"]["mole_fractions"]
    assert y["co2"] * y["h2"] / (y["co"] * y["h2o"]) == pytest.approx(10 ** (LOG_KF["co2"][k] - LOG_KF["co"][k] - LOG_KF["h2o"][k]), rel=0.01)
    assert y["co"] * y["h2"] ** 3 * 25 / (y["ch4"] * y["h2o"]) == pytest.approx(reforming, rel=0.02)
    assert (y["co"] + y["co2"] + y["ch4"]) / (y["h2o"] + y["co"] + 2 * y["co2"]) == pytest.approx(1 / 3)


# ---- rate laws (T743, T745)


def test_activation_energy_of_benzene_diazonium_chloride():
    """k = 0.00043 to 0.00717 1/s from 313 to 333 K: E = 28.7 kcal/mol. (The source also prints
    116 kJ/mol, which does not agree with its own table: a straight line through ln k gives 121.5 kJ/mol and ln A = 38.92.)"""
    data = []
    for T, k in ((313, 0.00043), (319, 0.00103), (323, 0.00180), (328, 0.00355), (333, 0.00717)):
        data.append({"temperature": T, "initial": {"A": 1.0, "B": 0.0}, "points": [{"time": s / k, "concentrations": {"A": math.exp(-s)}} for s in (0.3, 0.7, 1.2, 2.0)]})
    fit = fit_kinetics({"reaction": {"stoichiometry": {"A": -1, "B": 1}, "k0": 1e15, "Ea": 1.1e5, "orders": {"A": 1}}, "experiments": data, "fit": ["k0", "Ea"]})
    assert fit["ok"], fit
    assert fit["parameters"]["Ea"] == pytest.approx(28.7 * 4184, rel=0.015)
    assert fit["parameters"]["Ea"] == pytest.approx(121.48e3, rel=0.002)
    assert math.log(fit["parameters"]["k0"]) == pytest.approx(38.92, abs=0.1)


TOLUENE = 50 / 60  # mol/s, with M = 1.5 of hydrogen and 25 % of inert gas, 640 °C, 40 atm
LH = {"stoichiometry": {"toluene": -1, "hydrogen": -1, "benzene": 1, "methane": 1}, "k0": 144.77e-7 / ATM**2, "basis": "partial_pressure", "per": "catalyst_mass",
      "orders": {"toluene": 1, "hydrogen": 1}, "adsorption": {"terms": [{"K0": 1.3905 / ATM, "orders": {"benzene": 1}}, {"K0": 1.0384 / ATM, "orders": {"toluene": 1}}]}}


def falling_pressure(request, alpha, W):
    """Viscosity that gives (P/P0)² = 1 − α W in a gas of constant moles."""
    G, area, eps, dp = request["mass_flow"], math.pi * request["diameter"] ** 2 / 4, request["voidage"], request["particle_diameter"]
    speed = sum(request["inlet_flows"].values()) * R * request["temperature"] / request["pressure"] / area
    gradient = alpha * W / request["length"] * request["pressure"] / (2 * speed)
    return {**request, "pressure_drop": True, "viscosity": (gradient - 1.75 * (1 - eps) / (dp * eps**3) * G / area) * dp**2 * eps**3 / (150 * (1 - eps) ** 2)}


def catalyst_bed(W, law, flows, T, P, loading=1000.0, **more):
    return {"length": 2.0, "diameter": math.sqrt(4 * W / loading / 2 / math.pi), "particle_diameter": 0.005, "voidage": 0.4, "temperature": T, "pressure": P, "mass_flow": 0.01, "viscosity": 2e-5,
            "molar_cp": 40, "isothermal": True, "pressure_drop": False, "catalyst_density": loading, "inlet_flows": flows, "reactions": [law], **more}


def converted(request, name):
    out = packed_bed(request)
    assert out["ok"], out
    return out["conversion"][name], out


def test_hydrodemethylation_of_toluene():
    """−r = k p_H p_T/(1 + K_B p_B + K_T p_T): 14 151 kg stirred and 5909.8 kg packed for 65 % (the notes integrate
    coarsely: the integral is 5854 kg, and a separate integration gives 68.2 % with pressure drop); 10 000 kg give 78.17 % without
    pressure drop and 69 % with (P/P0)² = 1 − 9.8e-5 W."""
    comps = [*HDA, {"id": "n2", "name": "nitrogen", "cas": "7727-37-9"}]
    z = {"toluene": 0.30, "hydrogen": 0.45, "benzene": 0.0, "methane": 0.0, "n2": 0.25}
    res = solve(reactor_doc("cstr", {"catalyst_mass": q(14151, "kg"), "temperature": q(913.15, "K")}, [LH], comps=comps, z=z, T=913.15, P=40 * ATM, F=TOLUENE / 0.3))
    assert res["units"]["R-1"]["extent_1"]["value"] / TOLUENE == pytest.approx(0.65, abs=5e-4)
    flows = {c: TOLUENE / 0.3 * y for c, y in z.items()}
    assert converted(catalyst_bed(5909.8, LH, flows, 913.15, 40 * ATM), "toluene")[0] == pytest.approx(0.65, abs=3e-3)
    assert converted(catalyst_bed(5853.7, LH, flows, 913.15, 40 * ATM), "toluene")[0] == pytest.approx(0.65, abs=1e-5)
    bed = catalyst_bed(1e4, LH, flows, 913.15, 40 * ATM)
    assert converted(bed, "toluene")[0] == pytest.approx(0.7817, abs=4e-3)
    x, out = converted(falling_pressure(bed, 9.8e-5, 1e4), "toluene")
    assert x == pytest.approx(0.682, abs=1e-3) and x == pytest.approx(0.69, abs=0.01)
    assert out["outlet_pressure"] / (40 * ATM) == pytest.approx(math.sqrt(1 - 0.98), rel=1e-3)


# ---- packed bed (T751)


def test_packed_bed_with_pressure_drop_of_fogler():
    """2 A → B, W = 100 kg, F_A0 = 2.5 mol/s, C_A0 = 0.2 mol/dm³, k = 5 dm⁶/(mol kg s), α = 0.0162 1/kg: X = 0.9046661, P/P0 = 0.1117136."""
    law = {"stoichiometry": {"A": -1, "B": 0.5}, "k0": 5e-6, "orders": {"A": 2}, "per": "catalyst_mass"}
    bed = falling_pressure(catalyst_bed(100, law, {"A": 2.5, "B": 0.0}, HOT, C0 * R * HOT), 0.0162, 100)
    x, out = converted(bed, "A")
    assert x == pytest.approx(0.9046661, abs=2e-5)
    assert out["outlet_pressure"] / (C0 * R * HOT) == pytest.approx(0.1117136, abs=2e-5)


def test_two_beds_in_series_are_one():
    law = {"stoichiometry": {"A": -1, "B": 0.5}, "k0": 5e-6, "orders": {"A": 2}, "per": "catalyst_mass"}
    bed = falling_pressure(catalyst_bed(100, law, {"A": 2.5, "B": 0.0}, HOT, C0 * R * HOT), 0.0162, 100)
    whole = packed_bed(bed)
    first = packed_bed({**bed, "length": 0.7})
    second = packed_bed({**bed, "length": 1.3, "pressure": first["outlet_pressure"], "inlet_flows": {c: f[-1] for c, f in first["profiles"]["flows"].items()}})
    assert second["profiles"]["flows"]["A"][-1] == pytest.approx(whole["profiles"]["flows"]["A"][-1], rel=1e-6)
    assert second["outlet_pressure"] == pytest.approx(whole["outlet_pressure"], rel=1e-6)


# ---- catalyst decay (T750, T754, T768)

DECAY = [(0, 8.3125e-3, 0.9498, 0.2007), (1, 0.05, 0.7327, 0.1993), (2, 3.325, 0.4022, 0.2007)]


@pytest.mark.parametrize("order,per_day,mean,last", DECAY)
def test_run_of_120_days_of_levenspiel(order, per_day, mean, last):
    """A → R of second order, 1 t, 5 kmol/h, 3 atm, 730 K: 0.990 at the start, about 0.20 after 120 days, and the means of three decays."""
    law = {"stoichiometry": {"A": -1, "R": 1}, "k0": 0.2 / 3600, "orders": {"A": 2}, "per": "catalyst_mass"}

    def x(day):
        share = catalyst.activity(day * DAY, per_day / DAY, order)
        return converted(catalyst_bed(1000, law, {"A": 5000 / 3600, "R": 0.0}, 730.0, 3 * ATM, effectiveness=share), "A")[0]

    assert x(0) == pytest.approx(0.990, abs=5e-4) and x(120) == pytest.approx(last, abs=5e-4)
    days = [120 * (k / 60) ** 2 for k in range(61)]  # finer at the start, where the second-order decay is fast
    values = [x(d) for d in days]
    average = sum((b - a) * (p + r) / 2 for a, b, p, r in zip(days, days[1:], values, values[1:])) / 120
    assert average == pytest.approx(mean, abs=0.003)


def test_best_cycle_earns_its_average_at_the_end():
    """The derivative of the gain per time is zero where the last hour earns the average of the cycle; the default horizon is three years."""
    r = catalyst_life({"decay": {"order": 1, "rate": 2e-8}, "damkohler": 3.0, "economics": {"feed_rate": 10.0, "value": 0.05, "catalyst_cost": 2e5, "shutdown_cost": 5e4, "shutdown_time": 5 * DAY}})
    best = r["values"]["economic_cycle"]["value"]
    last = 0.05 * 10 * (1 - math.exp(-3 * math.exp(-2e-8 * best)))
    assert last == pytest.approx(r["values"]["gain_rate"]["value"], rel=1e-4)
    plain = catalyst_life({"decay": {"order": 1, "rate": 2e-8}, "damkohler": 3.0})
    assert plain["catalyst"]["time"][-1] == pytest.approx(3 * 365.25 * DAY)


def test_decay_rate_of_a_warmer_bed():
    """Fogler, self test of chapter 10: k_d = 0.1 1/min at 300 K, E_d/R = 2000 K, so an activity of 0.368 after 10 min at 300 K."""
    for T, factor in ((300.0, 1.0), (350.0, math.exp(2000 * (1 / 300 - 1 / 350)))):
        r = catalyst_life({"decay": {"order": 1, "pre_exponential": 0.1 / 60 * math.exp(2000 / 300), "activation_energy": 2000 * R, "temperature": T}, "damkohler": 2.0, "horizon": 600.0})
        assert r["catalyst"]["activity"][-1] == pytest.approx(math.exp(-factor), rel=1e-6)
    assert math.exp(-1) == pytest.approx(0.368, abs=5e-4)


# ---- fluidised bed (T752, T759)

AMMONIA_BED = {"superficial_velocity": 818e-6 / (math.pi * 0.114**2 / 4), "bed_height": 0.632, "bed_area": math.pi * 0.114**2 / 4, "particle_diameter": 0.6 * 1.05e-4, "bubble_diameter": 0.0487,
               "particle_density": 2060, "gas_density": 0.785, "gas_viscosity": 2.98e-5, "minimum_voidage": 0.657, "rate_constant": 0.0858 / 2060, "gas_diffusivity": 0.61e-4}


def test_fluidised_oxidation_of_ammonia():
    """4 kg of glass spheres (sphericity 0.6 in the diameter), 818 cm³/s: u_mf = 1.48 cm/s, u_b = 55.6 cm/s, K_bc = 4.92 and
    K_ce = 3.00 1/s, conversion 20 % calculated and 22 % measured. Ours is 17 %: no catalyst in bubbles and clouds here."""
    r = fluidised_bed(AMMONIA_BED)
    assert r["ok"], r
    assert r["minimum_fluidisation_velocity"] == pytest.approx(0.0148, rel=0.01)
    assert r["bubble_velocity"] == pytest.approx(0.556, rel=0.005)
    assert r["exchange_coefficient"] == pytest.approx(1 / (1 / 4.92 + 1 / 3.00), rel=0.01)
    assert r["catalyst_mass"] == pytest.approx(4.0, rel=0.01)
    assert r["conversion"] == pytest.approx(0.20, abs=0.03) and r["conversion"] < 0.20


def test_exchange_steps_by_hand():
    """The two steps apart: small diffusivity leaves 4.5 u_mf/d_b in series with a slow second step."""
    for D in (1e-9, 1e-5, 1e-3):
        r = fluidised_bed({**AMMONIA_BED, "gas_diffusivity": D})
        umf, ub, db = r["minimum_fluidisation_velocity"], r["bubble_velocity"], 0.0487
        first = 4.5 * umf / db + 5.85 * math.sqrt(D) * 9.80665**0.25 / db**1.25
        second = 6.77 * math.sqrt(0.657 * D * ub / db**3)
        assert r["exchange_coefficient"] == pytest.approx(first * second / (first + second), rel=1e-9)


# ---- batch (T747, T748)


def test_batch_time_of_fogler():
    """2 A → B at constant volume, k = 0.5 dm³/(mol s), 0.2 mol/dm³: 90 s for 90 %."""
    d = {"components": DIMER, "thermo": {"package": "IDEAL"}}
    r = batch(d, {"type": "reactor", "charge": {"a": 20.0}, "temperature": HOT, "pressure": C0 * R * HOT, "time": 90.0, "constant": "volume",
                  "reactions": [{"stoichiometry": {"a": -1, "b": 0.5}, "k0": 0.5e-3, "orders": {"a": 2}}]})
    assert r["ok"], r["issues"]
    assert r["values"]["conversion_a"]["value"] == pytest.approx(0.90, abs=1e-5)
    assert r["columns"]["pressure"]["values"][-1] == pytest.approx(C0 * R * HOT * (1 - 0.45), rel=1e-5)


def test_adiabatic_batch_at_constant_pressure():
    """Water–gas shift to the end from 600 K: the enthalpy of the JANAF tables stays."""
    law = {**WGS_RXN, "k0": 5e-3, "orders": {"co": 1, "h2o": 1}}
    d = {"components": WGS, "thermo": {"package": "IDEAL"}}
    request = {"type": "reactor", "charge": {"co": 4.0, "h2o": 6.0}, "temperature": 600.0, "pressure": 1e5, "constant": "pressure", "energy": "duty", "duty": 0.0, "reactions": [law]}
    r = batch(d, {**request, "time": 1000.0})
    assert r["ok"], r["issues"]
    T, x = r["columns"]["temperature"]["values"], r["values"]["conversion_co"]["value"]
    after = {"co": 4 * (1 - x), "h2o": 6 - 4 * x, "co2": 4 * x, "h2": 4 * x}
    assert x > 0.99 and (total(after, T[-1]) - total({"co": 4, "h2o": 6}, 600)) / 10 == pytest.approx(0, abs=40)
    # the state does not depend on how the time is cut
    half = batch(d, {**request, "time": 500.0})
    clock = r["columns"]["time"]["values"]
    assert half["columns"]["temperature"]["values"][-1] == pytest.approx(T[clock.index(pytest.approx(500.0))], abs=1e-3)


# ---- polymerization (T763)

# lg A (dm³/(mol s)), E (kJ/mol), range (°C) of table 1 of Mavroudakis et al., Polymers 7 (2015) 1789, and atoms C, H, O, N
PROPAGATION = {"styrene": (7.63, 32.5, -12, 93, (8, 8, 0, 0)), "methyl_methacrylate": (6.43, 22.4, -1, 90, (5, 8, 2, 0)), "vinyl_acetate": (7.17, 20.7, 10, 60, (4, 6, 2, 0)),
               "methyl_acrylate": (7.15, 17.3, -28, 60, (4, 6, 2, 0)), "butyl_acrylate": (7.36, 18.1, 10, 70, (7, 12, 2, 0)), "acrylonitrile": (6.25, 15.4, 2, 76, (3, 3, 0, 1))}


@pytest.mark.parametrize("monomer", PROPAGATION)
def test_monomers_of_the_published_table(monomer):
    lg, energy, low, high, atoms = PROPAGATION[monomer]
    base = {"service": "radical", "monomer": monomer, "time": 600.0, "monomer_concentration": 8000.0, "initiator_concentration": 10.0, "decomposition_rate": 1e-5, "termination_rate": 3e4}
    T = low + 273.15 + 0.2
    out = run("polymerization", None, {**base, "temperature": T})
    v = {k: x["value"] for k, x in out["values"].items()}
    assert v["propagation_rate"] * 1000 == pytest.approx(10**lg * math.exp(-energy * 1e3 / (R * T)), rel=1e-6)
    mass = sum(n * m for n, m in zip(atoms, (12.011, 1.008, 15.999, 14.007))) / 1000
    assert v["polymer_mass"] / (8000 * v["conversion"]) == pytest.approx(mass, rel=2e-4)
    for t, warned in ((low - 0.2, True), (low + 0.2, False), (high - 0.2, False), (high + 0.2, True)):
        found = {i.code for i in run("polymerization", None, {**base, "temperature": t + 273.15})["issues"]}
        assert ("polymer_temperature_range" in found) is warned


def test_bad_kinetics_are_refused():
    for change in ({"orders": {"xenon": 1}}, {"k0": -1.0}):
        law = {"stoichiometry": {"a": -1, "b": 0.5}, "k0": 1e-3, "orders": {"a": 2}, **change}
        d = reactor_doc("pfr", {"volume": q(0.1, "m3"), "temperature": q(HOT, "K")}, [law], comps=DIMER, z={"a": 1.0}, T=HOT)
        assert {i.code for i in ENGINE.validate(d)} & {"invalid_option", "out_of_range", "unknown_component"}
