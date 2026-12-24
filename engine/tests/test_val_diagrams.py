"""Phase diagrams, brines, the component splitter and extraction, checked without the code that made them (T637 to T639, T645, T651, T652).

Measured: specific volumes of aqueous NaCl, Rogers and Pitzer, J. Phys. Chem. Ref. Data 11 (1982) 15, table A-4. Everything else is a second
calculation (separate flashes, the critical conditions of Heidemann and Khalil, Kremser's equation) or a law that has to hold.
"""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals.iapws import iapws95_Psat
from test_contact_columns import extractor, q, solve
from test_diagrams import ATM, column, doc
from test_electrolytes import ask, value
from test_splitter_yield import CAS as SPLITTER_CAS
from test_splitter_yield import run as run_splitter
from test_splitter_yield import split

from opd_engine.adapters.reference import _Thermo
from opd_engine.envelope_lines import envelope_lines
from opd_engine.models import Flowsheet
from opd_engine.runtime import diagram


def thermo(package, *names):
    return _Thermo(Flowsheet.model_validate({**doc(package, *names), "format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": []}))


def binary(package, i, j, **state):
    r = diagram(doc(package, i, j), {"type": "txy" if "pressure" in state else "pxy", "i": i, "j": j, **state})
    assert r["ok"], r["issues"]
    return r


# ------------------------------------------------------------------ binary diagrams (T637)


def test_hotter_mixtures_boil_at_a_higher_pressure_and_separate_worse():
    """Propane and pentane: every bubble and dew pressure rises with the temperature, the relative volatility falls."""
    last, volatility = [0.0] * 21, []
    for T in (300.0, 320.0, 340.0):
        r = binary("PR", "propane", "pentane", temperature=T, points=21)
        assert all(b > a for a, b in zip(last, column(r, "bubble")))
        last = column(r, "bubble")
        x, y = column(r, "x")[10], column(r, "y")[10]
        volatility.append(y / (1 - y) * (1 - x) / x)
    assert volatility == sorted(volatility, reverse=True)


@pytest.mark.parametrize("package", ["NRTL", "UNIQUAC", "UNIFAC"])
def test_azeotrope_of_ethanol_and_water_moves_with_the_pressure(package):
    """The heat of vaporization decides the direction (Wrewski): that of water is higher, so under pressure the azeotrope holds more water.
    WILSON goes the other way with its parameters from the database (T1323, docs/VALIDATION.md)."""
    found = [binary(package, "ethanol", "water", pressure=P)["azeotropes"] for P in (0.3 * ATM, ATM, 5 * ATM)]
    x, T = ([a[0][k]["value"] for a in found] for k in ("x", "temperature"))
    assert x == sorted(x, reverse=True) and T == sorted(T)
    # and it is gone where the two pure liquids are far apart in volatility
    assert binary("PR", "propane", "pentane", pressure=5e5)["azeotropes"] == []


def test_a_feed_between_the_curves_splits_into_their_ends():
    """Lever rule with a separate P–T flash inside the lens; propane and butane at 5 bar."""
    r = binary("SRK", "propane", "butane", pressure=5e5, points=21)
    th = thermo("SRK", "propane", "butane")
    for k in (4, 10, 16):
        x, y, T = column(r, "x")[k], column(r, "y")[k], column(r, "bubble")[k]
        for share in (0.2, 0.7):
            z = x + share * (y - x)
            state = th.flash_raw([z, 1 - z], T=T, P=5e5)
            assert state.VF == pytest.approx(share, abs=2e-3)
            assert (state.liquid0.zs[0], state.gas.zs[0]) == pytest.approx((x, y), abs=1e-4)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_diagram_ends_at_the_pure_components(package):
    r = binary(package, "propane", "butane", temperature=310.0, points=11)
    from thermo import PR, SRK

    pure = thermo(package, "propane", "butane").constants
    cubic = {"PR": PR, "SRK": SRK}[package]
    for i, k in ((0, -1), (1, 0)):
        eos = cubic(T=310.0, P=1e5, Tc=pure.Tcs[i], Pc=pure.Pcs[i], omega=pure.omegas[i])
        assert column(r, "bubble")[k] == pytest.approx(eos.Psat(310.0), rel=1e-3)
        assert column(r, "dew")[k] == pytest.approx(column(r, "bubble")[k], rel=1e-6)


def test_both_kinds_of_diagram_hold_the_same_states():
    """The bubble temperature of the T-x-y diagram put into a P-x-y diagram gives the pressure and the vapour back."""
    a = binary("PR", "propane", "pentane", pressure=8e5, points=11)
    for k in (2, 5, 8):
        b = binary("PR", "propane", "pentane", temperature=column(a, "bubble")[k], points=11)
        assert column(b, "bubble")[k] == pytest.approx(8e5, rel=1e-5)
        assert column(b, "y")[k] == pytest.approx(column(a, "y")[k], abs=1e-5)


def test_two_phases_end_where_the_gas_becomes_critical():
    """Methane and pentane at 310 K: the diagram stops, and beyond it a flash finds one phase at every pressure."""
    r = binary("PR", "methane", "pentane", temperature=310.0, points=21)
    x, bubble = column(r, "x"), column(r, "bubble")
    last = max(k for k, p in enumerate(bubble) if p is not None)
    assert 0.5 < x[last] < 1 and all(p is None for p in bubble[last + 1:])
    th = thermo("PR", "methane", "pentane")
    # A little above the highest pressure of the curve nothing splits any more.
    assert all(len(s.phases) == 1
               for z in (0.6, 0.75, 0.9) for s in [th.flash_raw([z, 1 - z], T=310.0, P=1.25 * max(p for p in bubble if p))])


# ------------------------------------------------------------------ envelopes (T638) and quality lines (T639)


@pytest.mark.parametrize(("package", "i", "j"), [("PR", "ethane", "butane"), ("SRK", "methane", "propane"), ("PR", "propane", "pentane")])
@pytest.mark.parametrize("x", [0.3, 0.7])
def test_critical_point_satisfies_the_critical_conditions(package, i, j, x):
    """The point where the traced curves meet against the conditions of Heidemann and Khalil, solved by other code."""
    a = diagram(doc(package, i, j), {"type": "envelope", "mole_fractions": {i: x, j: 1 - x}})["critical"]
    locus = envelope_lines(doc(package, i, j), {"critical_locus": True, "locus_points": 11})["critical_locus"][0]["points"]
    b = locus[round(10 * x)]
    assert b["mole_fraction"] == pytest.approx(x)
    assert a["temperature"]["value"] == pytest.approx(b["temperature"], abs=0.05)  # 0.9 K apart before T1322
    assert a["pressure"]["value"] == pytest.approx(b["pressure"], rel=5e-4)


LEAN = {"methane": 0.9, "ethane": 0.05, "propane": 0.03, "butane": 0.02}


def vapour_share(th, z, T, P):
    state = th.flash_raw(z, T=T, P=P)
    return state.VF if len(state.phases) == 2 else None


def test_retrograde_condensation_between_the_critical_point_and_the_cricondentherm():
    """A dense lean gas forms liquid when the pressure falls and loses it again: separate flashes along one temperature."""
    r = diagram(doc("PR", *LEAN), {"type": "envelope", "mole_fractions": LEAN})
    critical, therm, bar = (r[k] for k in ("critical", "cricondentherm", "cricondenbar"))
    T = 0.5 * (critical["temperature"]["value"] + therm["temperature"]["value"])
    points = [p for t, p in zip(column(r, "temperature"), column(r, "pressure")) if abs(t - T) < 6]
    low, high = min(points), max(points)
    th, z = thermo("PR", *LEAN), list(LEAN.values())
    shares = [vapour_share(th, z, T, P) for P in (0.7 * low, 1.5 * low, math.sqrt(low * high), 0.85 * high, 1.1 * bar["pressure"]["value"])]
    assert shares[0] is None and shares[-1] is None
    assert all(s is not None and 0.9 < s < 1 for s in shares[1:-1])
    assert vapour_share(th, z, therm["temperature"]["value"] + 0.5, therm["pressure"]["value"]) is None
    assert vapour_share(th, z, therm["temperature"]["value"] - 0.5, therm["pressure"]["value"]) is not None


def test_two_phases_end_at_the_cricondenbar():
    r = diagram(doc("PR", *LEAN), {"type": "envelope", "mole_fractions": LEAN})
    T, P = (r["cricondenbar"][k]["value"] for k in ("temperature", "pressure"))
    th, z = thermo("PR", *LEAN), list(LEAN.values())
    assert vapour_share(th, z, T, 0.99 * P) is not None and vapour_share(th, z, T, 1.01 * P) is None


def test_envelope_does_not_depend_on_the_order_or_the_scale_of_the_feed():
    a = diagram(doc("PR", *LEAN), {"type": "envelope", "mole_fractions": LEAN})
    names = list(LEAN)[::-1]
    b = diagram(doc("PR", *names), {"type": "envelope", "mole_fractions": {n: 5 * LEAN[n] for n in names}})
    for key in ("critical", "cricondentherm", "cricondenbar"):
        assert a[key]["temperature"]["value"] == pytest.approx(b[key]["temperature"]["value"], abs=0.05)
        assert a[key]["pressure"]["value"] == pytest.approx(b[key]["pressure"]["value"], rel=1e-3)


def test_first_drop_and_first_bubble_close_the_balance():
    """On the envelope the main phase has the composition of the feed and the K-values of the trace of the other phase add up to one."""
    r = diagram(doc("SRK", "ethane", "butane"), {"type": "envelope", "mole_fractions": {"ethane": 0.6, "butane": 0.4}})
    th, z = thermo("SRK", "ethane", "butane"), [0.6, 0.4]
    for k in range(2, len(column(r, "temperature")), 5):
        T, P, dew = column(r, "temperature")[k], column(r, "pressure")[k], k < r["bubble_from"]
        if P > 3e6:
            continue
        main, other = (th.flasher.gas, th.flasher.liquid) if dew else (th.flasher.liquid, th.flasher.gas)
        phi, w = np.array(main.to(T=T, P=P, zs=z).phis()), np.array(z)
        for _ in range(60):  # successive substitution of the new phase
            w = np.array(z) * phi / np.array(other.to(T=T, P=P, zs=list(w / w.sum())).phis())
        assert w.sum() == pytest.approx(1.0, abs=2e-4)


def quality_lines(package, z, qualities, **more):
    r = envelope_lines(doc(package, *z), {"mole_fractions": z, "qualities": qualities, **more})
    assert r["ok"], r
    return {line["quality"]: line["points"] for line in r["lines"]}


def at(points, key, value, wanted):
    """Linear interpolation on the first crossing."""
    for a, b in zip(points, points[1:]):
        if (a[key] - value) * (b[key] - value) <= 0 and a[key] != b[key]:
            return a[wanted] + (value - a[key]) / (b[key] - a[key]) * (b[wanted] - a[wanted])
    raise AssertionError("no crossing")


def test_quality_lines_are_ordered_in_temperature_and_pressure():
    """More vapour when hotter at one pressure, less when pressed at one temperature."""
    lines = quality_lines("PR", {"ethane": 0.4, "butane": 0.6}, [0, 0.25, 0.5, 0.75, 1])
    T = [at(lines[k], "pressure", 1e6, "temperature") for k in sorted(lines)]
    P = [at(lines[k], "temperature", 330.0, "pressure") for k in sorted(lines)]
    assert T == sorted(T) and P == sorted(P, reverse=True) and len(set(T)) == 5


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_quality_lines_against_flashes(package):
    """Each point flashed at its temperature and pressure gives the vapour share of the line."""
    z = {"ethane": 0.4, "butane": 0.6}
    th = thermo(package, *z)
    for share, points in quality_lines(package, z, [0.25, 0.75]).items():
        for p in points[::4]:
            if p["pressure"] < 4e6:
                state = th.flash_raw([0.4, 0.6], T=p["temperature"], P=p["pressure"])
                assert state.VF == pytest.approx(share, abs=1e-4)
                assert state.gas.zs == pytest.approx(p["vapor"], abs=1e-4)


def test_quality_lines_meet_at_the_critical_point():
    z = {"ethane": 0.4, "butane": 0.6}
    critical = diagram(doc("PR", *z), {"type": "envelope", "mole_fractions": z})["critical"]
    for points in quality_lines("PR", z, [0, 0.3, 0.6, 1]).values():
        assert points[-1]["temperature"] == pytest.approx(critical["temperature"]["value"], abs=0.5)
        assert points[-1]["pressure"] == pytest.approx(critical["pressure"]["value"], rel=0.01)


def test_lines_of_a_nearly_pure_component_fall_on_its_vapour_pressure():
    from thermo import PR

    z = {"ethane": 0.001, "butane": 0.999}
    c = thermo("PR", *z).constants
    lines = quality_lines("PR", z, [0, 0.5, 1])
    for points in lines.values():
        P = at(points, "temperature", 350.0, "pressure")
        eos = PR(T=350.0, P=1e5, Tc=c.Tcs[1], Pc=c.Pcs[1], omega=c.omegas[1])
        assert P == pytest.approx(eos.Psat(350.0), rel=0.01)


def test_a_line_does_not_depend_on_the_others_or_on_their_order():
    z = {"ethane": 0.4, "butane": 0.6}
    alone, many = quality_lines("SRK", z, [0.5])[0.5], quality_lines("SRK", z, [1, 0.5, 0])[0.5]
    assert [p["temperature"] for p in alone] == pytest.approx([p["temperature"] for p in many])


# ------------------------------------------------------------------ brines (T645)

# °C: mol/kg of water: cm³/g at 1 bar
NACL_VOLUME = {0: {0.1: .995732, 0.25: .989259, 0.5: .978889, 1.0: .959525, 2.0: .925426}, 25: {0.1: .998831, 0.25: .992832, 0.5: .983185, 1.0: .965038, 2.0: .932590}}
WATER_MASS, IDEAL = 0.01801528, 8.314462618


@pytest.mark.parametrize("celsius", NACL_VOLUME)
def test_density_of_brine_against_the_steam_table_of_brines(celsius):
    for m, v in NACL_VOLUME[celsius].items():
        assert value(ask("activity", ("NaCl", m), T=celsius + 273.15), "density") == pytest.approx(1000 / v, rel=1e-3)


def test_density_of_brine_falls_with_temperature_and_rises_with_salt():
    warm = [value(ask("activity", ("KCl", 1), T=T), "density") for T in (283.15, 303.15, 333.15, 363.15)]
    salty = [value(ask("activity", ("KCl", m)), "density") for m in (0.01, 0.5, 1, 2, 4)]
    assert warm == sorted(warm, reverse=True) and salty == sorted(salty) and salty[0] == pytest.approx(997.05, abs=1)


@pytest.mark.parametrize(("formula", "ions"), [("NaCl", 2), ("KCl", 2), ("CaCl2", 3), ("Na2SO4", 3)])
def test_dilute_brine_follows_raoult(formula, ions):
    """Freezing point depression ν m φ R Tm² M/ΔHfus, 6009.5 J/mol for ice; boiling point elevation from the slope of the steam table."""
    m = 0.01
    r = ask("activity", (formula, m))
    lift = ions * m * value(r, "osmotic_coefficient") * WATER_MASS  # −ln a_w
    assert 273.15 - value(r, "freezing_point") == pytest.approx(lift * IDEAL * 273.15**2 / 6009.5, rel=0.03)
    T = 373.124
    slope = math.log(iapws95_Psat(T + 0.5) / iapws95_Psat(T - 0.5))
    assert value(r, "boiling_point") - T == pytest.approx(lift / slope, rel=0.12)  # the model finds temperatures to 1e-4 K


@pytest.mark.parametrize("pressure", [2e4, 101325.0, 4e5])
def test_brine_boils_where_its_water_has_the_pressure(pressure):
    """At the boiling point the activity of the water times its vapour pressure (IAPWS-95) is the pressure of the vessel."""
    boiling = value(ask("activity", ("NaCl", 4), pressure=pressure), "boiling_point")
    there = ask("activity", ("NaCl", 4), T=min(boiling, 423.0))
    assert value(there, "water_activity") * iapws95_Psat(boiling) == pytest.approx(pressure, rel=2e-3)
    assert value(there, "vapor_pressure") == pytest.approx(pressure, rel=3e-3) or boiling > 423.0


def test_brine_and_ice_have_one_water_activity_at_the_freezing_point():
    """ln a of ice from its heat of fusion and heat capacity (Kirchhoff), against the brine cooled to the freezing point."""
    T = value(ask("activity", ("NaCl", 2)), "freezing_point")
    fusion, cp, T0 = 6009.5, 37.9, 273.15
    steps = [T + (k + 0.5) * (T0 - T) / 200 for k in range(200)]
    ln_ice = -sum((fusion - cp * (T0 - t)) / (IDEAL * t * t) for t in steps) * (T0 - T) / 200
    assert math.log(value(ask("activity", ("NaCl", 2), T=T), "water_activity")) == pytest.approx(ln_ice, rel=1e-3)


def test_saturated_brine_keeps_its_boiling_point():
    """More salt than dissolves stays solid and changes nothing in the liquid."""
    a, b = (ask("activity", ("NaCl", m), T=373.15) for m in (7.5, 9.0))
    for key in ("boiling_point", "water_activity", "vapor_pressure"):
        assert value(a, key) == pytest.approx(value(b, key), rel=1e-6)


def test_mixed_brine_lies_between_its_salts():
    """The order of the salts and one salt written in two halves make no difference."""
    mixed, swapped = ask("activity", ("NaCl", 1), ("KCl", 1)), ask("activity", ("KCl", 1), ("NaCl", 1))
    halves, whole = ask("activity", ("NaCl", 1), ("NaCl", 1)), ask("activity", ("NaCl", 2))
    for key in ("density", "boiling_point", "freezing_point"):
        assert value(mixed, key) == pytest.approx(value(swapped, key), rel=1e-7)
        assert value(halves, key) == pytest.approx(value(whole, key), rel=1e-7)
        low, high = sorted(value(ask("activity", (f, 2)), key) for f in ("NaCl", "KCl"))
        assert low < value(mixed, key) < high


# ------------------------------------------------------------------ component splitter (T651)


def outlets(out):
    assert out["converged"], out["issues"]
    r = out["document"]["results"]
    return r["streams"]["S_top"], r["streams"]["S_bottom"], r


def test_splitter_with_the_recoveries_of_a_drum_is_the_drum():
    """The recoveries of a separate flash at the same temperature and pressure give its two phases, their enthalpies and the duty."""
    z, T, P = {"ethane": 0.5, "benzene": 0.5}, 300.0, 1e6
    from test_units_t09 import one_unit
    from test_units_t09 import solve as solve_unit

    _solve = lambda d: solve_unit(d)[0]  # noqa: E731

    components = [{"id": c, "name": c, "cas": SPLITTER_CAS[c]} for c in z]
    feed = {"in": {"temperature": q(320.0, "K"), "pressure": q(P, "Pa"), "molar_flow": q(10.0, "mol/s"), "mole_fractions": z}}
    spec = {"temperature": q(T, "K"), "pressure": q(P, "Pa")}
    drum = _solve(one_unit({"id": "U", "type": "flash", "specs": spec}, components, feed, ["vapor", "liquid"]))
    vapor, liquid = drum["streams"]["OUT0"], drum["streams"]["OUT1"]
    recoveries = {c: vapor["molar_flow"]["value"] * vapor["mole_fractions"][c] / 5.0 for c in z}
    assert 0.005 < min(recoveries.values()) < max(recoveries.values()) < 0.98
    same = _solve(one_unit({"id": "U", "type": "component_splitter", "specs": spec, "options": {"recoveries": recoveries}}, components, feed, ["top", "bottom"]))
    for a, b, share in ((vapor, same["streams"]["OUT0"], 1), (liquid, same["streams"]["OUT1"], 0)):
        assert b["molar_flow"]["value"] == pytest.approx(a["molar_flow"]["value"], rel=1e-6)
        assert b["molar_enthalpy"]["value"] == pytest.approx(a["molar_enthalpy"]["value"], abs=1.0)
        assert b["vapor_fraction"]["value"] == pytest.approx(share, abs=1e-5)
    assert same["units"]["U"]["duty"]["value"] == pytest.approx(drum["units"]["U"]["duty"]["value"], rel=1e-4)


@pytest.mark.parametrize("specs", [{"temperature": q(300.0, "K")}, {"temperature": q(420.0, "K")}, {"pressure": q(1e5, "Pa")}, {"pressure_drop": q(5e4, "Pa")}])
def test_recoveries_do_not_depend_on_the_state_of_the_outlets(specs):
    top, bottom, r = outlets(split({"benzene": 0.95, "toluene": 0.02}, **specs))
    assert (top["molar_flow"]["value"], bottom["molar_flow"]["value"]) == pytest.approx((3.92, 6.08))
    for s in (top, bottom):
        assert s["temperature"]["value"] == pytest.approx(specs.get("temperature", q(330.0, "K"))["value"])
        assert s["pressure"]["value"] == pytest.approx(specs["pressure"]["value"] if "pressure" in specs else 2e5 - specs.get("pressure_drop", q(0, "Pa"))["value"])
    assert abs(r["balance"]["overall"]["energy_error"]["value"]) < 1e-9


def test_splitter_heats_with_the_enthalpy_of_its_products():
    """300 to 420 K at 2 bar passes the boiling points: the duty is the enthalpy of the products less that of the feed, both flashed here."""
    _, _, r = outlets(split({"benzene": 1.0, "toluene": 0.0}, temperature=q(420.0, "K")))
    th = thermo("PR", "benzene", "toluene")
    H = lambda z, T: th.flash_raw(z, T=T, P=2e5).H()  # noqa: E731
    expected = 4 * H([1.0, 0.0], 420.0) + 6 * H([0.0, 1.0], 420.0) - 10 * H([0.4, 0.6], 330.0)
    assert r["units"]["U"]["duty"]["value"] == pytest.approx(expected, rel=1e-6)


def test_a_light_mixture_splits_by_recovery():
    """Three components, one of them left out of the list: it leaves at the bottom."""
    z = {"hydrogen": 0.5, "methane": 0.3, "ethane": 0.2}
    top, bottom, r = outlets(run_splitter("component_splitter", ("top", "bottom"), z, 280.0, {"recoveries": {"hydrogen": 0.9, "methane": 0.1}}, {}))
    assert [top["molar_flow"]["value"] * top["mole_fractions"][c] for c in z] == pytest.approx([4.5, 0.3, 0.0], abs=1e-9)
    assert [bottom["molar_flow"]["value"] * bottom["mole_fractions"][c] for c in z] == pytest.approx([0.5, 2.7, 2.0])
    assert abs(r["balance"]["overall"]["mass_error"]["value"]) < 1e-12


def test_full_recovery_empties_the_bottom():
    top, bottom, r = outlets(split({"benzene": 1.0, "toluene": 1.0}))
    assert bottom["molar_flow"]["value"] == 0 and top["molar_flow"]["value"] == pytest.approx(10)
    assert top["mole_fractions"] == pytest.approx({"benzene": 0.4, "toluene": 0.6})
    assert abs(r["balance"]["overall"]["energy_error"]["value"]) < 1e-9


# ------------------------------------------------------------------ extraction column (T652)


def column_of(stages, ethanol=0.05, light=10.0, **state):
    d = extractor(stages, ternary=True)
    d["streams"][0]["state"]["molar_flow"] = q(light, "mol/s")
    d["streams"][1]["state"]["mole_fractions"] = {"water": 1 - ethanol, "ethanol": ethanol}
    if "T" in state:
        d["units"][2]["specs"]["temperature"] = q(state["T"], "K")
        for s in d["streams"][:2]:
            s["state"]["temperature"] = q(state["T"], "K")
    if "P" in state:
        for s in d["streams"][:2]:
            s["state"]["pressure"] = q(state["P"], "Pa")
    return solve(d)["streams"]


def left(streams):
    """Share of the ethanol that stays in the water."""
    flow = lambda s: s["molar_flow"]["value"] * s["mole_fractions"].get("ethanol", 0.0)  # noqa: E731
    return flow(streams["heavy_liquid"]) / (flow(streams["heavy_liquid"]) + flow(streams["light_liquid"]))


def test_traces_follow_kremser():
    """Liquids that are saturated with each other pass at constant flow, so each stage takes the same share of a trace of ethanol.
    One stage gives that share; Kremser's equation then gives what 2 and 4 stages leave."""
    trace = 1e-5

    def saturated(stages):
        d = extractor(stages, ternary=True)
        for s, z in zip(d["streams"][:2], phases):
            s["state"]["mole_fractions"] = z
        return left(solve(d)["streams"])

    mixed = extractor(1, ternary=True)
    mixed["streams"][1]["state"]["mole_fractions"] = {"water": 1.0}
    ends = solve(mixed)["streams"]
    phases = [{c: ends[port]["mole_fractions"][c] for c in ("butanol", "water")} for port in ("light_liquid", "heavy_liquid")]
    phases[1] = {**{c: x * (1 - trace) for c, x in phases[1].items()}, "ethanol": trace}
    E = 1 / saturated(1) - 1
    for n in (2, 4):
        assert saturated(n) == pytest.approx((E - 1) / (E ** (n + 1) - 1), rel=2e-3)


def test_share_of_a_trace_does_not_depend_on_its_amount():
    a, b = (left(column_of(3, ethanol=x)) for x in (1e-5, 1e-4))
    assert a == pytest.approx(b, rel=2e-3)
    assert left(column_of(3, ethanol=0.05)) != pytest.approx(a, rel=2e-3)


def test_more_solvent_and_more_stages_leave_less():
    assert left(column_of(2, light=20.0)) < left(column_of(2, light=10.0))
    stages = [left(column_of(n)) for n in (1, 2, 4)]
    assert stages == sorted(stages, reverse=True)


def test_extraction_changes_with_temperature_and_not_with_pressure():
    """The liquids of an activity model do not know the pressure; the distribution of ethanol changes with temperature."""
    base = left(column_of(2))
    assert left(column_of(2, P=1e6)) == pytest.approx(base, rel=1e-6)
    assert left(column_of(2, T=318.15)) != pytest.approx(base, rel=0.01)


def test_too_much_solute_ends_the_second_liquid():
    """Ethanol makes butanol and water miscible: beyond the plait point the column says that there is one liquid."""
    from opd_engine.adapters.reference import ReferenceAdapter

    d = extractor(2, ternary=True)
    d["streams"][1]["state"]["mole_fractions"] = {"water": 0.6, "ethanol": 0.4}
    result = ReferenceAdapter().simulate(d)
    assert not result.converged and "column_extraction_split" in {i.code for i in result.issues}
