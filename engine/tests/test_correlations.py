"""Property correlations (T186): checked choices, equations of the document, overview for display."""

import math

import pytest

from opd_engine.adapters.correlations import property_data
from opd_engine.models import Component
from opd_engine.runtime import properties, simulate, validate

ATM = 101325.0
# DIPPR coefficients printed in Perry's Handbook, 8th ed., tables 2-8, 2-32, 2-150, 2-153, 2-156 (kmol, J, K, Pa).
ETHANOL_PSAT = {"property": "vapor_pressure", "equation": "DIPPR101", "coefficients": [73.304, -7122.3, -7.1424, 2.8853e-06, 2],
                "T_min": 159.05, "T_max": 513.9}
ETHANOL_DENSITY = {"property": "liquid_density", "equation": "DIPPR105", "coefficients": [1.6288, 0.27469, 514, 0.23178],
                   "factor": 1000, "T_min": 159.05, "T_max": 513}


def pure(cas: str, *correlations: dict):
    constants, props = property_data([Component(id="x", name="x", cas=cas, correlations=list(correlations))])
    return constants, props


@pytest.mark.parametrize("cas", [
    "111-87-5",  # 1-octanol
    "100-18-5",  # 1,4-diisopropylbenzene: the WebBook's Antoine equation does not reach its boiling point
    "112-30-1",  # 1-decanol: Wagner coefficients that miss it
    "124-10-7",  # methyl myristate
    "90-12-0",  # 1-methylnaphthalene
])
def test_vapour_pressure_is_one_atmosphere_at_the_boiling_point(cas):
    constants, props = pure(cas)
    assert props.VaporPressures[0].T_dependent_property(constants.Tbs[0]) == pytest.approx(ATM, rel=0.05)


def test_estimated_vapour_pressure_passes_through_boiling_and_critical_point():
    from opd_engine.data.correlation_methods import AMBROSE_WALTON_OMEGA
    from opd_engine.data.property_fits import VAPOR_PRESSURES

    for cas in [c for c in AMBROSE_WALTON_OMEGA if c not in VAPOR_PRESSURES][::40]:  # measured ones: test_property_fits.py
        constants, props = pure(cas)
        p = props.VaporPressures[0]
        assert p.method == "AMBROSE_WALTON_TB"
        assert p.T_dependent_property(constants.Tbs[0]) == pytest.approx(ATM, rel=1e-3)
        assert p.T_dependent_property(constants.Tcs[0] * 0.99999) == pytest.approx(constants.Pcs[0], rel=1e-3)


def test_joined_equations_rise_up_to_the_critical_point():
    from opd_engine.data.correlation_methods import DIPPR101
    from opd_engine.data.property_fits import VAPOR_PRESSURES

    for cas in [c for c in DIPPR101 if c not in VAPOR_PRESSURES][::10]:
        constants, props = pure(cas)
        p, Tc = props.VaporPressures[0], constants.Tcs[0]
        assert p.method == "DIPPR101_JOINED"
        assert p.T_dependent_property(constants.Tbs[0]) == pytest.approx(ATM, rel=0.05)
        values = [p.T_dependent_property(T) for T in (0.6 * Tc, 0.7 * Tc, 0.8 * Tc, 0.9 * Tc, 0.99 * Tc)]
        assert values == sorted(values)


def test_better_estimates_replace_the_first_choice_of_thermo():
    _, props = pure("589-43-5")  # 2,4-dimethylhexane
    assert props.HeatCapacityLiquids[0].method != "DADGOSTAR_SHAW"
    assert props.ThermalConductivityGases[0].method != "GHARAGHEIZI_G"


@pytest.mark.parametrize("name, attribute, entry, expected", [
    # Values printed in Perry's tables beside the coefficients, at the lower temperature limit.
    ("density", "VolumeLiquids", ETHANOL_DENSITY, 1 / 19413),
    ("psat", "VaporPressures", ETHANOL_PSAT, 4.96e-4),
])
def test_printed_equation_gives_the_printed_value(name, attribute, entry, expected):
    _, props = pure("64-17-5", entry)
    target = getattr(props, attribute)[0]
    assert target.method == "USER"
    assert target.T_dependent_property(159.05) == pytest.approx(expected, rel=0.03)


@pytest.mark.parametrize("equation, coefficients", [
    ("DIPPR100", [100, 0.2]), ("DIPPR102", [50, 0.1, 10, 100]), ("DIPPR104", [50, 100, 1e6]), ("DIPPR107", [33, 26, 2600, 9, 1200]),
    ("DIPPR114", [6, 100, 3, 1]), ("DIPPR127", [30, 20, 800, 10, 1500, 5, 3000]), ("DIPPR106", [500, 0.4]), ("DIPPR116", [10, 20, 5, 3]),
])
def test_factor_scales_every_equation(equation, coefficients):
    entry = {"property": "gas_heat_capacity", "equation": equation, "coefficients": coefficients, "T_min": 300, "T_max": 500}
    one = pure("64-17-5", entry)[1].HeatCapacityGases[0].T_dependent_property(400)
    small = pure("64-17-5", {**entry, "factor": 0.001})[1].HeatCapacityGases[0].T_dependent_property(400)
    assert small == pytest.approx(one * 1e-3, rel=1e-9)


@pytest.mark.parametrize("entry", [
    {"equation": "ANTOINE", "coefficients": [8.20417, 1642.89, -42.85], "factor": 133.322368, "T_min": 216, "T_max": 353},
    {"equation": "DIPPR101", "coefficients": [73.304, -7122.3, -7.1424, 2.8853e-06, 2], "T_min": 159.05, "T_max": 513.9},
])
def test_vapour_pressure_equations_agree_with_the_boiling_point(entry):
    _, props = pure("64-17-5", {"property": "vapor_pressure", **entry})
    assert props.VaporPressures[0].T_dependent_property(351.44) == pytest.approx(ATM, rel=0.01)


def flash(**component) -> dict:
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t", "thermo": {"package": "IDEAL"},
            "components": [{"id": "a", "name": "ethanol", "cas": "64-17-5", **component}],
            "units": [{"id": "F", "type": "feed"}, {"id": "H", "type": "heater", "specs": {
                "temperature": {"value": 340, "unit": "K"}, "pressure_drop": {"value": 0, "unit": "Pa"}}}, {"id": "P", "type": "product"}],
            "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H", "port": "in"},
                         "state": {"temperature": {"value": 300, "unit": "K"}, "pressure": {"value": ATM, "unit": "Pa"},
                                   "molar_flow": {"value": 1, "unit": "mol/s"}, "mole_fractions": {"a": 1}}},
                        {"id": "S2", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P", "port": "in"}}]}


def test_simulation_uses_the_entered_equation():
    # A vapour pressure of twice the true one boils ethanol before 340 K.
    double = {**ETHANOL_PSAT, "factor": 2}
    before, after = simulate(flash()), simulate(flash(correlations=[double]))
    assert before["converged"] and after["converged"]
    fraction = [r["document"]["results"]["streams"]["S2"]["vapor_fraction"]["value"] for r in (before, after)]
    assert fraction == [0, 1]


@pytest.mark.parametrize("change, text", [
    ({"coefficients": [1]}, "coefficients"), ({"equation": "ANTOINE", "property": "liquid_viscosity", "coefficients": [1, 2, 3]}, "vapour pressure"),
    ({"equation": "WAGNER25", "coefficients": [-8, 1, -4, 3], "T_max": 600}, "critical"),
    ({"equation": "DIPPR100", "coefficients": [-5]}, "positive"),
    ({"equation": "WAGNER25", "coefficients": [-8, 1, -4, 3], "factor": 2}, "factor"),
    ({"property": "gas_heat_capacity", "equation": "DIPPR100", "coefficients": [65000]}, "unit factor"),  # J/(kmol K)
])
def test_unusable_equation_is_reported_by_name(change, text):
    issues = validate(flash(correlations=[{**ETHANOL_PSAT, **change}]))
    (issue,) = [i for i in issues if i["code"] == "invalid_correlation"]
    assert text in issue["params"]["detail"] and issue["target"]["id"] == "a"


def test_overview_names_sources_and_values():
    doc = flash(correlations=[{**ETHANOL_DENSITY, "reference": "Perry 8"}])
    r = properties(doc, {"component": "a", "property": "liquid_density"})
    rows = {row["property"]: row for row in r["properties"]}
    assert len(rows) == 10
    assert (rows["liquid_density"]["kind"], rows["liquid_density"]["source"]) == ("user", "Perry 8")
    assert rows["vapor_pressure"]["kind"] == "data"
    # Liquid ethanol at 25 °C: 785 kg/m3 (CRC Handbook), 1.074 mPa s, 22.0 mN/m.
    assert rows["liquid_density"]["value"] * 0.046069 == pytest.approx(785, rel=0.01)
    assert rows["liquid_viscosity"]["value"] == pytest.approx(1.074e-3, rel=0.03)
    assert rows["surface_tension"]["value"] == pytest.approx(0.022, rel=0.02)
    columns = r["columns"]
    assert columns["in_use"]["label"] == "Perry 8" and "other_1" in columns
    for a, b in zip(columns["in_use"]["values"], columns["other_1"]["values"]):
        assert b is None or math.isclose(a, b, rel_tol=0.1)


def test_overview_marks_estimates_and_works_for_own_components():
    r = properties({"components": [{"id": "x", "name": "own", "user": {"joback_groups": {"-CH3": 2, "-CH2-": 4}}}]}, {"component": "x"})
    kinds = {row["property"]: row["kind"] for row in r["properties"]}
    assert r["ok"] and kinds["gas_heat_capacity"] == "user" and kinds["vapor_pressure"] == "estimate"
    assert not properties({"components": []}, {"component": "x"})["ok"]


def test_own_component_can_carry_equations():
    data = {"id": "x", "name": "own", "user": {"joback_groups": {"-CH3": 2, "-CH2-": 4}},
            "correlations": [{"property": "gas_heat_capacity", "equation": "DIPPR100", "coefficients": [150], "T_min": 200, "T_max": 1000}]}
    _, props = property_data([Component.model_validate(data)])
    assert props.HeatCapacityGases[0].T_dependent_property(400) == pytest.approx(150)


#: Liquid heat capacities at 298.15 K, J/(mol K), of the CRC Handbook's table of standard properties (shipped with `chemicals`).
MEASURED_LIQUID_CP = {"56-23-5": 131, "75-15-0": 76, "127-18-4": 143, "10026-04-7": 145, "7697-37-2": 110, "7646-78-8": 165, "392-56-3": 222, "434-64-0": 262, "10294-34-5": 107}


@pytest.mark.parametrize("cas", MEASURED_LIQUID_CP)
def test_liquids_without_hydrogen_and_carbon_have_the_measured_heat_capacity(cas):
    """The first choice of `thermo` is 28 to 60 % too low for these (T373)."""
    from opd_engine.adapters.correlations import property_data

    _, props = property_data([Component(id="a", name="a", cas=cas)])
    assert props.HeatCapacityLiquids[0](298.15) == pytest.approx(MEASURED_LIQUID_CP[cas], rel=0.18)


def test_no_measured_or_estimated_heat_capacity_is_absurd():
    """Phenol took 861 J/(mol K) from a misprinted table and phenanthrene 1.6e5 from a wrong critical temperature; the solids melt to about 200 and 316."""
    from opd_engine.adapters.correlations import property_data

    constants, props = property_data([Component(id="a", name="a", cas="108-95-2"), Component(id="b", name="b", cas="85-01-8")])
    phenol, phenanthrene = props.HeatCapacityLiquids
    assert phenol(330.0) == pytest.approx(200, rel=0.1)
    assert 280 < phenanthrene(400.0) < 380
    assert props.HeatCapacityGases[0](298.15) < phenol(320.0)


def test_halides_have_the_measured_heat_capacity_as_a_gas():
    from opd_engine.adapters.correlations import property_data

    for cas, value in (("7646-78-8", 98.3), ("7783-81-5", 129.6), ("10038-98-9", 96.1)):  # tin tetrachloride, uranium hexafluoride, germanium tetrachloride
        _, props = property_data([Component(id="a", name="a", cas=cas)])
        assert props.HeatCapacityGases[0](298.15) == pytest.approx(value, rel=0.01)


@pytest.mark.parametrize("cas", ["85-01-8", "122-39-4", "110-16-7"])
def test_corrected_critical_points_give_the_boiling_point(cas):
    """Peng-Robinson with the corrected constants boils within 2.5 % of the measured temperature (T372); before, phenanthrene had no liquid at all."""
    from thermo.eos import PR

    from opd_engine.adapters.correlations import property_data

    constants, _ = property_data([Component(id="a", name="a", cas=cas)])
    Tb = constants.Tbs[0]
    eos = PR(T=Tb, P=101325, Tc=constants.Tcs[0], Pc=constants.Pcs[0], omega=constants.omegas[0])
    assert eos.Tsat(101325) == pytest.approx(Tb, rel=0.025)
    assert constants.Zcs[0] == pytest.approx(0.25, abs=0.04)


def test_boiling_points_are_those_at_one_atmosphere():
    """Four boiling points of the library were measured in vacuum (T372); the vapour pressure in use reaches 1 atm at the new ones."""
    from opd_engine.adapters.correlations import property_data
    from opd_engine.data.critical_points import BOILING

    for cas, Tb in BOILING.items():
        constants, props = property_data([Component(id="a", name="a", cas=cas)])
        assert constants.Tbs[0] == Tb
        assert props.VaporPressures[0](Tb) == pytest.approx(101325, rel=0.05), cas
