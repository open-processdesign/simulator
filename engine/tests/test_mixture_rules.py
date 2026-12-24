"""Viscosity, conductivity and surface tension of liquid mixtures with measured pairs (T374-T376)."""

import math

import pytest

from opd_engine.adapters import mixture_rules, transport
from opd_engine.adapters.correlations import property_data
from opd_engine.adapters.mixture_rules import MeasuredMixture
from opd_engine.data.mixture_fits import ARTICLES, PAIRS
from opd_engine.models import Component

WATER, ETHANOL, GLYCEROL, ACETONE, GLYCOL = "7732-18-5", "64-17-5", "56-81-5", "67-64-1", "107-21-1"


def mixture(cas: list[str], x: list[float]):
    constants, props = property_data([Component(id=f"c{k}", name=c, cas=c) for k, c in enumerate(cas)])
    transport.install(constants, props)
    mixture_rules.install(props, cas)
    mass = [a * M for a, M in zip(x, constants.MWs)]
    return props, [m / sum(mass) for m in mass]


# (pair, property, T/K, mole fraction of the first, measured value in SI units, article)
@pytest.mark.parametrize("cas, name, T, x, value, doi, tolerance", [
    ((GLYCEROL, WATER), "ViscosityLiquid", 293.15, 0.5471, 0.12425, "10.1016/j.jct.2018.02.022", 0.05),
    ((GLYCEROL, WATER), "ViscosityLiquid", 308.15, 0.5471, 0.04912, "10.1016/j.jct.2018.02.022", 0.05),
    ((ETHANOL, WATER), "ViscosityLiquid", 283.1, 0.6, 0.00257, "10.1021/je800150h", 0.10),
    ((ETHANOL, WATER), "ViscosityLiquid", 303.15, 0.1499, 0.0018798, "10.1016/j.jct.2018.02.022", 0.05),
    ((ACETONE, WATER), "SurfaceTension", 298.15, 0.7999, 0.02451, "10.1021/je7000182", 0.05),
    ((ACETONE, WATER), "SurfaceTension", 318.15, 0.05, 0.04374, "10.1021/je7000182", 0.10),
    ((GLYCOL, WATER), "ThermalConductivityLiquid", 347.5, 0.75, 0.277, "10.1021/je025610o", 0.05),
    ((GLYCOL, WATER), "ThermalConductivityLiquid", 372.0, 0.25, 0.423, "10.1021/je025610o", 0.05),
])
def test_measured_mixture_is_reproduced(cas, name, T, x, value, doi, tolerance):
    props, ws = mixture(list(cas), [x, 1 - x])
    found = getattr(props, name + "Mixture").mixture_property(T, 101325.0, [x, 1 - x], ws)
    assert found == pytest.approx(value, rel=tolerance), doi


def test_order_of_components_does_not_matter():
    a, wa = mixture([GLYCEROL, WATER, ETHANOL], [0.2, 0.5, 0.3])
    b, wb = mixture([ETHANOL, GLYCEROL, WATER], [0.3, 0.2, 0.5])
    for name in ("ViscosityLiquidMixture", "SurfaceTensionMixture"):
        first = getattr(a, name).mixture_property(300.0, 1e5, [0.2, 0.5, 0.3], wa)
        assert getattr(b, name).mixture_property(300.0, 1e5, [0.3, 0.2, 0.5], wb) == pytest.approx(first, rel=1e-9)


def test_pure_ends_and_absent_components_change_nothing():
    props, _ = mixture([GLYCEROL, WATER], [0.5, 0.5])
    for k, z in enumerate(([1.0, 0.0], [0.0, 1.0])):
        pure = props.ViscosityLiquidMixture.original.mixture_property(300.0, 1e5, z, z)
        assert props.ViscosityLiquidMixture.mixture_property(300.0, 1e5, z, z) == pytest.approx(pure, rel=1e-9)
    two, w2 = mixture([GLYCEROL, WATER], [0.4, 0.6])
    three, w3 = mixture([GLYCEROL, WATER, ETHANOL], [0.4, 0.6, 0.0])
    assert three.ViscosityLiquidMixture.mixture_property(300.0, 1e5, [0.4, 0.6, 0.0], w3) == pytest.approx(
        two.ViscosityLiquidMixture.mixture_property(300.0, 1e5, [0.4, 0.6], w2), rel=1e-9)


def test_term_is_the_printed_equation_and_temperature_stays_in_range():
    (T_min, T_max, a, b, c, t, basis), _ = PAIRS["ViscosityLiquid"][GLYCEROL, WATER]
    props, ws = mixture([GLYCEROL, WATER], [0.3, 0.7])
    w = ws if basis else [0.3, 0.7]
    for T in (T_min - 10, T_max, T_max + 40):
        logs = [math.log(v.TP_dependent_property(T, 1e5) if k == 0 else v.T_dependent_property(T)) for k, v in enumerate(props.ViscosityLiquids)]
        d, tau = w[0] - w[1], (min(max(T, T_min), T_max) - 298.15) / 100
        expected = 0.3 * logs[0] + 0.7 * logs[1] + w[0] * w[1] * (a + b * d + c * d * d + t * tau)
        assert math.log(props.ViscosityLiquidMixture.mixture_property(T, 1e5, [0.3, 0.7], ws)) == pytest.approx(expected, rel=1e-9)


def test_mixtures_without_measured_pairs_keep_their_rule():
    props, _ = mixture(["67-56-1", "7647-14-5"], [0.9, 0.1])  # methanol and sodium chloride
    assert not isinstance(props.ViscosityLiquidMixture, MeasuredMixture)


def test_stream_of_ethanol_and_water_has_the_measured_viscosity():
    from opd_engine.runtime import simulate

    state = {"temperature": {"value": 298.15, "unit": "K"}, "pressure": {"value": 101325, "unit": "Pa"},
             "molar_flow": {"value": 1, "unit": "mol/s"}, "mole_fractions": {"e": 0.1984, "w": 0.8016}}
    run = simulate({"format": "opd-flowsheet", "version": "0.1", "name": "t", "thermo": {"package": "NRTL"},
                    "components": [{"id": "e", "name": "ethanol", "cas": ETHANOL}, {"id": "w", "name": "water", "cas": WATER}],
                    "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
                    "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"}, "state": state}]})
    # 10.1016/j.jct.2018.02.022; logarithmic mixing alone gives 0.93 mPa s (T1272)
    assert run["document"]["results"]["streams"]["S1"]["viscosity"]["value"] == pytest.approx(0.0023706, rel=0.05)


def test_table_is_consistent():
    for fits in PAIRS.values():
        for (i, j), ((T_min, T_max, *_, basis), articles) in fits.items():
            assert i < j and T_min <= T_max and basis in (0, 1) and articles and max(articles) < len(ARTICLES)
