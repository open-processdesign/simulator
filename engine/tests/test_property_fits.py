"""Pure liquids corrected to the measurements of the NIST ThermoML archive (T371-T376)."""

import math

import pytest

from opd_engine.adapters.correlations import MEASURED, property_data
from opd_engine.data.property_fits import ARTICLES, RATIOS, VAPOR_PRESSURES
from opd_engine.models import Component
from opd_engine.runtime import properties


def pure(cas: str, **options):
    return property_data([Component(id="x", name="x", cas=cas)], **options)


# Measured values as printed in the articles named; (CAS, property, T/K, value in SI units).
MEASUREMENTS = [
    ("127-19-5", "VaporPressures", 383.15, 17550.4, "10.1016/j.jct.2004.09.015", 0.03),  # N,N-dimethylacetamide
    ("127-19-5", "ViscosityLiquids", 298.15, 0.000945, "10.1021/je050538q", 0.03),
    ("584-02-1", "VaporPressures", 359.24, 32664.0, "10.1016/j.fluid.2010.06.020", 0.02),  # 3-pentanol
    ("108-67-8", "ViscosityLiquids", 298.15, 0.0006572, "10.1016/j.fluid.2007.07.016", 0.03),  # mesitylene
    ("102-71-6", "ViscosityLiquids", 313.15, 0.1959, "10.1021/je100078w", 0.08),  # triethanolamine
    ("108-32-7", "ViscosityLiquids", 298.15, 0.002529, "10.1021/je050444g", 0.03),  # propylene carbonate
    ("108-32-7", "VolumeLiquids", 298.15, 1199.58, "10.1021/acs.jced.6b00021", 0.003),
    ("100-61-8", "HeatCapacityLiquids", 303.15, 210.92, "10.1021/acs.jced.8b01095", 0.01),  # N-methylaniline
]


@pytest.mark.parametrize("cas, name, T, value, doi, tolerance", MEASUREMENTS)
def test_measured_value_is_reproduced(cas, name, T, value, doi, tolerance):
    constants, props = pure(cas)
    target = getattr(props, name)[0]
    assert target.method == MEASURED
    found = target.T_dependent_property(T)
    if name == "VolumeLiquids":
        found = constants.MWs[0] / 1000 / found
    assert found == pytest.approx(value, rel=tolerance), doi


def test_vapour_pressures_rise_to_the_critical_point():
    for cas in VAPOR_PRESSURES:
        constants, props = pure(cas)
        target, Tc = props.VaporPressures[0], constants.Tcs[0]
        assert target.method == MEASURED
        P = [target.T_dependent_property(T) for T in (0.7 * Tc, 0.8 * Tc, 0.9 * Tc, 0.999 * Tc)]
        assert P == sorted(P) and P[-1] == pytest.approx(constants.Pcs[0], rel=0.15), cas


def test_ratio_follows_the_fit_and_stays_outside_the_measured_temperatures():
    cas = "102-71-6"  # triethanolamine: its estimated viscosity was too low by a factor of 6
    T_min, T_max, *a = RATIOS["ViscosityLiquids"][cas][0]
    new, old = pure(cas)[1].ViscosityLiquids[0], pure(cas, measured=False)[1].ViscosityLiquids[0]
    for T in (T_min - 5, T_min, 0.5 * (T_min + T_max), T_max, T_max + 60):
        x = (min(max(T, T_min), T_max) - T_min) / 100
        expected = math.exp(sum(c * x**n for n, c in enumerate(a)))
        assert new.T_dependent_property(T) / old.T_dependent_property(T) == pytest.approx(expected, rel=1e-6)


def test_every_fit_is_smooth_and_positive():
    for name, fits in RATIOS.items():
        for cas, ((T_min, T_max, *a), articles) in fits.items():
            assert T_min <= T_max and 1 <= len(a) <= 3 and articles and max(articles) < len(ARTICLES)
            assert a[0] == a[0] and T_max < 700, (name, cas)


def test_overview_names_the_article_and_the_measured_range():
    r = properties({"components": [{"id": "x", "name": "dmac", "cas": "127-19-5"}]}, {"component": "x", "property": "liquid_viscosity"})
    row = next(p for p in r["properties"] if p["property"] == "liquid_viscosity")
    T_min, T_max = RATIOS["ViscosityLiquids"]["127-19-5"][0][:2]
    assert row["kind"] == "data" and row["source"].startswith("NIST ThermoML, doi:10.") and "more" in row["source"]
    assert (row["T_min"], row["T_max"]) == (T_min, T_max)
    assert next(p for p in r["properties"] if p["property"] == "vapor_pressure")["source"].startswith("NIST ThermoML")


def test_document_equation_comes_before_the_measurements():
    entry = {"property": "liquid_viscosity", "equation": "DIPPR100", "coefficients": [0.001], "T_min": 280, "T_max": 360}
    _, props = property_data([Component(id="x", name="x", cas="127-19-5", correlations=[entry])])
    assert props.ViscosityLiquids[0].T_dependent_property(300) == pytest.approx(0.001)
