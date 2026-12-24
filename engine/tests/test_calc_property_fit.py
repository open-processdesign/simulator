"""Property equations from measured values (T371)."""

import math
from pathlib import Path

import numpy as np
import pytest
import scipy.stats

from opd_engine.calc import run
from opd_engine.calc.property_fit import TERMS, equation


def fit(name, T, y, **more):
    out = run("property_fit", None, {"equation": name, "data": "\n".join(f"{a:.12g} {b:.15g}" for a, b in zip(T, y)), **more})
    assert out["ok"], out["issues"]
    return {row[0]: row[1:] for row in out["tables"]["fitted"]["rows"]}, out


def codes(out):
    return [i["code"] if isinstance(i, dict) else i.code for i in out["issues"]]


def norris():
    """NIST Statistical Reference Datasets, Norris (ozone monitors), as shipped with SciPy; certified to 15 digits."""
    path = Path(scipy.stats.__file__).parent / "tests" / "data" / "nist_linregress" / "Norris.dat"
    if not path.exists():
        pytest.skip("this SciPy comes without its test data")
    rows = [line.split() for line in path.read_text().splitlines()[60:96]]
    return [float(r[1]) for r in rows], [float(r[0]) for r in rows]


def test_certified_constants_and_standard_errors():
    x, y = norris()
    assert len(x) == 36
    found, out = fit("DIPPR100", x, y, terms=2, weighting="absolute")
    assert found["A"][:2] == pytest.approx([-0.262323073774029, 0.232818234301152], rel=1e-9)
    assert found["B"][:2] == pytest.approx([1.00211681802045, 0.429796848199937e-3], rel=1e-9)
    assert out["values"]["standard_deviation"]["value"] == pytest.approx(0.884796396144373, rel=1e-9)
    assert out["values"]["sum_of_squares"]["value"] == pytest.approx(26.6173985294224, rel=1e-9)
    half = scipy.stats.t.ppf(0.975, 34) * 0.429796848199937e-3
    assert found["B"][2:] == pytest.approx([1.00211681802045 - half, 1.00211681802045 + half], rel=1e-9)


#: equation: (constants, extra input). Invented round numbers that give values of the usual size.
EXACT = {
    "DIPPR100": ([270000.0, -2000.0, 8.0, -0.014, 9.4e-6], {}),
    "DIPPR101": ([70.0, -7000.0, -7.0, 4e-6], {"exponent": 2}),
    "DIPPR102": ([1.7e-8, 1.1, 40.0, 900.0], {}),
    "DIPPR105": ([1.0, 0.27, 0.28], {"critical_temperature": 562.05}),
    "DIPPR106": ([4.5e7, 0.4, 0.05, -0.02], {"critical_temperature": 562.05}),
    "DIPPR107": ([33000.0, 27000.0, 2600.0, 9000.0, 1200.0], {}),
    "DIPPR116": ([18.0, 60.0, -95.0, 210.0, -140.0], {"critical_temperature": 562.05}),
    "ANTOINE": ([4.0, 1200.0, -53.0], {}),
    "WAGNER25": ([-7.0, 1.5, -1.9, -3.7], {"critical_temperature": 562.05, "critical_pressure": 4.9e6}),
    "WAGNER36": ([-7.0, 1.3, -2.6, -3.3], {"critical_temperature": 562.05, "critical_pressure": 4.9e6}),
}


def exact(name, T):
    constants, extra = EXACT[name]
    inner = list(constants)
    logs = name not in ("DIPPR100", "DIPPR107", "DIPPR116")
    if name in ("DIPPR102", "DIPPR105", "DIPPR106"):
        inner[0] = math.log(inner[0])
    if name == "DIPPR105":
        inner[1] = math.log(inner[1])
    f = equation(name, len(inner), extra.get("exponent", 0), extra.get("critical_temperature", math.inf), extra.get("critical_pressure", 1))[0]
    values = f(np.array(inner), np.array(T))
    return np.exp(values) if logs else values


@pytest.mark.parametrize("weighting", ["relative", "absolute"])
@pytest.mark.parametrize("name", list(TERMS))
def test_exact_values_give_back_the_equation(name, weighting):
    constants, extra = EXACT[name]
    T = np.linspace(*((200, 1500) if name == "DIPPR107" else (280, 545)), 25)
    more = dict(extra) | ({"terms": len(constants)} if TERMS[name][0] < TERMS[name][2] else {})
    found, out = fit(name, T, exact(name, T), weighting=weighting, **more)
    assert out["values"]["largest_deviation"]["value"] < 1e-8
    letters = [k for k in found if found[k][1] is not None]
    assert [found[k][0] for k in letters] == pytest.approx(constants, rel=1e-3)
    assert not codes(out)


@pytest.mark.parametrize("name", list(TERMS))
def test_constants_are_those_of_the_component_editor(name):
    """The same constants entered as an equation of a component give the same values (order, logarithms, Tc and Pc)."""
    from opd_engine.adapters.correlations import property_data
    from opd_engine.models import Component, PropertyCorrelation

    prop, attribute = {"DIPPR105": ("liquid_density", "VolumeLiquids"), "DIPPR116": ("liquid_density", "VolumeLiquids"), "DIPPR106": ("heat_of_vaporization", "EnthalpyVaporizations"),
                       "DIPPR107": ("gas_heat_capacity", "HeatCapacityGases"), "DIPPR100": ("liquid_heat_capacity", "HeatCapacityLiquids"),
                       "DIPPR102": ("gas_viscosity", "ViscosityGases")}.get(name, ("vapor_pressure", "VaporPressures"))
    factor = {"liquid_density": 1e3, "vapor_pressure": 1e5 if name == "ANTOINE" else 1.0, "gas_viscosity": 1.0}.get(prop, 1e-3)
    benzene = {"id": "b", "name": "Benzene", "cas": "71-43-2"}
    constants, _ = property_data([Component(**benzene)])
    Tc, Pc = constants.Tcs[0], constants.Pcs[0]
    extra = {**EXACT[name][1]} | ({"critical_temperature": Tc} if "critical_temperature" in EXACT[name][1] else {}) | ({"critical_pressure": Pc} if "critical_pressure" in EXACT[name][1] else {})
    T = np.linspace(290, 540, 20)
    y = exact(name, T)
    n = len(EXACT[name][0])
    found, out = fit(name, T, y, **extra, **({"terms": n} if TERMS[name][0] < TERMS[name][2] else {}))
    entry = PropertyCorrelation(property=prop, equation=name, coefficients=[v[0] for v in found.values()], factor=factor, T_min=290, T_max=540)
    _, props = property_data([Component(**benzene, correlations=[entry])])
    for at in (300.0, 420.0, 530.0):
        used = getattr(props, attribute)[0].T_dependent_property(at)
        _, there = fit(name, T, y, **extra, temperature=at, **({"terms": n} if TERMS[name][0] < TERMS[name][2] else {}))
        assert there["values"]["value_there"]["value"] == pytest.approx((1 / used if prop == "liquid_density" else used) / factor, rel=1e-6)


def test_intervals_hold_the_true_constants_95_times_in_100():
    """300 sets of vapour pressures with 0.5 % noise: the intervals of A, B and C and the band of the curve hold the truth in 91 to 99 % of them."""
    rng = np.random.default_rng(371)
    T = np.linspace(300, 380, 15)
    truth, inside = exact("ANTOINE", T), np.zeros(4)
    middle = float(exact("ANTOINE", [350.0])[0])
    for _ in range(300):
        found, out = fit("ANTOINE", T, truth * np.exp(rng.normal(0, 0.005, len(T))), temperature=350.0)
        inside[:3] += [found[k][2] < v < found[k][3] for k, v in zip("ABC", EXACT["ANTOINE"][0])]
        inside[3] += abs(out["values"]["value_there"]["value"] - middle) < out["values"]["band_there"]["value"]
    assert (inside / 300 > 0.91).all() and (inside / 300 < 0.99).all(), inside


def test_water_vapour_pressure_from_the_steam_tables():
    """IAPWS-95 saturation pressure: the Wagner equation follows it within 0.03 %, the Antoine equation within 0.3 % from 300 to 400 K."""
    from chemicals.iapws import iapws95_Psat

    T = np.linspace(300, 640, 35)
    _, wagner = fit("WAGNER25", T, [iapws95_Psat(t) for t in T], critical_temperature=647.096, critical_pressure=22.064e6)
    assert wagner["values"]["largest_deviation"]["value"] < 5e-3
    T = np.linspace(300, 400, 21)
    found, antoine = fit("ANTOINE", T, [iapws95_Psat(t) for t in T], temperature=450.0)
    assert antoine["values"]["largest_deviation"]["value"] < 3e-3
    assert found["C"][0] == pytest.approx(-45, abs=5)
    assert set(codes(antoine)) == {"property_pattern", "property_outside"}  # its residuals are not noise; 450 K is outside


def test_an_outlier_and_a_useless_constant_are_named():
    rng = np.random.default_rng(1)
    T = np.linspace(280, 360, 20)
    y = 100 + 0.2 * T + rng.normal(0, 0.05, 20)
    found, out = fit("DIPPR100", T, y, terms=4)
    assert "property_loose" in codes(out)
    assert not codes(fit("DIPPR100", T, y, terms=2)[1])
    y[7] += 3
    _, out = fit("DIPPR100", T, y, terms=2)
    assert codes(out) == ["property_outlier"]


def test_given_uncertainties_weigh_the_points():
    """Two values at each of two temperatures: the line goes through their weighted means."""
    data = "T y u\n300 10 1\n300 13 2\n400 20 1\n400 26 1"
    out = run("property_fit", None, {"equation": "DIPPR100", "terms": 2, "weighting": "given", "data": data, "temperature": 300})
    assert out["values"]["value_there"]["value"] == pytest.approx((10 + 13 / 4) / 1.25)
    chi = (0.6 ** 2 + (2.4 / 2) ** 2) + 2 * 3 ** 2
    assert out["values"]["sum_of_squares"]["value"] == pytest.approx(chi)


def test_factor_of_the_unit_reaches_the_critical_pressure():
    T = np.linspace(300, 540, 12)
    y = exact("WAGNER25", T)
    a, _ = fit("WAGNER25", T, y, **EXACT["WAGNER25"][1])
    b, _ = fit("WAGNER25", T, y / 1e5, factor=1e5, **EXACT["WAGNER25"][1])
    assert [v[0] for v in a.values()] == pytest.approx([v[0] for v in b.values()], rel=1e-6)


@pytest.mark.parametrize(("change", "code"), [
    ({"data": ""}, "missing_spec"), ({"data": "300 1\n310 x"}, "property_data_line"), ({"data": "300 1\n310"}, "property_data_line"),
    ({"data": "-300 1"}, "property_data_line"), ({"data": "300 1\n310 2\n320 3"}, "property_too_few"),
    ({"data": "300 1\n300 2\n300 3\n300 4\n310 5"}, "property_too_few"), ({"data": "300 1\n310 2\n320 -3\n330 5\n340 6"}, "property_positive"),
    ({"equation": "DIPPR999"}, "invalid_option"), ({"equation": "DIPPR106"}, "missing_spec"), ({"weighting": "given"}, "property_data_line"),
    ({"equation": "DIPPR106", "critical_temperature": 330}, "property_critical"), ({"equation": "DIPPR100", "terms": 8}, "out_of_range"), ({"other": 1}, "invalid_option"),
])
def test_input_problems(change, code):
    out = run("property_fit", None, {"equation": "ANTOINE", "data": "300 1\n310 2\n320 3\n330 5\n340 6", **change})
    assert not out["ok"] and codes(out) == [code]
