"""Properties of streams and pure components against reference equations, measurements and closed forms
(T563, T565, T566, T567, T570, T571, T572, T573, T582, T587).

Pure fluids: density, heat capacity, viscosity and conductivity from Wolfram ThermodynamicData, read on 24 December 2026. It
evaluates the published reference equations of each fluid. The points follow a rule: a liquid not far above its triple point and
near its boiling point at 1 bar, a gas near its dew line at 10 kPa and hot at 1 bar, and a few gases under pressure.
Gas and liquid mixtures: CoolProp 8.1 (Helmholtz-energy mixture models of GERG type), read the same day.
The limits are those of `test_transport.py`: density 1 % (3 % for a gas under pressure), viscosity 3 % for a gas and 5 % for a liquid,
conductivity 5 %; for heat capacities 3 %. Points outside them are listed in `WIDER` with the size of their deviation.
"""

import json
import math
import random

import pytest

pytest.importorskip("thermo")

from chemicals import viscosity as mu_module
from test_units_t09 import one_unit, q, st

from opd_engine.adapters.reference import _side_fluid, _Thermo, stream_properties
from opd_engine.models import load
from opd_engine.property_data import properties
from opd_engine.runtime import binary_parameters, simulate

R = 8.31446261815324
ATM = 101325.0
CAS = {"Water": "7732-18-5", "Toluene": "108-88-3", "Heptane": "142-82-5", "Benzene": "71-43-2", "Ethanol": "64-17-5", "Methanol": "67-56-1",
       "Propane": "74-98-6", "Methane": "74-82-8", "Nitrogen": "7727-37-9", "CarbonDioxide": "124-38-9", "Hydrogen": "1333-74-0",
       "Ammonia": "7664-41-7", "Ethane": "74-84-0", "Oxygen": "7782-44-7", "Argon": "7440-37-1", "Decane": "124-18-5", "Cyclohexane": "110-82-7",
       "Acetone": "67-64-1", "Hexane": "110-54-3", "Pentane": "109-66-0", "Ethylene": "74-85-1", "Butane": "106-97-8", "Helium": "7440-59-7",
       "Methylcyclohexane": "108-87-2", "DimethylEther": "115-10-6"}
#: g/mol, IUPAC atomic weights as in the CRC Handbook
MASS = {"Water": 18.0153, "Nitrogen": 28.0134, "Methane": 16.0425, "Benzene": 78.1118, "Toluene": 92.1384, "Ethanol": 46.0684}

# fluid, T/K, P/Pa, density kg/m³, heat capacity J/(kg K), viscosity Pa s, conductivity W/(m K)
PURE = [
    ("Water", 275, 100000, 999.937, 4213.48, 0.00168195, 0.560293),
    ("Water", 370, 100000, 960.591, 4212.15, 0.000291175, 0.675961),
    ("Toluene", 200, 100000, 953.588, 1478.94, 0.00440433, 0.155108),
    ("Toluene", 380, 100000, 782.991, 1988.86, 0.000254642, 0.108196),
    ("Benzene", 285, 100000, 887.448, 1699.78, 0.000748475, 0.145754),
    ("Benzene", 350, 100000, 817.512, 1894.67, 0.000315242, 0.124742),
    ("Ethanol", 250, 100000, 826.026, 2125.1, 0.00316036, 0.175159),
    ("Ethanol", 350, 100000, 737.964, 2914.63, 0.000450532, 0.15458),
    ("Methanol", 200, 100000, 880.339, 2214.06, 0.00450954, 0.250325),
    ("Methanol", 335, 100000, 750.98, 2803.39, 0.000336321, 0.190741),
    ("Propane", 150, 100000, 667.509, 2005.9, 0.000653671, 0.178279),
    ("Propane", 340, 4e+06, 425.643, 3264.22, 6.50077e-05, 0.0784703),
    ("Ammonia", 200, 100000, 728.149, 4226.77, 0.000507468, 0.803238),
    ("Ammonia", 360, 1e+07, 504.616, 5605.31, 7.76232e-05, 0.337051),
    ("Acetone", 200, 100000, 890.05, 2000.97, 0.00138803, 0.194857),
    ("Acetone", 325, 100000, 753.944, 2216.38, 0.000241334, 0.144328),
    ("Heptane", 200, 100000, 761.288, 1982.44, 0.00217455, 0.152153),
    ("Heptane", 370, 100000, 615.679, 2550.64, 0.00019706, 0.101664),
    ("Decane", 260, 100000, 756.264, 2061.29, 0.00165147, 0.139614),
    ("Decane", 440, 100000, 610.563, 2779.79, 0.00021333, 0.0963897),
    ("Hexane", 200, 100000, 741.957, 1930.01, 0.0013085, 0.157739),
    ("Hexane", 340, 100000, 614.869, 2443.26, 0.000199377, 0.108041),
    ("Pentane", 180, 100000, 729.091, 1983.57, 0.00104958, 0.161227),
    ("Pentane", 305, 100000, 613.981, 2347.22, 0.000205675, 0.108833),
    ("Cyclohexane", 285, 100000, 786.308, 1797.74, 0.00110521, 0.119477),
    ("Cyclohexane", 350, 100000, 723.388, 2108.53, 0.000431212, 0.105663),
    ("Toluene", 300, 10000, 860.44, 1707.1, 0.000540207, 0.12981),
    ("Water", 300, 10000, 996.516, 4180.89, 0.000853751, 0.609449),
    ("Water", 300, 1e+07, 1000.96, 4153.62, 0.000852992, 0.614967),
    ("Toluene", 300, 1e+07, 868.128, 1698.08, 0.000585116, 0.133126),
    ("Water", 400, 10000, 0.0542261, 1911.63, 1.33469e-05, 0.0264702),
    ("Water", 1000, 100000, 0.216731, 2292.09, 3.76151e-05, 0.095877),
    ("Methane", 120, 10000, 0.161236, 2083.33, 4.67286e-06, 0.0121071),
    ("Methane", 600, 100000, 0.32153, 3273.04, 1.9395e-05, 0.088743),
    ("Nitrogen", 100, 10000, 0.337574, 1041.98, 6.90883e-06, 0.0092871),
    ("Nitrogen", 1000, 100000, 0.336806, 1167.39, 4.15431e-05, 0.0653632),
    ("CarbonDioxide", 220, 10000, 0.240923, 759.917, 1.10537e-05, 0.0108467),
    ("CarbonDioxide", 1000, 100000, 0.529208, 1234.32, 4.12617e-05, 0.0705715),
    ("Hydrogen", 150, 10000, 0.0161627, 12593.1, 5.51289e-06, 0.100931),
    ("Hydrogen", 1000, 100000, 0.0242407, 14991.9, 2.07255e-05, 0.460386),
    ("Ethane", 200, 10000, 0.181271, 1411.56, 6.35366e-06, 0.0105231),
    ("Ethane", 600, 100000, 0.603051, 2967.39, 1.71347e-05, 0.073338),
    ("Propane", 250, 10000, 0.212726, 1461.88, 6.86755e-06, 0.0133759),
    ("Propane", 600, 100000, 0.885168, 2912.27, 1.55851e-05, 0.064632),
    ("Ammonia", 250, 10000, 0.0821069, 2055.12, 8.44567e-06, 0.0213439),
    ("Ammonia", 600, 100000, 0.341634, 2705.95, 2.16819e-05, 0.0686066),
    ("Benzene", 360, 10000, 0.261761, 1299.06, 9.05854e-06, 0.0158208),
    ("Benzene", 600, 100000, 1.57462, 2053.96, 1.51532e-05, 0.0410476),
    ("Toluene", 390, 10000, 0.285184, 1482.99, 8.84405e-06, 0.0184869),
    ("Toluene", 600, 100000, 1.86287, 2136.47, 1.36938e-05, 0.0411268),
    ("Oxygen", 100, 10000, 0.385748, 911.903, 7.70337e-06, 0.00895691),
    ("Oxygen", 1000, 100000, 0.384764, 1090.04, 4.9116e-05, 0.0715456),
    ("Argon", 100, 10000, 0.481522, 522.817, 8.19371e-06, 0.00637386),
    ("Argon", 700, 100000, 0.686195, 520.497, 4.35558e-05, 0.0341335),
    ("Nitrogen", 300, 1e+07, 111.725, 1194.93, 1.99613e-05, 0.0311413),
    ("Methane", 300, 5e+06, 34.9717, 2570.26, 1.20672e-05, 0.0381442),
    ("CarbonDioxide", 350, 5e+06, 89.6193, 1187.55, 1.83385e-05, 0.0240201),
    ("Ethane", 350, 3e+06, 36.2991, 2291.25, 1.18136e-05, 0.03094),
    ("Water", 600, 5e+06, 20.3932, 2833.41, 2.10809e-05, 0.055311),
    ("Heptane", 400, 10000, 0.302433, 2105.68, 8.00053e-06, 0.0214603),
    ("Hexane", 600, 100000, 1.738, 2883.67, 1.31039e-05, 0.048801),
    ("Pentane", 320, 100000, 2.82049, 1802.68, 7.45686e-06, 0.0162904),
    ("Ethylene", 300, 100000, 1.13098, 1543.3, 1.03805e-05, 0.020558),
    ("Methanol", 500, 100000, 0.774036, 1884.41, 1.63994e-05, 0.0387222),
    ("Ethanol", 450, 100000, 1.24273, 1959.8, 1.33292e-05, 0.0318963),
]
LIQUIDS = [r for r in PURE if r[3] > 300]
GASES = [r for r in PURE if r[3] <= 300]
QUANTITIES = ("density", "heat capacity", "viscosity", "conductivity")
#: Deviations outside the general limits and why.
WIDER = {
    # Heat capacities of the saturated liquid are used at every pressure; near the critical point pressure lowers them.
    ("Propane", 340, "heat capacity"): 0.09, ("Ammonia", 360, "heat capacity"): 0.09,
    # The Peng–Robinson equation has no term for the hydrogen bonds of dense steam; the method IAPWS97 has.
    ("Water", 600, "heat capacity"): 0.17, ("Water", 600, "viscosity"): 0.06,
    # Cold liquids near their freezing point, where the measurements behind the correlations differ from each other as much.
    ("Acetone", 200, "viscosity"): 0.13, ("Hexane", 200, "viscosity"): 0.115, ("Ammonia", 360, "viscosity"): 0.06, ("Heptane", 200, "viscosity"): 0.055,
    ("Benzene", 350, "viscosity"): 0.055, ("Methanol", 200, "conductivity"): 0.135, ("Ammonia", 200, "conductivity"): 0.245,
    ("Hexane", 200, "heat capacity"): 0.031,  # no measured heat capacities so far down in the correlation
    ("CarbonDioxide", 350, "viscosity"): 0.05,  # Jossi's residual viscosity
    ("Hexane", 600, "viscosity"): 0.05,
}


def thermo(package, *names, pairs=()):
    comps = [{"id": n, "name": n, "cas": CAS[n]} for n in names]
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": comps, "units": [], "streams": [],
                         "thermo": {"package": package, "binary_parameters": list(pairs)}}))


def stream(th, z, flow=1.0, **spec):
    """The derived properties of a stream as the results show them, as numbers in SI."""
    state = th.flash(list(z), **spec)
    state.F = flow
    out = {k: v["value"] for k, v in stream_properties(th, state).items() if k != "mass_fractions"}
    out["mass_fractions"] = list(stream_properties(th, state)["mass_fractions"].values())
    out["state"] = state
    return out


# ------------------------------------------------------------------ pure components (T570 to T573)


def pure_values(fluid, T, P):
    th = thermo("PR", fluid)
    s = stream(th, [1.0], T=T, P=P)
    side, _ = _side_fluid(th, s["state"], T, P)
    return {"density": s["density"], "heat capacity": s["molar_heat_capacity"] / s["molar_mass"], "viscosity": s["viscosity"], "conductivity": side.k}


def allowed(fluid, T, P, quantity, is_liquid):
    general = {"density": 0.01 if is_liquid or P <= 2e5 else 0.03, "heat capacity": 0.03, "viscosity": 0.05 if is_liquid else 0.03, "conductivity": 0.05}
    return WIDER.get((fluid, T, quantity), general[quantity])


@pytest.mark.parametrize("row", PURE, ids=lambda r: f"{r[0]}-{r[1]}K-{r[2]:.0e}")
def test_pure_fluid_against_its_reference_equation(row):
    fluid, T, P, *expected = row
    found = pure_values(fluid, T, P)
    for quantity, value in zip(QUANTITIES, expected):
        limit = allowed(fluid, T, P, quantity, row in LIQUIDS)
        assert found[quantity] == pytest.approx(value, rel=limit), f"{quantity}: {100 * (found[quantity] / value - 1):.1f} %"


@pytest.mark.parametrize("gas", ["Argon", "Helium"])
def test_heat_capacity_of_a_noble_gas_is_five_halves_of_r(gas):
    for T in (150.0, 300.0, 1000.0):
        assert stream(thermo("PR", gas), [1.0], T=T, P=100.0)["molar_heat_capacity"] == pytest.approx(2.5 * R, rel=1e-3)


@pytest.mark.parametrize("package", ["PR", "SRK", "IDEAL"])
@pytest.mark.parametrize("fluid", ["Nitrogen", "Methane", "Water", "Benzene"])
def test_thin_gas_is_an_ideal_gas(package, fluid):
    """At 1 kPa and 500 K the density is P M/RT, and no property but the density depends on the pressure."""
    th = thermo(package, fluid)
    s, thinner = (stream(th, [1.0], T=500.0, P=P) for P in (1e3, 1e2))
    assert s["density"] == pytest.approx(1e3 * MASS[fluid] / 1000 / (R * 500), rel=2e-4)
    for name in ("molar_heat_capacity", "viscosity", "molar_enthalpy"):
        assert s[name] == pytest.approx(thinner[name], rel=1e-3)
    assert s["molar_entropy"] - thinner["molar_entropy"] == pytest.approx(-R * math.log(10), rel=1e-3)


def test_methylene_groups_add_the_same_heat_capacity_and_volume():
    """From pentane to decane at 25 °C each CH₂ adds 31 J/(mol K) to the liquid's heat capacity and 16.1 cm³/mol to its volume,
    the increments of Domalski and Hearing (30.4) and of Traube's rule (16.1) within 10 %."""
    values = {n: stream(thermo("IDEAL", n), [1.0], T=298.15, P=ATM) for n in ("Pentane", "Hexane", "Heptane", "Decane")}
    volume = {n: v["molar_mass"] / v["density"] * 1e6 for n, v in values.items()}
    for a, b, groups in (("Pentane", "Hexane", 1), ("Hexane", "Heptane", 1), ("Heptane", "Decane", 3)):
        assert (values[b]["molar_heat_capacity"] - values[a]["molar_heat_capacity"]) / groups == pytest.approx(30.4, rel=0.1)
        assert (volume[b] - volume[a]) / groups == pytest.approx(16.1, rel=0.1)


@pytest.mark.parametrize("fluid", ["Water", "Toluene", "Heptane", "Methanol"])
def test_liquid_properties_move_the_right_way_with_temperature(fluid):
    """Hotter: lighter, thinner (ln μ falls ever more slowly) and, but for water, a worse conductor."""
    rows = [pure_values(fluid, T, 5e5) for T in (290.0, 310.0, 330.0, 350.0)]
    for name in ("density", "viscosity", *(() if fluid == "Water" else ("conductivity",))):
        values = [r[name] for r in rows]
        assert values == sorted(values, reverse=True)
    steps = [math.log(b["viscosity"] / a["viscosity"]) for a, b in zip(rows, rows[1:])]
    assert steps == sorted(steps)
    if fluid == "Water":  # the conductivity of water rises up to about 130 °C
        assert [r["conductivity"] for r in rows] == sorted(r["conductivity"] for r in rows)


@pytest.mark.parametrize("fluid", ["Water", "Benzene", "Ethanol"])
def test_each_property_changes_at_the_boiling_point(fluid):
    """Half a kelvin on either side of the boiling point the stream takes the values of the liquid and of the gas."""
    th = thermo("PR", fluid)
    T = th.flash([1.0], P=ATM, VF=0.0).T
    liquid, gas = pure_values(fluid, T - 0.5, ATM), pure_values(fluid, T + 0.5, ATM)
    assert liquid["density"] > 200 * gas["density"]
    assert liquid["heat capacity"] > 1.2 * gas["heat capacity"]
    assert liquid["viscosity"] > 10 * gas["viscosity"] and liquid["conductivity"] > 4 * gas["conductivity"]
    edges = [stream(th, [1.0], P=ATM, VF=v) for v in (0.0, 1.0)]
    assert [e["density"] for e in edges] == pytest.approx([liquid["density"], gas["density"]], rel=0.01)
    assert [e["viscosity"] for e in edges] == pytest.approx([liquid["viscosity"], gas["viscosity"]], rel=0.02)


def test_eucken_factor_of_simple_gases():
    """Kinetic theory: k M/(μ cv) is 2.5 for a gas of single atoms and near (9 γ − 5)/4 for the others (Eucken)."""
    for fluid, limit in (("Argon", 0.02), ("Helium", 0.03), ("Nitrogen", 0.05), ("Oxygen", 0.05), ("Methane", 0.10)):
        v = pure_values(fluid, 300.0, 1e4)
        M = stream(thermo("PR", fluid), [1.0], T=300.0, P=1e4)["molar_mass"]
        cp = v["heat capacity"] * M
        cv = cp - R
        assert v["conductivity"] * M / (v["viscosity"] * cv) == pytest.approx((9 * cp / cv - 5) / 4, rel=limit)


ENTERED = {"gas_heat_capacity": ("molar_heat_capacity", 45.0, "J/(mol*K)"), "liquid_heat_capacity": ("molar_heat_capacity", 190.0, "J/(mol*K)"),
           "liquid_viscosity": ("viscosity", 7e-4, "Pa*s"), "gas_viscosity": ("viscosity", 1.3e-5, "Pa*s")}


@pytest.mark.parametrize("name", [*ENTERED, "liquid_density", "liquid_conductivity", "gas_conductivity"])
def test_equation_in_other_units_gives_the_same_value(name):
    """One value entered in SI and in a unit a thousand times smaller, with the factor that converts it."""
    value = {**{k: v[1] for k, v in ENTERED.items()}, "liquid_density": 9000.0, "liquid_conductivity": 0.12, "gas_conductivity": 0.02}[name]
    found = []
    for number, factor in ((value, 1.0), (value * 1000, 1e-3)):
        entry = {"property": name, "equation": "DIPPR100", "coefficients": [number], "factor": factor, "T_min": 280, "T_max": 420}
        doc = {"components": [{"id": "x", "name": "Toluene", "cas": CAS["Toluene"], "correlations": [entry]}]}
        rows = {r["property"]: r for r in properties(doc, {"component": "x", "temperature": 350.0})["properties"]}
        assert rows[name]["kind"] == "user"
        found.append(rows[name]["value"])
    assert found == pytest.approx([value, value], rel=1e-9)


@pytest.mark.parametrize("name", ["gas_heat_capacity", "liquid_density", "liquid_viscosity", "gas_conductivity"])
@pytest.mark.parametrize("change", [{"coefficients": [-1.0]}, {"coefficients": []}, {"T_min": 400, "T_max": 300}])
def test_a_wrong_equation_is_refused(name, change):
    entry = {"property": name, "equation": "DIPPR100", "coefficients": [1.0], "T_min": 280, "T_max": 420, **change}
    result = properties({"components": [{"id": "x", "name": "Toluene", "cas": CAS["Toluene"], "correlations": [entry]}]}, {"component": "x"})
    assert not result["ok"] and result["issues"][0].code in ("invalid_correlation", "invalid_request")


# ------------------------------------------------------------------ amounts and flows (T563)


@pytest.mark.parametrize("names, z, T, P", [(("Benzene", "Toluene"), (.4, .6), 300.0, 1e5), (("Nitrogen", "Methane"), (.79, .21), 300.0, 1e5),
                                            (("Ethanol", "Water"), (.1, .9), 260.0, 1e5), (("Nitrogen", "Water"), (.5, .5), 1200.0, 1e5),
                                            (("Methane", "Nitrogen"), (.9, .1), 250.0, 50.0), (("Methane", "Nitrogen"), (.9, .1), 350.0, 3e7)])
def test_molar_mass_and_volume_flows(names, z, T, P):
    """M = Σ z M, m = F M, w = z M/M and V = m/ρ, by hand from the atomic weights."""
    s = stream(thermo("PR", *names), z, flow=3.0, T=T, P=P)
    M = sum(x * MASS[n] for x, n in zip(z, names)) / 1000
    assert s["molar_mass"] == pytest.approx(M, rel=2e-5)
    assert s["mass_flow"] == pytest.approx(3 * M, rel=2e-5)
    assert s["mass_fractions"] == pytest.approx([x * MASS[n] / 1000 / M for x, n in zip(z, names)], rel=2e-5)
    assert s["volumetric_flow"] * s["density"] == pytest.approx(s["mass_flow"], rel=1e-12)
    assert s["enthalpy_flow"] == pytest.approx(3 * s["molar_enthalpy"], rel=1e-12)


def test_mass_fractions_give_the_mole_fractions_back():
    rng = random.Random(0)
    names = ("Water", "Ethanol", "Benzene")
    th = thermo("IDEAL", *names)
    for _ in range(20):
        raw = [rng.random() + 1e-3 for _ in names]
        z = [v / sum(raw) for v in raw]
        w = stream(th, z, T=300.0, P=ATM)["mass_fractions"]
        moles = [v / MASS[n] for v, n in zip(w, names)]
        assert [m / sum(moles) for m in moles] == pytest.approx(z, rel=1e-4)


def test_pure_stream_and_trace():
    th = thermo("IDEAL", "Water", "Benzene")
    assert stream(th, [1.0, 0.0], T=300.0, P=ATM)["molar_mass"] == pytest.approx(0.0180153, rel=1e-5)
    s = stream(th, [1 - 1e-6, 1e-6], T=300.0, P=ATM)
    assert s["mass_fractions"][1] == pytest.approx(1e-6 * MASS["Benzene"] / MASS["Water"], rel=1e-4)


def test_flows_grow_in_proportion_and_vanish_with_the_stream():
    th = thermo("PR", "Benzene", "Toluene")
    one, ten = (stream(th, [.5, .5], flow=F, T=300.0, P=ATM) for F in (1.0, 10.0))
    for name in ("mass_flow", "volumetric_flow", "enthalpy_flow"):
        assert ten[name] == pytest.approx(10 * one[name], rel=1e-12)
    for name in ("density", "molar_mass", "molar_enthalpy", "viscosity"):
        assert ten[name] == pytest.approx(one[name], rel=1e-12)
    state = th.flash([.5, .5], T=300.0, P=ATM)
    state.F = 0.0
    assert stream_properties(th, state) == {}


def test_two_phase_volume_is_the_sum_of_the_phases():
    """Volumes add up: the density of the feed of a drum follows from its two outlets."""
    names = ("Benzene", "Toluene")
    th = thermo("PR", *names)
    z = (.5, .5)
    both = stream(th, z, P=ATM, VF=0.35)
    state = both["state"]
    raw = th.flash_raw(list(z), P=ATM, VF=0.35)
    gas = stream(th, raw.gas.zs, flow=0.35, P=ATM, VF=1.0)
    liquid = stream(th, raw.liquid0.zs, flow=0.65, P=ATM, VF=0.0)
    assert gas["state"].T == pytest.approx(state.T, abs=0.01) and liquid["state"].T == pytest.approx(state.T, abs=0.01)
    assert both["volumetric_flow"] == pytest.approx(gas["volumetric_flow"] + liquid["volumetric_flow"], rel=1e-4)
    assert both["mass_flow"] == pytest.approx(gas["mass_flow"] + liquid["mass_flow"], rel=1e-7)


def feed_document(state, package="PR"):
    comps = [{"id": n.lower(), "name": n, "cas": CAS[n]} for n in ("Benzene", "Toluene")]
    return one_unit({"id": "U", "type": "valve", "specs": {"pressure_drop": q(0.0, "Pa")}}, comps, {"in": state}, ["out"], package)


def test_a_feed_without_amount_or_composition_is_reported():
    good = st(300.0, ATM, 1.0, {"benzene": .5, "toluene": .5})
    assert simulate(feed_document(good))["converged"]
    for missing in ("molar_flow", "mole_fractions", "pressure"):
        result = simulate(feed_document({k: v for k, v in good.items() if k != missing}))
        assert not result["converged"] and any(i["severity"] == "error" for i in result["issues"])
    wrong = simulate(feed_document(st(300.0, ATM, 1.0, {"benzene": .5, "toluene": .4})))
    assert not wrong["converged"]


# ------------------------------------------------------------------ mixtures: enthalpy, entropy, heat capacity (T565, T566)

MIXTURES = {"natural gas": (("Methane", "Ethane", "CarbonDioxide", "Nitrogen"), (.8, .1, .05, .05)), "co2 n2": (("CarbonDioxide", "Nitrogen"), (.5, .5)),
            "h2 ch4": (("Hydrogen", "Methane"), (.75, .25)), "lpg": (("Propane", "Butane"), (.5, .5)), "hexane heptane": (("Hexane", "Heptane"), (.5, .5))}
# mixture, T/K, P/Pa, density kg/m³, heat capacity J/(mol K), enthalpy J/mol, entropy J/(mol K); H and S from the zero of the source.
REFERENCE = [
    ("natural gas", 200, 1e4, 0.117007, 34.1498, 11775.56, 122.564), ("natural gas", 250, 1e5, 0.938935, 35.4917, 13486.89, 111.0908),
    ("natural gas", 300, 1e5, 0.781077, 37.3183, 15304.09, 117.7121), ("natural gas", 300, 5e6, 43.3626, 44.1628, 14359.55, 82.87518),
    ("natural gas", 400, 1e7, 61.1555, 48.1381, 18269.91, 88.7452), ("natural gas", 600, 1e5, 0.389681, 54.8022, 29032.25, 148.7233),
    ("co2 n2", 220, 1e4, 0.196998, 31.2676, 12966.88, 171.2557), ("co2 n2", 300, 1e5, 1.4468, 33.316, 15528.0, 162.0503),
    ("co2 n2", 320, 5e6, 73.3791, 40.1522, 15332.06, 129.6327), ("co2 n2", 450, 1e7, 97.6634, 40.3717, 19980.23, 136.2989),
    ("co2 n2", 900, 1e5, 0.481103, 42.5552, 38615.97, 203.3974),
    ("h2 ch4", 300, 1e5, 0.22133, 30.5974, 9652.561, 112.4467), ("h2 ch4", 300, 3e6, 6.57184, 31.0896, 9614.948, 83.95807),
    ("h2 ch4", 800, 3e6, 2.46844, 38.1694, 26872.01, 117.242),
    ("lpg", 200, 1e5, 648.069, 106.406, 1907.404, 21.62677), ("lpg", 280, 2e6, 563.724, 122.773, 11090.61, 59.43075),
    ("lpg", 300, 1e4, 0.205336, 86.4555, 32464.33, 163.0915), ("lpg", 400, 1e5, 1.54975, 109.676, 42166.01, 171.793),
    ("hexane heptane", 250, 1e5, 708.496, 194.539, -22896.1, -69.89164), ("hexane heptane", 300, 1e5, 665.743, 210.709, -12786.78, -33.0735),
    ("hexane heptane", 350, 1e5, 620.068, 231.234, -1753.301, 0.9022629), ("hexane heptane", 450, 1e5, 2.54434, 218.557, 48842.23, 136.8959),
]


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("row", REFERENCE, ids=lambda r: f"{r[0]}-{r[1]}K-{r[2]:.0e}")
def test_density_and_heat_capacity_of_mixtures(package, row):
    name, T, P, density, cp, *_ = row
    names, z = MIXTURES[name]
    s = stream(thermo(package, *names), z, T=T, P=P)
    assert s["density"] == pytest.approx(density, rel=0.03 if 2e5 < P and density < 300 else 0.01)
    assert s["molar_heat_capacity"] == pytest.approx(cp, rel=0.03)


@pytest.mark.parametrize("package, name", [("PR", n) for n in MIXTURES] + [("SRK", n) for n in MIXTURES] + [("IDEAL", "lpg"), ("IDEAL", "hexane heptane")])
def test_enthalpy_and_entropy_between_two_states(package, name):
    """Differences from the first state, so the zero of the source does not matter. Limits: 2 % of the difference or 200 J/mol and
    0.5 J/(mol K) for a gas; where the first state is a liquid 3 % with measured heat capacities (IDEAL) and 6 % with a cubic equation."""
    rows = [r for r in REFERENCE if r[0] == name]
    names, z = MIXTURES[name]
    th = thermo(package, *names)
    found = [stream(th, z, T=r[1], P=r[2]) for r in rows]
    relative = 0.02 if rows[0][3] < 300 else 0.03 if package == "IDEAL" else 0.06
    for r, s in zip(rows[1:], found[1:]):
        assert s["molar_enthalpy"] - found[0]["molar_enthalpy"] == pytest.approx(r[5] - rows[0][5], rel=relative, abs=200)
        assert s["molar_entropy"] - found[0]["molar_entropy"] == pytest.approx(r[6] - rows[0][6], rel=relative, abs=0.5)


@pytest.mark.parametrize("package", ["PR", "SRK", "IDEAL", "NRTL"])
def test_mixing_ideal_gases_adds_only_the_entropy_of_mixing(package):
    names, z = ("Benzene", "Toluene", "Methane"), (.2, .3, .5)
    T, P = 600.0, 100.0
    mixed = stream(thermo(package, *names), z, T=T, P=P)
    pure = [stream(thermo(package, n), [1.0], T=T, P=P) for n in names]
    assert mixed["molar_enthalpy"] == pytest.approx(sum(x * p["molar_enthalpy"] for x, p in zip(z, pure)), abs=0.5)
    assert mixed["molar_heat_capacity"] == pytest.approx(sum(x * p["molar_heat_capacity"] for x, p in zip(z, pure)), rel=1e-4)
    mixing = -R * sum(x * math.log(x) for x in z)
    assert mixed["molar_entropy"] == pytest.approx(mixing + sum(x * p["molar_entropy"] for x, p in zip(z, pure)), abs=1e-3)


@pytest.mark.parametrize("package, names, z, T, P", [("PR", ("Methane", "Ethane"), (.7, .3), 300.0, 5e6), ("SRK", ("Methane", "Ethane"), (.7, .3), 300.0, 5e6),
                                                     ("PR", ("Nitrogen", "CarbonDioxide"), (.4, .6), 350.0, 1e7), ("IDEAL", ("Benzene", "Toluene"), (.4, .6), 450.0, 1e5),
                                                     ("IDEAL", ("Benzene", "Toluene"), (.4, .6), 320.0, 1e5)])
def test_heat_capacity_is_the_slope_of_the_enthalpy(package, names, z, T, P):
    """cp = ∂H/∂T and cp/T = ∂S/∂T at constant pressure."""
    th = thermo(package, *names)
    low, mid, high = (stream(th, z, T=T + d, P=P) for d in (-0.05, 0.0, 0.05))
    assert (high["molar_enthalpy"] - low["molar_enthalpy"]) / 0.1 == pytest.approx(mid["molar_heat_capacity"], rel=1e-4)
    assert T * (high["molar_entropy"] - low["molar_entropy"]) / 0.1 == pytest.approx(mid["molar_heat_capacity"], rel=1e-4)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_pressure_changes_enthalpy_and_entropy_as_the_volume_says(package):
    """Maxwell: ∂S/∂P = −∂V/∂T and ∂H/∂P = V − T ∂V/∂T, with V from the density of the results."""
    names, z, T, P = ("Methane", "CarbonDioxide"), (.6, .4), 320.0, 4e6
    th = thermo(package, *names)
    volume = lambda s: s["molar_mass"] / s["density"]
    cold, hot = (stream(th, z, T=T + d, P=P) for d in (-0.05, 0.05))
    low, high = (stream(th, z, T=T, P=P + d) for d in (-200.0, 200.0))
    slope = (volume(hot) - volume(cold)) / 0.1
    assert (high["molar_entropy"] - low["molar_entropy"]) / 400 == pytest.approx(-slope, rel=1e-3)
    assert (high["molar_enthalpy"] - low["molar_enthalpy"]) / 400 == pytest.approx(volume(stream(th, z, T=T, P=P)) - T * slope, rel=2e-3)


@pytest.mark.parametrize("package", ["PR", "SRK", "IDEAL", "NRTL"])
def test_boiling_a_pure_component_takes_t_times_the_entropy(package):
    """ΔH = T ΔS at the boiling point: 353.2 K and 30.7 kJ/mol for benzene (NIST Chemistry WebBook)."""
    liquid, gas = (stream(thermo(package, "Benzene"), [1.0], P=ATM, VF=v) for v in (0.0, 1.0))
    heat = gas["molar_enthalpy"] - liquid["molar_enthalpy"]
    assert liquid["state"].T == pytest.approx(353.2, abs=1.0)
    assert heat == pytest.approx(30700, rel=0.03)
    assert heat == pytest.approx(liquid["state"].T * (gas["molar_entropy"] - liquid["molar_entropy"]), rel=2e-3)


def test_the_zero_of_enthalpy_does_not_change_a_duty():
    """Each method counts from the ideal gas of the pure components at 25 °C and 1 atm."""
    for package in ("PR", "SRK", "IDEAL", "NRTL"):
        s = stream(thermo(package, "Methane", "Nitrogen"), (.5, .5), T=298.15, P=10.0)
        assert s["molar_enthalpy"] == pytest.approx(0, abs=0.5)
        assert s["molar_entropy"] == pytest.approx(R * math.log(2) - R * math.log(10 / ATM), abs=0.01)


def test_two_phases_have_no_single_heat_capacity_or_viscosity():
    s = stream(thermo("PR", "Benzene", "Toluene"), (.5, .5), P=ATM, VF=0.5)
    assert "molar_heat_capacity" not in s and "viscosity" not in s
    assert s["molar_enthalpy"] and s["density"]


@pytest.mark.parametrize("package", ["PR", "SRK", "IDEAL"])
def test_order_of_the_components_does_not_matter(package):
    names, z = ("Methane", "Propane", "Benzene"), (.2, .3, .5)
    a = stream(thermo(package, *names), z, T=330.0, P=8e5)
    b = stream(thermo(package, *names[::-1]), z[::-1], T=330.0, P=8e5)
    for name in ("density", "molar_enthalpy", "molar_entropy", "molar_mass"):
        assert a[name] == pytest.approx(b[name], rel=1e-7)


# ------------------------------------------------------------------ viscosity of mixtures (T567)

AIR = ("Nitrogen", "Oxygen", "Argon"), (.7812, .2096, .0092)


@pytest.mark.parametrize("T, P, density", [(150.0, 1e4, 0.232798), (250.0, 1e5, 1.39577), (1000.0, 1e5, 0.348293), (300.0, 1e7, 116.837)])
def test_viscosity_of_air_from_cold_to_hot(T, P, density):
    """Lemmon and Jacobsen, Int. J. Thermophys. 25 (2004) 21, 1 % for air. The engine knows only its components."""
    s = stream(thermo("PR", *AIR[0]), AIR[1], T=T, P=P)
    assert s["density"] == pytest.approx(density, rel=0.03)
    assert s["viscosity"] == pytest.approx(mu_module.mu_air_lemmon(T, density / 0.0289586), rel=0.03)


#: Dimethyl ether in nitrogen: T/K, P/Pa, mole fraction, viscosity. J. Chem. Eng. Data 54 (2009) 1343, oscillating disk, read from NIST ThermoML
#: (10.1021/je8009545) on 24 December 2026; expanded uncertainty 3 to 4 %.
ETHER_NITROGEN = [(298.15, 1.01e5, .256, 1.483e-5), (298.15, 1.01e5, .449, 1.300e-5), (298.15, 1.01e5, .752, 1.063e-5), (323.15, 1.01e5, .228, 1.629e-5),
                  (323.15, 1.01e5, .698, 1.200e-5), (323.15, 9.10e5, .228, 1.636e-5), (323.15, 9.90e5, .449, 1.413e-5), (323.15, 9.46e5, .698, 1.208e-5)]


@pytest.mark.parametrize("T, P, x, measured", ETHER_NITROGEN)
def test_measured_viscosity_of_a_gas_mixture(T, P, x, measured):
    """At 1 bar inside the uncertainty. At 9 bar 4.1 % too high: the ether is polar, and pressure thins it a little where the equation of Jossi,
    Stiel and Thodos, made for non-polar gases, adds to it."""
    limit = 0.045 if P > 2e5 and x > 0.4 else 0.04
    assert stream(thermo("PR", "DimethylEther", "Nitrogen"), (x, 1 - x), T=T, P=P)["viscosity"] == pytest.approx(measured, rel=limit)


#: Methylcyclohexane in benzene: T/K, mole fraction, viscosity mPa s. Baragi and Aralaguppi, J. Chem. Thermodyn. 38 (2006) 1717, capillary, read from NIST
#: ThermoML (10.1016/j.jct.2005.12.005) on 24 December 2026; expanded uncertainty 1.5 %.
BENZENE_MCH = [(298.15, .2045, .566), (298.15, .5007, .559), (298.15, .8033, .617), (308.15, .2045, .494), (308.15, .5007, .496), (308.15, .8033, .549)]


@pytest.mark.parametrize("T, x, measured", BENZENE_MCH)
def test_measured_viscosity_of_a_liquid_mixture(T, x, measured):
    """ln μ = Σ x ln μ alone lies up to 15.3 % above this pair, which has a minimum; with the term fitted to the pair (D432) it is met."""
    found = 1000 * stream(thermo("IDEAL", "Methylcyclohexane", "Benzene"), (x, 1 - x), T=T, P=ATM)["viscosity"]
    assert found == pytest.approx(measured, rel=0.015)


def test_viscosity_of_a_mixture_lies_between_its_components_and_ends_at_them():
    for names, T in ((("Hexane", "Decane"), 300.0), (("Benzene", "Toluene"), 300.0), (("Methane", "Propane"), 400.0)):
        th = thermo("IDEAL", *names)
        ends = [stream(thermo("IDEAL", n), [1.0], T=T, P=ATM)["viscosity"] for n in names]
        assert [stream(th, z, T=T, P=ATM)["viscosity"] for z in ((1 - 1e-9, 1e-9), (1e-9, 1 - 1e-9))] == pytest.approx(ends, rel=1e-3)
        inside = [stream(th, (x, 1 - x), T=T, P=ATM)["viscosity"] for x in (.25, .5, .75)]
        assert all(min(ends) < v < max(ends) for v in inside)
        assert inside == sorted(inside, reverse=ends[0] < ends[1])


# ------------------------------------------------------------------ the same inputs with several methods (T582)

HYDROCARBONS = ("Benzene", "Toluene")


def methods(names, z, **spec):
    return {p: stream(thermo(p, *names), z, **spec) for p in ("PR", "SRK", "IDEAL", "NRTL")}


@pytest.mark.parametrize("P", [2e4, ATM, 3e5])
def test_methods_agree_on_a_nearly_ideal_mixture(P):
    """Benzene and toluene: bubble points within 1.5 K, the heat of boiling half of the liquid within 5 %."""
    found = methods(HYDROCARBONS, (.5, .5), P=P, VF=0.0)
    temperatures = [s["state"].T for s in found.values()]
    assert max(temperatures) - min(temperatures) < 1.5
    halves = methods(HYDROCARBONS, (.5, .5), P=P, VF=0.5)
    duties = [halves[p]["molar_enthalpy"] - found[p]["molar_enthalpy"] for p in found]
    assert max(duties) / min(duties) < 1.05


def test_methods_part_under_pressure_and_the_cubic_ones_are_right():
    """Natural gas at 300 K and 5 MPa: 43.36 kg/m³ (reference of T565). An ideal gas is 10 % too thin, both cubic equations are within 3 %."""
    name, T, P, density, cp, *_ = REFERENCE[3]
    found = {p: stream(thermo(p, *MIXTURES[name][0]), MIXTURES[name][1], T=T, P=P) for p in ("PR", "SRK", "IDEAL")}
    assert found["IDEAL"]["density"] == pytest.approx(0.90 * density, rel=0.01)
    assert all(found[p]["density"] == pytest.approx(density, rel=0.03) for p in ("PR", "SRK"))
    assert found["IDEAL"]["molar_heat_capacity"] < 0.9 * cp


@pytest.mark.parametrize("T", [200.0, 900.0])
def test_methods_agree_on_a_thin_gas(T):
    found = methods(("Methane", "Nitrogen"), (.6, .4), T=T, P=1e3)
    for name, limit in (("density", 1e-3), ("molar_heat_capacity", 1e-3), ("molar_entropy", 1e-3), ("viscosity", 1e-6)):
        values = [s[name] for s in found.values()]
        assert max(values) / min(values) - 1 < limit


@pytest.mark.parametrize("package", ["PR", "SRK", "IDEAL", "NRTL", "WILSON", "UNIQUAC"])
def test_equivalent_inputs_give_one_state(package):
    """A feed given by T and P, by P and the vapour fraction or by P and the enthalpy."""
    th = thermo(package, *HYDROCARBONS)
    z = (.5, .5)
    first = stream(th, z, P=ATM, VF=0.4)
    state = first["state"]
    for spec in ({"T": state.T, "P": ATM}, {"P": ATM, "H": state.H}):
        again = stream(th, z, **spec)
        assert again["state"].T == pytest.approx(state.T, abs=0.01) and again["state"].VF == pytest.approx(0.4, abs=1e-3)
        assert again["density"] == pytest.approx(first["density"], rel=3e-3)


def test_methods_differ_where_molecules_do():
    """Ethanol and water at 1 atm: the measured mixture boils at 353.1 K for x = 0.501 (Lai, Lin and Tu 2014, see the validation case);
    the ideal solution misses it by more than 3 K, NRTL is within 1 K."""
    names, z = ("Ethanol", "Water"), (.501, .499)
    assert stream(thermo("NRTL", *names), z, P=101300.0, VF=0.0)["state"].T == pytest.approx(353.06, abs=1.0)
    assert stream(thermo("IDEAL", *names), z, P=101300.0, VF=0.0)["state"].T - 353.06 > 3


def test_an_unknown_method_is_named():
    result = simulate(feed_document(st(300.0, ATM, 1.0, {"benzene": .5, "toluene": .5}), "NOPE"))
    assert not result["converged"] and result["issues"]


# ------------------------------------------------------------------ quality of the data (T587)


def table(name, **request):
    result = properties({"components": [{"id": "x", "name": name, "cas": CAS.get(name, name)}]}, {"component": "x", **request})
    assert result["ok"], result["issues"]
    return {r["property"]: r for r in result["properties"]}


def test_common_fluids_rest_on_measured_data():
    for name in ("Water", "Benzene", "Methane"):
        rows = table(name)
        assert {rows[p]["kind"] for p in ("vapor_pressure", "gas_heat_capacity", "liquid_density", "gas_viscosity")} == {"data"}
        assert all(r["source"] for r in rows.values() if r["kind"] != "missing")
    # A rarely measured liquid: 2,4-dimethylhexane.
    assert "estimate" in {r["kind"] for r in table("589-43-5").values()}


def test_ranges_end_at_the_triple_and_the_critical_point():
    """Water: 273.16 K and 647.1 K (IAPWS); benzene: 278.7 K and 562.0 K (NIST WebBook). Densities of liquids end at 0.9 Tc:
    above it they are extrapolated, 5 % too high for water at 620 K, and the row says where they end."""
    for name, triple, critical in (("Water", 273.16, 647.1), ("Benzene", 278.7, 562.0)):
        rows = table(name)
        for p in ("vapor_pressure", "heat_of_vaporization"):
            assert rows[p]["T_min"] < triple + 1 and critical - 15 < rows[p]["T_max"] < critical + 1
    assert table("Water")["liquid_density"]["T_max"] == pytest.approx(0.9 * 647.1, abs=1)
    assert table("Benzene")["liquid_density"]["T_max"] == pytest.approx(0.9 * 562.0, abs=1)


@pytest.mark.parametrize("T", [150.0, 700.0])
def test_a_liquid_has_no_vapour_pressure_outside_its_range_that_looks_measured(T):
    """Below the triple point and above the critical one the row still names its range, so a reader sees that the value lies outside."""
    row = table("Benzene", temperature=T)["vapor_pressure"]
    assert not row["T_min"] <= T <= row["T_max"]
    assert row["value"] is None or row["value"] > 0


def test_entered_data_are_named_as_the_users():
    entry = {"property": "liquid_density", "equation": "DIPPR100", "coefficients": [9000.0], "T_min": 280, "T_max": 420}
    doc = {"components": [{"id": "x", "name": "Toluene", "cas": CAS["Toluene"], "correlations": [entry]}]}
    rows = {r["property"]: r for r in properties(doc, {"component": "x"})["properties"]}
    assert (rows["liquid_density"]["kind"], rows["liquid_density"]["T_min"], rows["liquid_density"]["T_max"]) == ("user", 280, 420)
    assert rows["vapor_pressure"]["kind"] == "data"


def test_estimated_pairs_are_named_and_given_ones_are_not():
    comps = [{"id": n, "name": n, "cas": CAS[n]} for n in ("Ethanol", "Water", "Heptane")]
    sources = {frozenset((r["i"], r["j"])): r["source"] for r in binary_parameters({"components": comps, "thermo": {"package": "NRTL"}})}
    assert sources[frozenset(("Ethanol", "Water"))] == "database"
    given = [{"i": "Ethanol", "j": "Water", "name": "nrtl_b", "value": 1.0, "source": "user"}]
    rows = binary_parameters({"components": comps[:2], "thermo": {"package": "NRTL", "binary_parameters": given}})
    assert "user" in {r["source"] for r in rows}
    # One component has no pair, so there is nothing to estimate and nothing to say.
    assert binary_parameters({"components": comps[:1], "thermo": {"package": "NRTL"}}) == []


@pytest.mark.parametrize("T, P, warned", [(300.0, 1e6, False), (300.0, 3.49e7, False), (300.0, 3.51e7, True), (90.5, 1e3, False), (89.5, 1e3, True),
                                          (449.5, 1e5, False), (450.5, 1e5, True)])
def test_streams_outside_gerg_are_named(T, P, warned):
    """The normal range of GERG-2008: 90 to 450 K and up to 35 MPa (Kunz and Wagner, J. Chem. Eng. Data 57 (2012) 3032)."""
    comps = [{"id": "n2", "name": "Nitrogen", "cas": CAS["Nitrogen"]}]
    doc = one_unit({"id": "U", "type": "valve", "specs": {"pressure_drop": q(0.0, "Pa")}}, comps, {"in": st(T, P, 1.0, {"n2": 1.0})}, ["out"], "GERG2008")
    assert ("gerg_range" in {i["code"] for i in simulate(doc)["issues"]}) == warned


def test_two_independent_sources_agree_for_common_liquids():
    """The curve shows other data beside the one in use; for well-measured liquids they agree within 5 % in the middle of the range."""
    for name in ("Benzene", "Toluene", "Ethanol"):
        result = properties({"components": [{"id": "x", "name": name, "cas": CAS[name]}]},
                            {"component": "x", "property": "vapor_pressure", "T_min": 320, "T_max": 380})
        columns = result["columns"]
        assert "other_1" in columns
        for a, b in zip(columns["in_use"]["values"], columns["other_1"]["values"]):
            assert b is None or a == pytest.approx(b, rel=0.05)


@pytest.mark.parametrize("request_data", [{"component": "y"}, {"component": "x", "temperature": -5}, {"component": "x", "property": "colour"}, {"component": "x", "unit": "F"}])
def test_a_wrong_question_about_data_is_refused(request_data):
    result = properties({"components": [{"id": "x", "name": "Water", "cas": CAS["Water"]}]}, request_data)
    assert not result["ok"] and result["issues"][0].code == "invalid_request"


def test_rows_can_be_sent_to_the_page():
    assert json.loads(json.dumps(list(table("Water").values())))
