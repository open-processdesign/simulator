"""Formation data, vapour pressures and heat capacities against sources that the engine does not use (T617, T618, T620, T621).

NASA: coefficients of McBride, Gordon and Reno, NASA TM-4513 (1993), as distributed with Cantera 3 (`nasa_gas.yaml`,
`nasa_condensed.yaml`), evaluated outside this repository on 24 December 2026; ΔGf uses NASA's own elements.
NBS: Willingham et al., J. Res. NBS 35 (1945) 219, RP1670, measured vapour pressures; Osborne and Ginnings, J. Res. NBS 39
(1947) 453, RP1841, measured heat capacities and heats of vaporization of liquids.

Limits were set before the comparison: 4.2 kJ/mol (1 kcal/mol) for formation data, 2 % for heat capacities of gases, 3 % for those
of liquids and 1 % for heats of vaporization that rest on data (estimates: 3 %), 0.3 % for vapour pressures. What lies
outside is listed with its size.
"""

import math

import pytest

pytest.importorskip("thermo")

from test_formation import flowsheet

from opd_engine.adapters import formation
from opd_engine.adapters.correlations import property_data
from opd_engine.adapters.equilibrium import ln_k
from opd_engine.adapters.reference import _Thermo
from opd_engine.data.formation import FORMATION
from opd_engine.models import Component, Flowsheet
from opd_engine.runtime import properties, simulate

# name, CAS, ΔHf and ΔGf of the gas at 298.15 K (kJ/mol), Cp at 500, 1000 and 1500 K (J/(mol K))
NASA = [
    ("methane", "74-82-8", -74.60, -50.53, 46.49, 73.62, 90.02), ("ethane", "74-84-0", -83.85, -31.89, 77.74, 122.69, 145.23),
    ("propane", "74-98-6", -104.68, -24.30, 112.30, 174.84, 204.98), ("n-butane", "106-97-8", -125.79, -16.53, 148.41, 227.76, 265.31),
    ("isobutane", "75-28-5", -134.99, -21.44, 148.87, 228.76, 265.88), ("n-pentane", "109-66-0", -146.76, -8.63, 182.46, 281.58, 326.79),
    ("n-heptane", "142-82-5", -187.80, 8.23, 251.39, 382.18, 440.85), ("n-octane", "111-65-9", -208.75, 16.25, 285.93, 432.03, 496.04),
    ("ethylene", "74-85-1", 52.50, 68.45, 62.28, 94.10, 109.59), ("propylene", "115-07-1", 19.71, 62.22, 95.04, 144.62, 168.46),
    ("1-butene", "106-98-9", -0.54, 70.36, 128.77, 196.25, 228.18), ("isobutylene", "115-11-7", -17.10, 58.17, 129.18, 195.57, 227.77),
    ("1,3-butadiene", "106-99-0", 110.00, 150.61, 121.72, 173.46, 197.79), ("cyclopentane", "287-92-3", -78.40, 37.60, 149.46, 249.40, 292.54),
    ("cyclohexane", "110-82-7", -123.30, 32.07, 188.14, 314.86, 364.92), ("benzene", "71-43-2", 82.88, 129.77, 138.14, 211.32, 240.94),
    ("toluene", "108-88-3", 50.17, 122.52, 169.84, 261.30, 299.50), ("ethylbenzene", "100-41-4", 29.92, 130.89, 206.00, 314.54, 359.98),
    ("styrene", "100-42-5", 148.30, 215.03, 192.12, 285.64, 323.25), ("naphthalene", "91-20-3", 150.58, 224.16, 219.22, 329.64, 372.79),
    ("phenol", "108-95-2", -96.40, -32.66, 161.63, 232.81, 261.64), ("acetylene", "74-86-2", 228.20, 210.68, 54.72, 67.91, 75.91),
    ("methanol", "67-56-1", -200.94, -162.22, 59.53, 89.66, 104.99), ("ethanol", "64-17-5", -234.95, -167.72, 95.56, 142.91, 165.40),
    ("2-propanol", "67-63-0", -272.70, -173.33, 132.83, 196.38, 225.87), ("dimethyl ether", "115-10-6", -184.11, -112.94, 92.78, 141.42, 165.14),
    ("ethylene oxide", "75-21-8", -52.63, -13.12, 74.98, 115.24, 132.69), ("formaldehyde", "50-00-0", -108.58, -102.55, 43.67, 61.99, 70.83),
    ("acetaldehyde", "75-07-0", -166.19, -132.96, 76.53, 112.61, 129.54), ("formic acid", "64-18-6", -378.57, -350.97, 62.56, 89.47, 98.34),
    ("acetic acid", "64-19-7", -432.25, -374.26, 93.78, 139.39, 156.70), ("acetonitrile", "75-05-8", 64.43, 82.28, 69.40, 98.42, 112.53),
    ("hydrogen cyanide", "74-90-8", 135.00, 124.58, 41.74, 50.23, 55.22), ("chloroform", "67-66-3", -102.91, -70.11, 80.55, 95.53, 100.79),
    ("methyl chloride", "74-87-3", -81.97, -58.41, 55.12, 78.97, 90.47), ("water", "7732-18-5", -241.83, -228.58, 35.21, 41.29, 47.33),
    ("carbon dioxide", "124-38-9", -393.51, -394.38, 44.62, 54.32, 58.23), ("carbon monoxide", "630-08-0", -110.53, -137.17, 29.81, 33.16, 35.13),
    ("ammonia", "7664-41-7", -45.94, -16.41, 41.94, 56.28, 65.81), ("hydrogen sulfide", "7783-06-4", -20.50, None, 37.19, 45.79, 51.41),
    ("sulfur dioxide", "7446-09-5", -296.83, None, 46.56, 54.48, 56.96), ("hydrogen chloride", "7647-01-0", -92.31, -95.30, 29.31, 31.63, 34.03),
    ("nitrogen dioxide", "10102-44-0", 34.19, 52.32, 43.62, 53.01, 56.19), ("nitrous oxide", "10024-97-2", 81.60, 103.72, 45.89, 55.22, 59.01),
    ("hydrogen", "1333-74-0", 0.0, 0.0, 29.30, 30.16, 32.36), ("nitrogen", "7727-37-9", 0.0, 0.0, 29.60, 32.68, 34.77),
    ("oxygen", "7782-44-7", 0.0, 0.0, 31.08, 34.88, 36.51),
]
FORMATION_OUTSIDE = {"74-90-8": 6.0, "75-05-8": 10.0}  # kJ/mol; newer evaluations moved: HCN 129.3, acetonitrile 74.0
CP_OUTSIDE = {"67-63-0": 0.04, "10102-44-0": 0.06, "74-90-8": 0.03, "100-42-5": 0.05}  # the last one is Joback's estimate

# reaction: stoichiometry, then (T, ΔH in kJ/mol, ln K) from NASA's coefficients
REACTIONS = {
    "ethane cracking": ({"ethane": -1, "ethylene": 1, "hydrogen": 1}, [(600, 140.96, -12.404), (1000, 143.27, -1.001), (1300, 143.22, 2.977)]),
    "steam reforming": ({"methane": -1, "water": -1, "carbon monoxide": 1, "hydrogen": 3}, [(600, 217.64, -14.469), (1000, 224.99, 3.277), (1300, 226.18, 9.543)]),
    "styrene": ({"ethylbenzene": -1, "styrene": 1, "hydrogen": 1}, [(600, 123.56, -9.464), (1000, 125.90, 0.547), (1300, 125.68, 4.041)]),
    "hydrodealkylation": ({"toluene": -1, "hydrogen": -1, "benzene": 1, "methane": 1}, [(600, -46.31, 8.604), (1000, -50.23, 4.744), (1300, -51.62, 3.330)]),
    "ammonia": ({"nitrogen": -1, "hydrogen": -3, "ammonia": 2}, [(600, -102.92, -6.359), (1000, -110.28, -14.898), (1300, -112.38, -17.990)]),
    "methanol": ({"carbon monoxide": -1, "hydrogen": -2, "methanol": 1}, [(600, -100.26, -9.119), (1000, -105.00, -17.360), (1300, -105.19, -20.281)]),
    "acetylene": ({"methane": -2, "acetylene": 1, "hydrogen": 3}, [(600, 393.25, -47.831), (1000, 403.21, -15.894), (1300, 404.66, -4.676)]),
    "butadiene": ({"1-butene": -1, "1,3-butadiene": 1, "hydrogen": 1}, [(600, 117.36, -9.387), (1000, 122.44, 0.225), (1300, 123.67, 3.642)]),
}
CAS = {row[0]: row[1] for row in NASA}
ids = lambda row: row[0]  # noqa: E731


def pure(cas, *correlations):
    constants, props = property_data([Component(id="x", name="x", cas=cas, correlations=list(correlations))])
    formation.correct(constants, [cas])
    return constants, props


# ------------------------------------------------------------------ formation data


@pytest.mark.parametrize("row", NASA, ids=ids)
def test_formation_enthalpy(row):
    assert pure(row[1])[0].Hfgs[0] / 1e3 == pytest.approx(row[2], abs=FORMATION_OUTSIDE.get(row[1], 4.2))


@pytest.mark.parametrize("row", [r for r in NASA if r[3] is not None], ids=ids)
def test_formation_gibbs_energy(row):
    assert pure(row[1])[0].Gfgs[0] / 1e3 == pytest.approx(row[3], abs=FORMATION_OUTSIDE.get(row[1], 4.2))


def reaction(name):
    stoichiometry, points = REACTIONS[name]
    return _Thermo(Flowsheet.model_validate(flowsheet([(n, CAS[n]) for n in stoichiometry]))), list(stoichiometry.values()), points


@pytest.mark.parametrize("name", REACTIONS)
def test_heat_of_reaction_of_hot_gases(name):
    """Formation enthalpy plus the heat capacity up to 1300 K. Before T1320 ethane cracking was 6 kJ/mol off at 1300 K and acetylene from methane over 20."""
    th, nu, points = reaction(name)
    for T, dH, _ in points:
        found = sum(n * (th.constants.Hfgs[i] + th.props.HeatCapacityGases[i].T_dependent_property_integral(298.15, T)) for i, n in enumerate(nu))
        assert found / 1e3 == pytest.approx(dH, abs=2.5), T


@pytest.mark.parametrize("name", REACTIONS)
def test_equilibrium_constant_of_hot_gases(name):
    """2.5 kJ/mol of the Gibbs energy: 0.5 in ln K at 600 K, 0.23 at 1300 K."""
    th, nu, points = reaction(name)
    for T, _, lnK in points:
        assert ln_k(th, nu, T) == pytest.approx(lnK, abs=2500 / (8.314462618 * T)), T


def test_formation_data_of_the_user_come_first():
    groups = {"-CH3": 2, "-CH2-": 4}

    def hf(**more):
        doc = flowsheet([("x", "71-43-2")])
        doc["components"] = [{"id": "c0", "name": "own", "user": {"joback_groups": groups, **more}}]
        c = _Thermo(Flowsheet.model_validate(doc)).constants
        return c.Hfgs[0], c.Gfgs[0]

    assert hf() == pytest.approx((-166.9e3, -0.1e3), abs=8e3)  # hexane; the groups alone give an estimate
    assert hf(heat_of_formation_J_mol=-166.0e3, gibbs_of_formation_J_mol=-0.5e3) == (-166.0e3, -0.5e3)


def test_every_formation_value_names_its_source_and_is_marked_when_estimated():
    known = {"NIST WebBook", "CRC Handbook", "Yaws", "ATcT", "API TDB", "JANAF", "Joback", "structure"}
    for cas, (H, G, *sources) in FORMATION.items():
        assert abs(H) < 6e6 and (G is None) == (sources[1] is None), cas
        assert {s.removesuffix(", liquid") for s in sources if s} <= known, (cas, sources)
        assert formation.estimated(cas) == any(s in ("Joback", "structure") for s in sources), cas


# ------------------------------------------------------------------ heat capacities


@pytest.mark.parametrize("row", NASA, ids=ids)
def test_heat_capacity_of_the_gas_up_to_1500_K(row):
    """T1320: the polynomials of the reference equations of state end at 300 to 825 K; ethylene was 17 % too high at 1000 K."""
    cp = pure(row[1])[1].HeatCapacityGases[0]
    for T, value in zip((500.0, 1000.0, 1500.0), row[4:]):
        assert cp.T_dependent_property(T) == pytest.approx(value, rel=CP_OUTSIDE.get(row[1], 0.02)), T


@pytest.mark.parametrize("name", ["ethylene", "methane", "acetylene", "toluene", "sulfur dioxide", "dimethyl ether"])
def test_joined_heat_capacity(name):
    """Unchanged below the join, a small step at it, and an enthalpy and entropy that are the integrals of the values."""
    from thermo import HeatCapacityGas

    cp, single = pure(CAS[name])[1].HeatCapacityGases[0], HeatCapacityGas(CASRN=CAS[name])
    join = single.T_limits["HEOS_FIT"][1]
    assert cp.method in ("HEOS_FIT_TRCIG", "HEOS_FIT_WEBBOOK_SHOMATE", "HEOS_FIT_NASA")
    assert cp.T_dependent_property(join - 1) == single.T_dependent_property(join - 1)
    assert cp.T_dependent_property(join + 0.01) == pytest.approx(cp.T_dependent_property(join - 0.01), rel=0.05)
    low, high, n = join - 100, join + 700, 800
    T = [low + (k + 0.5) * (high - low) / n for k in range(n)]
    assert cp.T_dependent_property_integral(low, high) == pytest.approx(sum(cp.T_dependent_property(t) for t in T) * (high - low) / n, rel=1e-5)
    assert cp.T_dependent_property_integral_over_T(low, high) == pytest.approx(sum(cp.T_dependent_property(t) / t for t in T) * (high - low) / n, rel=1e-5)
    assert cp.T_dependent_property_integral(high, low) == pytest.approx(-cp.T_dependent_property_integral(low, high))


def test_heating_a_hot_gas_takes_the_heat_of_the_reference():
    """1 mol/s of ethylene from 600 to 1100 K: 42.96 kW with NASA's coefficients (integral of Cp); 11 % more before T1320."""
    q = lambda v, u: {"value": v, "unit": u}  # noqa: E731
    doc = flowsheet([("ethylene", "74-85-1")])
    doc["units"] = [{"id": "F", "type": "feed"}, {"id": "H", "type": "heater", "specs": {"temperature": q(1100.0, "K")}}, {"id": "P", "type": "product"}]
    doc["streams"] = [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H", "port": "in"},
                       "state": {"temperature": q(600.0, "K"), "pressure": q(1e5, "Pa"), "molar_flow": q(1.0, "mol/s"), "mole_fractions": {"c0": 1.0}}},
                      {"id": "S2", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P", "port": "in"}}]
    out = simulate(doc)
    assert out["converged"], out["issues"]
    assert out["document"]["results"]["units"]["H"]["duty"]["value"] == pytest.approx(42957, rel=0.01)


def test_overview_names_both_sources_of_a_joined_heat_capacity():
    doc = {"components": [{"id": "a", "name": "ethylene", "cas": "74-85-1"}]}
    row = {r["property"]: r for r in properties(doc, {"component": "a", "temperature": 1000.0})["properties"]}["gas_heat_capacity"]
    assert row["kind"] == "data" and "CoolProp" in row["source"] and "above its range" in row["source"] and row["T_max"] >= 3000
    assert row["value"] == pytest.approx(94.10, rel=0.02)


# Osborne and Ginnings, table 3: heat capacity at 25 °C, int. J/(g K); checked with the constants A + Bt + Ct² of the same table.
LIQUID_CP = {"592-27-8": 2.2020, "589-81-1": 2.1852, "589-53-7": 2.1976, "592-13-2": 2.1812, "563-16-6": 2.1584, "540-84-1": 2.0880, "565-75-3": 2.1648}
# table 1: heat of vaporization at 25 °C, int. J/g
VAPORIZATION = {"142-82-5": 364.68, "592-13-2": 331.39, "540-84-1": 307.48, "565-75-3": 330.06, "560-21-4": 325.76, "111-65-9": 363.11, "111-84-2": 362.02, "124-18-5": 360.96}
INTERNATIONAL = 1.000165  # J per international joule of the NBS


@pytest.mark.parametrize("cas", LIQUID_CP)
def test_heat_capacity_of_measured_liquids(cas):
    constants, props = pure(cas)
    assert props.HeatCapacityLiquids[0](298.15) / constants.MWs[0] == pytest.approx(LIQUID_CP[cas] * INTERNATIONAL, rel=0.03)


@pytest.mark.parametrize("cas", VAPORIZATION)
def test_heat_of_vaporization_of_measured_liquids(cas):
    constants, props = pure(cas)
    model = props.EnthalpyVaporizations[0]
    limit = 0.03 if model.method == "RIEDEL" or cas == "560-21-4" else 0.01  # 2,3,3-trimethylpentane is 1.25 % high
    assert model(298.15) / constants.MWs[0] == pytest.approx(VAPORIZATION[cas] * INTERNATIONAL, rel=limit)


# ------------------------------------------------------------------ vapour pressures

# Willingham et al., table 2: °C and mm Hg; the first and last point and two or three between.
MEASURED_PSAT = {
    "toluene": [(111.509, 779.34), (89.667, 402.43), (66.079, 175.89), (45.948, 77.28), (35.366, 47.68)],
    "ethylbenzene": [(137.124, 779.34), (114.020, 402.44), (89.071, 175.89), (67.775, 77.28), (56.589, 47.68)],
    "hexane": [(69.541, 779.41), (49.803, 402.45), (24.717, 149.41), (13.033, 87.74)],
    "cyclohexane": [(81.582, 779.49), (60.969, 402.48), (38.798, 175.91), (19.915, 77.28)],
    "methylcyclopentane": [(72.634, 779.44), (52.499, 402.46), (30.816, 175.91), (15.035, 87.73)],
}
ALL = CAS | {"hexane": "110-54-3", "methylcyclopentane": "96-37-7"}
# table 3: log10(P/mm Hg) = A − B/(C + t/°C)
PRINTED_ANTOINE = {"71-43-2": (6.89324, 1203.835, 219.924), "540-84-1": (6.81189, 1257.840, 220.735), "110-82-7": (6.84498, 1203.526, 222.863)}
MMHG = 133.322368


@pytest.mark.parametrize("name", MEASURED_PSAT)
def test_measured_vapour_pressures(name):
    psat = pure(ALL[name])[1].VaporPressures[0]
    for t, p in MEASURED_PSAT[name]:
        assert psat(t + 273.15) == pytest.approx(p * MMHG, rel=3e-3), t


@pytest.mark.parametrize("cas", PRINTED_ANTOINE)
def test_vapour_pressures_between_the_measured_points(cas):
    A, B, C = PRINTED_ANTOINE[cas]
    psat = pure(cas)[1].VaporPressures[0]
    for t in (20, 35, 50, 65, 80):
        assert psat(t + 273.15) == pytest.approx(10 ** (A - B / (C + t)) * MMHG, rel=3e-3)


@pytest.mark.parametrize("cas", PRINTED_ANTOINE)
def test_a_printed_equation_can_be_entered(cas):
    """Constants for mm Hg and °C become those of the document: the factor of the unit and C − 273.15."""
    A, B, C = PRINTED_ANTOINE[cas]
    entry = {"property": "vapor_pressure", "equation": "ANTOINE", "coefficients": [A, B, C - 273.15], "factor": MMHG, "T_min": 285, "T_max": 356}
    entered, own = pure(cas, entry)[1].VaporPressures[0], pure(cas)[1].VaporPressures[0]
    assert entered.method == "USER" and own.method != "USER"
    for T in (290, 320, 350):
        assert entered.T_dependent_property(T) == pytest.approx(own.T_dependent_property(T), rel=3e-3)
        assert entered.T_dependent_property(T) == pytest.approx(MMHG * 10 ** (A - B / (C + T - 273.15)), rel=1e-9)


@pytest.mark.parametrize("name", ["toluene", "hexane", "ethanol", "water", "methylcyclopentane", "acetic acid"])
def test_vapour_pressure_and_heat_of_vaporization_agree(name):
    """Clapeyron: ΔHv = R T² (Zg − Zl) d(ln P)/dT, with Zg from the second virial coefficient (Pitzer and Curl); acetic acid forms pairs."""
    constants, props = pure(ALL[name])
    Tc, Pc, w = constants.Tcs[0], constants.Pcs[0], constants.omegas[0]
    T = 0.6 * Tc
    psat, R = props.VaporPressures[0], 8.314462618
    slope = (math.log(psat(T + 0.5)) - math.log(psat(T - 0.5)))
    Tr, P = T / Tc, psat(T)
    B = R * Tc / Pc * (0.083 - 0.422 / Tr**1.6 + w * (0.139 - 0.172 / Tr**4.2))
    heat = R * T**2 * (1 + (B - props.VolumeLiquids[0](T, P)) * P / (R * T)) * slope
    if name == "acetic acid":
        assert heat > 1.3 * props.EnthalpyVaporizations[0](T)
    else:
        assert heat == pytest.approx(props.EnthalpyVaporizations[0](T), rel=0.015)


def test_vapour_pressure_outside_its_range():
    """The overview gives the range, and no value above the critical temperature."""
    doc = {"components": [{"id": "a", "name": "toluene", "cas": "108-88-3"}]}
    answer = properties(doc, {"component": "a", "property": "vapor_pressure", "temperature": 700.0, "T_min": 300, "T_max": 590})
    row = {r["property"]: r for r in answer["properties"]}["vapor_pressure"]
    assert row["T_max"] == pytest.approx(591.75, abs=0.5) and row["T_min"] < 200
    values = [v for v in answer["columns"]["in_use"]["values"] if v]
    assert values == sorted(values) and values[-1] < 4.13e6
