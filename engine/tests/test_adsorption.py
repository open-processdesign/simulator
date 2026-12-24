"""Adsorption of mixtures and cyclic beds (T453 to T455, T670 to T672).

Measured mixtures: Gasem and Robinson, "Sequestering Carbon Dioxide in Coalbeds", DOE report DE-FC26-98FT40426 (2001), tables 12, 13 and 18:
dry Filtrasorb 400 at 113 °F; the pure-gas constants of their loading ratio correlation θ = B p^0.87/(1 + B p^0.87) are the only input here."""

import json
import math
import random

import numpy as np
import pytest

from opd_engine.calc.adsorption import Isotherms, bed, breakthrough_time
from opd_engine.runtime import simulate, tool_json
from opd_engine.separation import breakthrough_curve
from test_units_t09 import one_unit, q, st

PSI = 6894.757
A = np.array
R = 8.314462618
F400 = {"co2": (9.4592, 1.4338e-2), "ch4": (6.0162, 0.9674e-2), "n2": (5.0946, 0.4439e-2)}  # mmol/g, 1/psia^0.87
# (psia, CH4 in the gas, CH4 and the other gas adsorbed [mmol/g]): the first row and the row nearest 400 psia of every feed
METHANE_NITROGEN = [(94.8, 0.6492, 1.6109, 0.2328), (400.1, 0.7025, 3.2965, 0.3735), (108.8, 0.3700, 1.1627, 0.5017), (391.9, 0.4235, 2.3696, 0.8343),
                    (111.5, 0.2036, 0.7384, 0.7431), (413.2, 0.2397, 1.6214, 1.3498), (109.6, 0.0937, 0.3275, 0.9269), (401.8, 0.1063, 0.7645, 1.8412)]
METHANE_CO2 = [(111.7, 0.8792, 1.9678, 0.5634), (407.3, 0.8839, 3.2287, 1.0825), (99.2, 0.7593, 1.5115, 1.1776), (401.2, 0.7664, 2.4218, 2.3304),
               (98.3, 0.5964, 1.0798, 1.9212), (398.6, 0.6025, 1.5937, 3.6716), (98.9, 0.3906, 0.5741, 2.9012), (398.9, 0.3657, 0.7580, 5.1822)]


def langmuir(capacity, affinity, rule="extended", n=None, q2=None, b2=None):
    zero = np.zeros(len(capacity))
    return Isotherms(A(capacity, float), A(affinity, float), np.ones(len(capacity)) if n is None else A(n, float), zero if q2 is None else A(q2, float), zero if b2 is None else A(b2, float), rule)


def carbon(other, rule):
    return langmuir(*zip(*[(F400[c][0], F400[c][1] ** (1 / 0.87) / PSI) for c in ("ch4", other)]), rule=rule, n=[0.87, 0.87])


# ---- equilibrium


@pytest.mark.parametrize(("other", "data", "total", "largest"), [("n2", METHANE_NITROGEN, 0.08, 0.20), ("co2", METHANE_CO2, 0.03, 0.11)])
def test_measured_mixtures_from_pure_gases(other, data, total, largest):
    iso = carbon(other, "iast")
    for P, y, first, second in data:
        load = iso.loading(A([y, 1 - y]) * P * PSI)
        assert load.sum() == pytest.approx(first + second, rel=total)
        assert load.max() == pytest.approx(max(first, second), rel=largest)


def test_ideal_solution_beats_extended_langmuir_on_the_minor_component():
    errors = {rule: np.mean([abs(carbon("co2", rule).loading(A([y, 1 - y]) * P * PSI)[0] / first - 1) for P, y, first, _ in METHANE_CO2]) for rule in ("iast", "extended")}
    assert errors["iast"] < 0.07 < 0.15 < errors["extended"]


def test_ideal_solution_against_its_definition():
    """Equal spreading pressure by numerical integration of the pure isotherms, for dual-site and Sips isotherms."""
    from scipy.integrate import quad

    rng = random.Random(0)
    for _ in range(25):
        iso = langmuir([rng.uniform(0.5, 6) for _ in range(3)], [10 ** rng.uniform(-7, -3) for _ in range(3)], "iast", [rng.uniform(0.6, 1.2) for _ in range(3)], [rng.uniform(0.1, 3) for _ in range(3)], [10 ** rng.uniform(-8, -4) for _ in range(3)])
        p = A([10 ** rng.uniform(3, 6) for _ in range(3)])
        load, spread = (v[0] for v in iso._iast(p[None]))
        P0 = p / (load / load.sum())
        for i in range(3):
            pure = lambda u: iso.pure(np.full(3, math.exp(u)))[0][i]  # noqa: E731, B023 — ∫ q dln p
            assert quad(pure, math.log(P0[i]) - 60, math.log(P0[i]), limit=300)[0] == pytest.approx(spread, rel=1e-5)
        assert 1 / load.sum() == pytest.approx(sum(x / iso.pure(P0)[0][i] for i, x in enumerate(load / load.sum())), rel=1e-9)


def test_rules_agree_where_they_must():
    rng = random.Random(1)
    for _ in range(20):
        same, b, p = rng.uniform(1, 6), [10 ** rng.uniform(-7, -4) for _ in range(3)], A([10 ** rng.uniform(3, 6) for _ in range(3)])
        # equal capacities: both are the same equation; Henry's region: no competition
        assert langmuir([same] * 3, b, "iast").loading(p) == pytest.approx(langmuir([same] * 3, b).loading(p), rel=1e-9)
        other = langmuir([1, 3, 6], b, "iast")
        assert other.loading(p * 1e-9) == pytest.approx(other.q1 * other.b1 * p * 1e-9, rel=1e-5)
        assert other.loading(A([p[0], 0, 0]))[0] == pytest.approx(other.pure(p)[0][0], rel=1e-9)
        assert other.loading(p)[::-1] == pytest.approx(langmuir([6, 3, 1], b[::-1], "iast").loading(p[::-1]), rel=1e-9)


def test_heat_of_adsorption_is_that_of_the_isotherm():
    # Clausius–Clapeyron at constant loading: ΔH = R T² ∂ln p/∂T
    iso, heat = langmuir([3.0], [1e-5]), A([25000.0])
    at = lambda T: 1 / (iso.at(T, 300, heat).b1[0])  # noqa: E731 — pressure at half loading
    assert R * 310**2 * math.log(at(310.01) / at(309.99)) / 0.02 == pytest.approx(25000, rel=1e-6)


# ---- fixed bed


def test_trace_component_is_the_single_component_tool():
    """0.1 % in an inert gas: the second-order solution along characteristics of `separation.py`; the front of the cells is a little wider."""
    capacity, b, rate, P, T, mass, flow, y = 4.0, 1e-3, 0.02, 1e5, 300, 100.0, 5.0, 1e-3
    iso = langmuir([capacity, 0], [b, 0])
    q0 = iso.loading(A([y, 1 - y]) * P)[0]
    stoichiometric = mass * q0 / (flow * y)
    units = 40.0
    run = bed(iso, A([units / stoichiometric, 0]), A([y, 1 - y]) * flow, P, T, mass, 1e-6, 1.8 * stoichiometric, gas=A([0, 1.0]), cells=400, steps=1000)
    tau, X = breakthrough_curve(units, 1 / (1 + b * y * P), 1.8 * units)
    for limit in (0.1, 0.5, 0.9):
        exact = float(np.interp(limit, X, tau)) / units * stoichiometric
        assert breakthrough_time(run, 0, limit, y) == pytest.approx(exact, rel=0.02)
    assert rate and run.y[-1, 0] == pytest.approx(y, rel=1e-3)


def test_fronts_of_two_components():
    """Fast uptake: the amounts behind a constant-pattern front follow from balances alone. The weak component leaves in a plateau above its feed."""
    iso, P, T, mass, voids = langmuir([3, 3, 0], [1e-4, 1e-5, 0]), 1e5, 300, 100.0, 0.05
    flow = A([0.5, 1.0, 8.5])
    run = bed(iso, A([1.0, 1.0, 0]), flow, P, T, mass, voids, 3500, gas=A([0, 0, 1.0]), cells=300, steps=700)
    y = flow / flow.sum()
    assert run.y[-1] == pytest.approx(y, rel=1e-3)
    assert run.loading[0] == pytest.approx(iso.loading(y * P), rel=1e-3)
    # what stayed in the bed, from the outlet and from the bed
    stayed = run.entered[-1] - run.left[-1]
    assert stayed[:2] == pytest.approx(mass * iso.loading(y * P)[:2] + voids * P / (R * T) * y[:2], rel=2e-3)
    assert run.y[:, 1].max() > 1.05 * y[1]
    assert breakthrough_time(run, 1, 0.5, y[1]) < 0.4 * breakthrough_time(run, 0, 0.5, y[0])
    # plateau y2* and front speeds: component 1 is absent ahead of its front (coherence, Langmuir with a velocity that changes)
    plateau = run.y[int(np.argmax(run.y[:, 1])), :]
    ahead, behind = iso.loading(plateau * P), iso.loading(y * P)
    N_behind = flow.sum()
    # balances over the front of component 1 with its time per kg s: N_b y_b − N_a y_a = s⁻¹ (q_b − q_a), three equations, two unknowns
    held = voids * P / (R * T) / mass
    speed = N_behind * y[0] / (behind[0] + held * y[0])
    N_ahead = N_behind - speed * (behind.sum() - ahead.sum())
    assert N_ahead * plateau[1] == pytest.approx(N_behind * y[1] - speed * (behind[1] - ahead[1] + held * (y[1] - plateau[1])), rel=0.01)


def test_finer_cells_converge():
    iso, flow = langmuir([3, 2, 0], [1e-4, 1e-5, 0], "iast"), A([0.1, 0.3, 0.6]) * 10
    times = [breakthrough_time(bed(iso, A([0.05, 0.05, 0]), flow, 1e5, 300, 100, 0.06, 300, gas=A([0, 0, 1.0]), cells=n, steps=2 * n), 0, 0.5, 0.1) for n in (40, 80, 160)]
    assert abs(times[2] - times[1]) < 0.7 * abs(times[1] - times[0]) + 1e-3
    assert times[2] == pytest.approx(times[1], rel=0.01)


# ---- calculator


def request(**change):
    rows = [{"name": "CH4", "fraction": 0.4, "capacity": 6.0162, "affinity": 0.9674e-2 ** (1 / 0.87) / PSI, "sips_exponent": 0.87, "rate": 0.1},
            {"name": "N2", "fraction": 0.4, "capacity": 5.0946, "affinity": 0.4439e-2 ** (1 / 0.87) / PSI, "sips_exponent": 0.87, "rate": 0.1}]
    return {"components": rows, "temperature": 318.15, "pressure": 1e6, **change}


def ask(body):
    return json.loads(tool_json("adsorption_mixture", "null", json.dumps(body)))


def test_calculator_gives_the_loadings_and_the_curve():
    answer = ask(request(with_bed=True, molar_flow=10, adsorbent_mass=1000))
    assert answer["ok"], answer["issues"]
    load = carbon("n2", "iast").loading(A([4e5, 4e5]))
    rows = answer["tables"]["equilibrium"]["rows"]
    assert [r[1] for r in rows] == pytest.approx(list(load), rel=1e-9)
    assert rows[0][5] == pytest.approx(load[0] / load[1], rel=1e-9) and rows[1][5] == 1
    assert [r[3] for r in rows] == pytest.approx(list(carbon("n2", "extended").loading(A([4e5, 4e5]))), rel=1e-9)
    curve = {c["label"]: c["values"] for k, c in answer["columns"].items() if k != "time"}
    assert set(curve) == {"CH4", "N2"} and max(curve["N2"]) > 1.05 and curve["CH4"][-1] == pytest.approx(1, abs=0.01)
    bed_rows = answer["tables"]["breakthrough_times"]["rows"]
    assert bed_rows[0][1] == pytest.approx(1000 * load[0] / 4)
    assert bed_rows[1][2] < bed_rows[0][2] < bed_rows[0][1] * 1.02
    short = ask(request(with_bed=True, molar_flow=10, adsorbent_mass=1000, end_time=20))
    assert "adsorption_no_breakthrough" in {i["code"] for i in short["issues"]}


def test_calculator_problems():
    rows = request()["components"]
    cases = [(request(components=[]), "adsorption_components"), (request(components=[rows[0], rows[0]]), "adsorption_names"), (request(components=[{**rows[0], "fraction": 0.7}, rows[1]]), "adsorption_fractions"),
             (request(components=[{**rows[0], "capacity": 0}]), "adsorption_nothing"), (request(pressure=-1), "out_of_range"), (request(rule="x"), "invalid_option"), (request(components=[{**rows[0], "z": 1}]), "invalid_option"),
             (request(with_bed=True, adsorbent_mass=1), "missing_spec"), (request(components=[{k: v for k, v in rows[0].items() if k != "rate"}], with_bed=True, molar_flow=1, adsorbent_mass=1), "missing_spec")]
    for body, code in cases:
        assert code in {i["code"] for i in ask(body)["issues"]}, code
    assert "adsorption_capacities" in {i["code"] for i in ask(request(rule="extended"))["issues"]}
    full = [{**rows[0], "fraction": 0.5}, {**rows[1], "fraction": 0.5}]
    assert "adsorption_without_inert" in {i["code"] for i in ask(request(components=full, with_bed=True, molar_flow=10, adsorbent_mass=1000))["issues"]}


# ---- beds on the flowsheet

GASES = [{"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9"}, {"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}]
MATERIAL = {"key_component": "co2", "adsorption_capacity": {"co2": 4.0, "n2": 2.0}, "adsorption_affinity": {"co2": 1e-4, "n2": 1e-6}, "adsorption_heat": {"co2": 36000, "n2": 18000}, "uptake_rate": {"co2": 0.05, "n2": 0.2}}


def hot(options=None, purge=40, fraction=0.05, flow=10, **specs):
    base = {"adsorbent_mass": q(2000, "kg"), "outlet_limit": q(0.02, "1"), "regeneration_temperature": q(450, "K"), "adsorbent_heat_capacity": q(950, "J/kg/K")}
    if "adsorption_time" in specs:
        base.pop("outlet_limit")
    return one_unit({"id": "U", "type": "adsorption_beds", "specs": {**base, **specs}, "options": {**MATERIAL, **(options or {})}}, GASES,
                    {"in": st(300, 2e5, flow, {"co2": fraction, "n2": 1 - fraction}), **({"regeneration_in": st(300, 1.2e5, purge, {"co2": 0, "n2": 1})} if purge else {})}, ["treated", "regeneration_out"])


def swing(options=None, purge=0, **specs):
    base = {"adsorbent_mass": q(2000, "kg"), "adsorption_time": q(300, "s"), "regeneration_pressure": q(1e4, "Pa")}
    if "outlet_limit" in specs:
        base.pop("adsorption_time")
    return one_unit({"id": "U", "type": "adsorption_beds", "specs": {**base, **specs}, "options": {**MATERIAL, "regeneration": "pressure", **(options or {})}}, GASES,
                    {"in": st(300, 6e5, 50, {"co2": 0.15, "n2": 0.85}), **({"regeneration_in": st(300, 1e5, purge, {"co2": 0, "n2": 1})} if purge else {})}, ["treated", "regeneration_out"])


EXAMPLES = {"adsorption_beds": hot}


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    balance = results["balance"]["units"]["U"]
    assert abs(balance["mass_error"]["value"]) < 1e-9 and abs(balance["energy_error"]["value"]) < 1e-6
    flow = lambda s: {c: s["molar_flow"]["value"] * z for c, z in s["mole_fractions"].items()}  # noqa: E731
    return {k: v["value"] for k, v in results["units"]["U"].items()}, {s["from"]["port"]: (flow(results["streams"][s["id"]]), results["streams"][s["id"]]) for s in doc["streams"] if s["from"]["unit"] == "U"}, {i["code"] for i in result["issues"]}


def test_temperature_swing_by_hand():
    values, out, _ = solved(hot())
    iso = lambda p, T: 4 * 1e-4 * math.exp(36000 / R * (1 / T - 1 / 300)) * p  # noqa: E731
    b_n2 = 1e-6 * 1.9e5
    assert values["saturation_loading"] == pytest.approx(iso(1e4, 300) / (1 + 1 + b_n2), rel=1e-6)
    assert values["residual_loading"] < 1e-12  # pure nitrogen purge
    # nearly all CO2 of an adsorption time stays: t = capacity in use over the feed of CO2
    fed = 0.5
    assert values["working_capacity"] * 2000 / values["adsorption_time"] == pytest.approx(fed * values["key_removal"], rel=0.01)
    assert out["treated"][0]["co2"] + out["regeneration_out"][0]["co2"] == pytest.approx(fed, rel=1e-9)
    # heat: adsorbent from 300 to 450 K, desorption of CO2 and of the nitrogen it holds
    least = 2000 * 950 * 150 + values["working_capacity"] * 2000 * 36000
    assert least < values["bed_heat"] < 1.15 * least
    gas_heat = 29.2 * 150  # J/mol of nitrogen
    assert values["least_regeneration_flow"] == pytest.approx(values["bed_heat"] / (0.5 * values["adsorption_time"] * gas_heat), rel=0.02)
    assert values["regeneration_heat"] == pytest.approx(40 * gas_heat * 0.5, rel=0.01)
    assert values["heat_use"] == pytest.approx(values["least_regeneration_flow"] / 40)


def test_a_longer_bed_and_more_beds():
    one, *_ = solved(hot())
    two, *_ = solved(hot(adsorbent_mass=q(4000, "kg"), purge=80, flow=20))
    assert two["adsorption_time"] == pytest.approx(one["adsorption_time"], rel=1e-6) and two["bed_use"] == pytest.approx(one["bed_use"], rel=1e-6)
    split, *_ = solved(hot(beds=q(2, "1"), regenerating_beds=q(2, "1"), flow=20, purge=80))
    assert split["adsorption_time"] == pytest.approx(one["adsorption_time"], rel=1e-6) and split["duty"] == pytest.approx(2 * one["duty"], rel=1e-6)
    longer, *_ = solved(hot(adsorbent_mass=q(4000, "kg"), purge=40))
    assert longer["bed_use"] > one["bed_use"]  # the unused length is the same


def test_wet_or_loaded_regeneration_gas_leaves_more_behind():
    doc = hot(outlet_limit=q(0.3, "1"))
    doc["streams"][1]["state"]["mole_fractions"] = {"co2": 0.01, "n2": 0.99}
    values, *_ = solved(doc)
    # cooling with the same gas brings the bed to equilibrium with it at 300 K
    assert values["residual_loading"] == pytest.approx(4 * 0.12 / (1 + 0.12 + 1e-6 * 0.99 * 1.2e5), rel=1e-6)
    assert values["working_capacity"] < solved(hot())[0]["working_capacity"]


def test_pressure_swing_closes_and_needs_its_own_gas():
    values, out, _ = solved(swing())
    treated, waste = out["treated"][0], out["regeneration_out"][0]
    # without a purge the bed keeps what is in equilibrium with the gas that leaves
    y = waste["co2"] / sum(waste.values())
    assert values["residual_loading"] == pytest.approx(4 * 1e-4 * y * 1e4 / (1 + 1e-4 * y * 1e4 + 1e-6 * (1 - y) * 1e4), rel=1e-4)
    assert treated["co2"] + waste["co2"] == pytest.approx(7.5) and treated["n2"] + waste["n2"] == pytest.approx(42.5)
    purged, clean, _ = solved(swing(purge=3))
    assert purged["residual_loading"] < 1e-12 and clean["treated"][0]["co2"] < treated["co2"]
    deeper, *_ = solved(swing(regeneration_pressure=q(5e3, "Pa")))
    assert deeper["working_capacity"] > values["working_capacity"]
    ideal, *_ = solved(swing({"mixture_rule": "ideal"}))
    assert ideal["saturation_loading"] == pytest.approx(langmuir([4, 2], [1e-4, 1e-6], "iast").loading(A([0.9e5, 5.1e5]))[0], rel=1e-9)


def test_bed_size_figures():
    values, *_ = solved(hot(bed_diameter=q(1.5, "m"), bulk_density=q(700, "kg/m3")))
    assert values["bed_volume"] == pytest.approx(2000 / 700)
    assert values["bed_length"] == pytest.approx(2000 / 700 / (math.pi / 4 * 2.25))
    assert values["superficial_velocity"] == pytest.approx(10 * R * 300 / 2e5 / (math.pi / 4 * 2.25))


def test_beds_warn_and_refuse():
    assert "adsorber_warm" in solved(hot(fraction=0.12, purge=80))[2]
    assert "adsorber_swing" in solved(swing(adsorbent_heat_capacity=q(950, "J/kg/K")))[2]
    zero = {"adsorption_capacity": {"co2": 0, "n2": 0}}
    cases = [(hot(purge=6), "adsorber_heat_short"), (hot(purge=0), "adsorber_no_purge"), (hot(regeneration_temperature=q(299, "K")), "adsorber_temperature"), (swing(regeneration_pressure=q(7e5, "Pa")), "adsorber_pressure"),
             (hot(zero), "adsorption_nothing"), (hot({"uptake_rate": {"co2": 0.05}}), "adsorber_rate"), (hot({"key_component": "x"}), "choose_component"), (hot({"adsorption_affinity": {"co2": -1}}), "out_of_range"),
             (hot({"adsorption_capacity": {"n2": 2}}), "adsorber_key"), (hot({"uptake_rate": {"co2": 1e-6, "n2": 1e-6}}), "adsorber_no_product")]
    dirty = hot()
    dirty["streams"][1]["state"]["mole_fractions"] = {"co2": 0.5, "n2": 0.5}
    for doc, code in [*cases, (dirty, "adsorber_no_capacity")]:
        assert code in {i["code"] for i in simulate(doc)["issues"]}, (code, simulate(doc)["issues"])
