"""Distillation campaign: columns and shortcut methods against sums, limits and published columns (T676 to T712, T718, T719, T731 to T733)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.mccabe import construct
from opd_engine.runtime import simulate
from test_distillation_column import column_doc as bubble_point_column
from test_unit_models import FULL, rate_based_column, solved, stage_column
from test_units_t09 import BT, one_unit, q, st

VALIDATION = Path(__file__).resolve().parents[2] / "validation"
PARAFFINS = [{"id": i, "name": i, "cas": c} for i, c in (("c1", "74-82-8"), ("c2", "74-84-0"), ("c3", "74-98-6"), ("nc4", "106-97-8"), ("nc5", "109-66-0"), ("c6", "110-54-3"))]
SIX = dict(zip([c["id"] for c in PARAFFINS], (0.26, 0.09, 0.25, 0.17, 0.11, 0.12)))


def n(x):
    return q(x, "1")


def profile(result, name):
    return result["document"]["results"]["profiles"]["U"]["series"][name]["values"]


def older(doc):
    """Results of a document with the column of the bubble-point method."""
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]["results"]


def flows(state):
    return {i: state["molar_flow"]["value"] * x for i, x in state["mole_fractions"].items()}


def case_document(name):
    return json.loads((VALIDATION / f"{name}.case.json").read_text(encoding="utf-8"))["document"]


# ---- Fenske, Underwood, Gilliland


def shortcut(feed, comps, keys, recoveries, factor=1.3, package="PR", pressure=101325.0, **specs):
    return one_unit({"id": "U", "type": "shortcut_column", "options": {"light_key": keys[0], "heavy_key": keys[1]}, "specs": {
        "lk_recovery": n(recoveries[0]), "hk_recovery": n(recoveries[1]), "reflux_ratio_factor": n(factor), "pressure": q(pressure, "Pa"), **specs}}, comps, {"in": feed}, ["distillate", "bottoms"], package)


BTX = [*BT, {"id": "xylene", "name": "p-Xylene", "cas": "106-42-3"}]
LIGHT = {"nc4": 0.25, "nc5": 0.35, "c6": 0.4}
CASES = {"aromatics": (BTX, {"benzene": 0.4, "toluene": 0.35, "xylene": 0.25}, ("benzene", "toluene"), (0.99, 0.97), 101325.0),
         "aromatics, heavier split": (BTX, {"benzene": 0.2, "toluene": 0.5, "xylene": 0.3}, ("toluene", "xylene"), (0.95, 0.98), 3e5),
         "paraffins": (PARAFFINS[3:], LIGHT, ("nc4", "nc5"), (0.98, 0.99), 5e5)}


def relative(comps, z, heavy, pressure):
    """α of the components from the K-values of a separate flash of half the feed."""
    _, out, _ = solved(one_unit({"id": "U", "type": "flash", "specs": {"vapor_fraction": n(0.5), "pressure": q(pressure, "Pa")}}, comps, {"in": st(None, pressure, 1.0, z, 0.0)}, ["vapor", "liquid"]))
    K = {i: out["vapor"]["mole_fractions"][i] / out["liquid"]["mole_fractions"][i] for i in z}
    return {i: k / K[heavy] for i, k in K.items()}


@pytest.mark.parametrize("name", CASES)
def test_fenske_and_the_split_of_the_other_components(name):
    comps, z, (lk, hk), (r_lk, r_hk), P = CASES[name]
    values, out, _ = solved(shortcut(st(None, P, 100, z, 0.0), comps, (lk, hk), (r_lk, r_hk), pressure=P))
    alpha = relative(comps, z, hk, P)
    top, bottom = flows(out["distillate"]), flows(out["bottoms"])
    stages = math.log(top[lk] / bottom[lk] * bottom[hk] / top[hk]) / math.log(alpha[lk])
    assert values["minimum_stages"] == pytest.approx(stages, rel=1e-6)
    for i in z:  # d/b = α^N_min (d/b of the heavy key)
        assert top[i] / bottom[i] == pytest.approx(alpha[i] ** stages * top[hk] / bottom[hk], rel=1e-4)
        assert top[i] + bottom[i] == pytest.approx(100 * z[i], rel=1e-9)
    assert (top[lk] / (100 * z[lk]), bottom[hk] / (100 * z[hk])) == pytest.approx((r_lk, r_hk), rel=1e-9)


@pytest.mark.parametrize("vapor", [0.0, 0.4, 1.0])
@pytest.mark.parametrize("name", CASES)
def test_underwood_and_gilliland(name, vapor):
    """Both of Underwood's equations and Molokanov's form of Gilliland's chart, solved here by bisection."""
    comps, z, (lk, hk), recoveries, P = CASES[name]
    values, out, _ = solved(shortcut(st(None, P, 100, z, vapor), comps, (lk, hk), recoveries, pressure=P, factor=1.5))
    alpha, lo, hi = relative(comps, z, hk, P), 1 + 1e-10, None
    hi = alpha[lk] - 1e-10
    for _ in range(200):
        theta = 0.5 * (lo + hi)
        rest = sum(alpha[i] * z[i] / (alpha[i] - theta) for i in z) - vapor
        lo, hi = (theta, hi) if rest < 0 else (lo, theta)
    least = sum(alpha[i] * x / (alpha[i] - theta) for i, x in out["distillate"]["mole_fractions"].items()) - 1
    # 1 − q comes from enthalpies in the unit and is the vapour fraction here: they agree for boiling and saturated feeds
    assert values["minimum_reflux_ratio"] == pytest.approx(least, rel=1e-4 if vapor in (0.0, 1.0) else 0.03)
    X = (values["reflux_ratio"] - values["minimum_reflux_ratio"]) / (values["reflux_ratio"] + 1)
    Y = 1 - math.exp((1 + 54.4 * X) / (11 + 117.2 * X) * (X - 1) / math.sqrt(X))
    assert (values["stages"] - values["minimum_stages"]) / (values["stages"] + 1) == pytest.approx(Y, rel=1e-9)
    assert values["reflux_ratio"] == pytest.approx(1.5 * values["minimum_reflux_ratio"], rel=1e-9)


def test_gilliland_between_minimum_reflux_and_total_reflux():
    comps, z, keys, recoveries, P = CASES["aromatics"]
    found = [solved(shortcut(st(None, P, 100, z, 0.0), comps, keys, recoveries, factor=f))[0] for f in (1.02, 1.2, 1.5, 3, 30, 1000)]
    stages = [v["stages"] for v in found]
    assert stages == sorted(stages, reverse=True)
    assert stages[-1] == pytest.approx(found[-1]["minimum_stages"], rel=0.02)
    assert stages[0] > 2.5 * found[0]["minimum_stages"]


def test_shortcut_design_reaches_its_split_in_the_rigorous_column():
    """The design of the shortcut method, solved stage by stage: the keys come out within 2 % of the feed of each."""
    comps, z, (lk, hk), recoveries, P = CASES["paraffins"]
    values, out, _ = solved(shortcut(st(None, P, 100, z, 0.0), comps, (lk, hk), recoveries, pressure=P))
    N = round(values["stages"])
    _, rigorous, _ = solved(stage_column(FULL, comps, {"in": st(None, P, 100, z, 0.0)}, number_of_stages=n(N), feed_stage=n(round(values["feed_stage"])),
                                         reflux_ratio=n(values["reflux_ratio"]), top_rate=q(out["distillate"]["molar_flow"]["value"], "mol/s")))
    for i in (lk, hk):
        assert flows(rigorous["top"])[i] == pytest.approx(flows(out["distillate"])[i], abs=2.0)


def test_shortcut_duties_close_the_balance_and_scale():
    comps, z, keys, recoveries, P = CASES["aromatics"]
    small, large = (solved(shortcut(st(330, P, F, z), comps, keys, recoveries)) for F in (10, 20))
    assert large[0]["reboiler_duty"] == pytest.approx(2 * small[0]["reboiler_duty"], rel=1e-9)
    assert large[0]["stages"] == pytest.approx(small[0]["stages"], rel=1e-9)
    values, out, result = small
    feed = next(s for k, s in result["document"]["results"]["streams"].items() if k.startswith("IN"))
    products = sum(s["enthalpy_flow"]["value"] for s in out.values())
    assert values["condenser_duty"] + values["reboiler_duty"] == pytest.approx(products - feed["enthalpy_flow"]["value"], rel=1e-9)


@pytest.mark.parametrize("keys,recoveries", [(("toluene", "benzene"), (0.99, 0.99)), (("benzene", "toluene"), (0.3, 0.3))])
def test_shortcut_refuses_keys_that_cannot_be_split_so(keys, recoveries):
    comps, z, _, _, P = CASES["aromatics"]
    result = simulate(shortcut(st(None, P, 100, z, 0.0), comps, keys, recoveries))
    assert not result["converged"] and any(i["code"] in ("keys_not_volatile", "column_rmin_invalid") for i in result["issues"])


# ---- McCabe and Thiele


@pytest.mark.parametrize("alpha,xD,xB", [(1.5, 0.95, 0.05), (2.5, 0.99, 0.02), (6.0, 0.98, 0.01)])
def test_total_reflux_needs_the_stages_of_fenske(alpha, xD, xB):
    found = construct(lambda x: alpha * x / (1 + (alpha - 1) * x), xD, xB, 0.5, 1.0, 1e7)
    assert found["steps"][1] == pytest.approx(math.log(xD / (1 - xD) * (1 - xB) / xB) / math.log(alpha), abs=0.15)  # the part of the last step is linear


def test_minimum_reflux_falls_with_the_vapour_share_of_the_feed():
    least = [construct(lambda x: 2.5 * x / (1 + 1.5 * x), 0.95, 0.05, 0.45, quality, 5.0)["minimum_reflux"] for quality in (1.3, 1.0, 0.5, 0.0)]
    assert least == sorted(least)  # hotter feeds need more reflux
    # saturated liquid: R_min = (x_D/z − α(1 − x_D)/(1 − z))/(α − 1)
    assert least[1] == pytest.approx((0.95 / 0.45 - 2.5 * 0.05 / 0.55) / 1.5, rel=1e-6)


# ---- the rigorous column


def balances(doc, feeds):
    """Component and energy balance of the whole column from its streams."""
    values, out, result = solved(doc)
    streams = result["document"]["results"]["streams"]
    entering = [s for k, s in streams.items() if k.startswith("IN")]
    assert len(entering) == feeds
    for i in out["top"]["mole_fractions"] if "top" in out else out["distillate"]["mole_fractions"]:
        assert sum(flows(s)[i] for s in out.values()) == pytest.approx(sum(flows(s)[i] for s in entering), rel=1e-6, abs=1e-6)
    heat = sum(values.get(k, 0.0) for k in ("condenser_duty", "reboiler_duty", "duty"))
    given = sum(s["enthalpy_flow"]["value"] for s in entering)
    assert sum(s["enthalpy_flow"]["value"] for s in out.values()) - given == pytest.approx(heat, abs=1e-5 * abs(given) + 1e-5 * abs(values.get("reboiler_duty", 0)))
    return values, out, result


@pytest.mark.parametrize("case", ["depropanizer-24-stages", "butane-splitter-74-trays", "oil-absorber-232psia", "oil-absorber-400psia"])
def test_stages_of_the_published_columns_are_in_equilibrium(case):
    """The K-values of five stages from a separate flash of the liquid; the balances of the whole column from its streams."""
    doc = case_document(case)
    _, _, result = balances(doc, sum(u["type"] == "feed" for u in doc["units"]))
    ids = [c["id"] for c in doc["components"]]
    N = len(profile(result, "temperature"))
    for j in sorted({1, N // 4, N // 2, 3 * N // 4, N - 2}):
        x, y = ({i: max(profile(result, f"{p}_{i}")[j], 1e-12) for i in ids} for p in "xy")
        x = {i: a / sum(x.values()) for i, a in x.items()}
        boiling = one_unit({"id": "U", "type": "flash", "specs": {"vapor_fraction": n(1e-6), "pressure": q(profile(result, "pressure")[j], "Pa")}}, doc["components"],
                           {"in": st(300, profile(result, "pressure")[j], 1.0, x)}, ["vapor", "liquid"], doc["thermo"]["package"])
        _, out, _ = solved(boiling)
        assert out["vapor"]["temperature"]["value"] == pytest.approx(profile(result, "temperature")[j], abs=0.01)
        assert out["vapor"]["mole_fractions"] == pytest.approx(y, abs=1e-4)


def test_total_reflux_of_the_rigorous_column_gives_fenske():
    """α of benzene and toluene from the ends of the column; the condenser is total, so 11 stages with the reboiler."""
    doc = stage_column(FULL, BT, {"in": st(365, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5})}, number_of_stages=n(12), feed_stage=n(6), reflux_ratio=n(5000), top_rate=q(50, "mol/s"))
    _, out, result = solved(doc)
    top, bottom = (out[k]["mole_fractions"]["benzene"] for k in ("top", "bottom"))
    logs = [math.log(y / (1 - y) * (1 - x) / x) for y, x in zip(profile(result, "y_benzene")[1:], profile(result, "x_benzene")[1:])]
    assert math.log(top / (1 - top) * (1 - bottom) / bottom) == pytest.approx(sum(logs), rel=2e-3)


def test_liquid_reflux_and_vapour_distillate_of_a_partial_condenser_are_in_equilibrium():
    doc = case_document("depropanizer-24-stages")
    values, out, result = solved(doc)
    x = {i: profile(result, f"x_{i}")[0] for i in SIX}
    _, drum, _ = solved(one_unit({"id": "U", "type": "flash", "specs": {"temperature": q(values["top_temperature"], "K"), "pressure": q(values["pressure"], "Pa")}}, PARAFFINS,
                                 {"in": st(300, 2e6, 1.0, {i: 0.5 * (x[i] + out["top"]["mole_fractions"][i]) for i in SIX})}, ["vapor", "liquid"], "SRK"))
    assert drum["vapor"]["mole_fractions"] == pytest.approx(out["top"]["mole_fractions"], abs=1e-4)
    assert drum["liquid"]["mole_fractions"] == pytest.approx(x, abs=1e-4)


def test_a_partial_condenser_is_one_more_stage():
    """The same products from a total condenser with one stage more, for nearly constant flows."""
    feed = {"in": st(365, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5})}
    size = dict(reflux_ratio=n(2), top_rate=q(50, "mol/s"))
    purity = {}
    for kind, N, f in (("total", 15, 8), ("partial", 14, 7), ("partial", 15, 8)):
        purity[kind, N] = solved(stage_column({**FULL, "condenser": kind}, BT, feed, number_of_stages=n(N), feed_stage=n(f), **size))[1]["top"]["mole_fractions"]["benzene"]
    assert purity["partial", 14] == pytest.approx(purity["total", 15], abs=0.002)
    assert purity["partial", 15] > purity["total", 15]


def test_two_feeds_on_their_stages_beat_the_mixed_feed():
    rich, lean = {"benzene": 0.8, "toluene": 0.2}, {"benzene": 0.2, "toluene": 0.8}
    size = dict(number_of_stages=n(16), reflux_ratio=n(1.5), top_rate=q(50, "mol/s"))
    both = stage_column(FULL, BT, {"in": st(None, 1.2e5, 50, rich, 0.0), "in2": st(None, 1.2e5, 50, lean, 0.0)}, feed_stage=n(5), feed_stage_in2=n(10), **size)
    mixed = stage_column(FULL, BT, {"in": st(None, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5}, 0.0)}, feed_stage=n(8), **size)
    split, single = balances(both, 2)[1], balances(mixed, 1)[1]
    assert split["top"]["mole_fractions"]["benzene"] > single["top"]["mole_fractions"]["benzene"] + 0.005


def test_equal_feeds_on_one_stage_are_one_feed():
    half = st(365, 1.2e5, 50, {"benzene": 0.5, "toluene": 0.5})
    size = dict(number_of_stages=n(20), reflux_ratio=n(2), top_rate=q(50, "mol/s"))
    two = solved(stage_column(FULL, BT, {"in": half, "in2": half}, feed_stage=n(10), feed_stage_in2=n(10), **size))
    one = solved(stage_column())
    assert two[0]["reboiler_duty"] == pytest.approx(one[0]["reboiler_duty"], rel=1e-8)
    assert two[1]["top"]["mole_fractions"] == pytest.approx(one[1]["top"]["mole_fractions"], abs=1e-8)


def test_impossible_products_and_specifications_say_why():
    base = dict(number_of_stages=n(20), feed_stage=n(10))
    for specs, codes in ((dict(reflux_ratio=n(2), top_rate=q(120, "mol/s")), {"stage_column_rate"}), (dict(reflux_ratio=n(2)), {"stage_column_specs"}),
                         (dict(top_rate=q(50, "mol/s"), bottom_rate=q(50, "mol/s")), {"stage_column_specs"})):
        result = simulate(stage_column(**base, **specs))
        assert not result["converged"] and codes & {i["code"] for i in result["issues"]}, specs
    dry = simulate(stage_column(**base, reboiler_duty=q(1e4, "W"), reflux_ratio=n(2)))
    assert not dry["converged"]


# ---- side draws, pumparound, targets and thermosiphon of the older column unit


def drawn(port, stage, rate, **column):
    doc = bubble_point_column(**column)
    doc["units"][1]["specs"] |= {f"{port}_stage": n(stage), f"{port}_rate": q(rate, "mol/s")}
    doc["units"].append({"id": "SIDE", "type": "product"})
    doc["streams"].append({"id": "SIDE1", "from": {"unit": "T-1", "port": port}, "to": {"unit": "SIDE", "port": "in"}})
    return doc


@pytest.mark.parametrize("port,stage,rate", [("liquid_side_draw", 4, 10), ("liquid_side_draw", 15, 20), ("vapor_side_draw", 7, 8), ("vapor_side_draw", 18, 15)])
def test_side_draws_leave_with_the_composition_of_their_stage(port, stage, rate):
    results = older(drawn(port, stage, rate))
    streams, series = results["streams"], results["profiles"]["T-1"]["series"]
    phase = "x" if port.startswith("liquid") else "y"
    assert streams["SIDE1"]["mole_fractions"]["benzene"] == pytest.approx(series[f"{phase}_benzene"]["values"][stage - 1], abs=1e-6)
    assert streams["SIDE1"]["temperature"]["value"] == pytest.approx(series["temperature"]["values"][stage - 1], abs=1e-6)
    assert sum(flows(streams[k])["benzene"] for k in ("S2", "S3", "SIDE1")) == pytest.approx(40, abs=5e-5)  # the solver stops at 1e-7 of the flows
    heat = sum(results["units"]["T-1"][k]["value"] for k in ("condenser_duty", "reboiler_duty"))
    leaving = sum(streams[k]["enthalpy_flow"]["value"] for k in ("S2", "S3", "SIDE1"))
    assert leaving - streams["S1"]["enthalpy_flow"]["value"] == pytest.approx(heat, rel=1e-6)


def test_a_vanishing_side_draw_changes_nothing():
    plain, tiny = older(bubble_point_column()), older(drawn("liquid_side_draw", 6, 1e-4))
    assert tiny["units"]["T-1"]["reboiler_duty"]["value"] == pytest.approx(plain["units"]["T-1"]["reboiler_duty"]["value"], rel=1e-5)
    assert tiny["streams"]["S2"]["mole_fractions"]["benzene"] == pytest.approx(plain["streams"]["S2"]["mole_fractions"]["benzene"], abs=1e-5)


def pumparound(rate, duty, draw=12, back=8):
    doc = bubble_point_column()
    doc["units"][1]["specs"] |= {"liquid_side_draw_stage": n(draw), "liquid_side_draw_rate": q(rate, "mol/s"), "feed_stage_in2": n(back)}
    doc["units"].append({"id": "COOL", "type": "heater", "specs": {"duty": q(-duty, "W")}})
    doc["streams"] += [{"id": "DRAW", "from": {"unit": "T-1", "port": "liquid_side_draw"}, "to": {"unit": "COOL", "port": "in"}},
                       {"id": "RETURN", "from": {"unit": "COOL", "port": "out"}, "to": {"unit": "T-1", "port": "in2"}}]
    return older(doc)


@pytest.mark.parametrize("rate,duty,draw,back", [(20, 1e5, 12, 8), (30, 2.5e5, 7, 3), (15, 5e4, 16, 13)])
def test_a_pumparound_takes_its_duty_from_the_column(rate, duty, draw, back):
    """The whole balance with the cooler; the reboiler gives what the pumparound takes, because reflux and distillate are fixed and the
    condenser sees nearly the same vapour."""
    plain, results = older(bubble_point_column()), pumparound(rate, duty, draw, back)
    heat = lambda r: sum(r["units"]["T-1"][k]["value"] for k in ("condenser_duty", "reboiler_duty"))  # noqa: E731
    products = lambda r: sum(r["streams"][k]["enthalpy_flow"]["value"] for k in ("S2", "S3"))  # noqa: E731
    assert products(results) - results["streams"]["S1"]["enthalpy_flow"]["value"] == pytest.approx(heat(results) - duty, abs=1e-3 * duty)
    more = results["units"]["T-1"]["reboiler_duty"]["value"] - plain["units"]["T-1"]["reboiler_duty"]["value"]
    assert more == pytest.approx(duty, rel=0.05)


def target(metric, product, component, fraction, low, high):
    doc = bubble_point_column(options={"column_target_metric": metric, "column_target_product": product, "column_target_component": component})
    specs = doc["units"][1]["specs"]
    specs.pop("reflux_ratio" if metric == "purity" else "distillate_rate")
    name, unit = ("target_reflux", "1") if metric == "purity" else ("target_distillate", "mol/s")
    specs |= {"column_target_fraction": n(fraction), f"{name}_min": q(low, unit), f"{name}_max": q(high, unit)}
    return doc


@pytest.mark.parametrize("product,component,fractions", [("distillate", "benzene", (0.95, 0.97, 0.985)), ("bottoms", "toluene", (0.95, 0.97, 0.985))])
def test_purer_products_need_more_reflux(product, component, fractions):
    found = []
    for fraction in fractions:
        results = older(target("purity", product, component, fraction, 0.8, 12))
        found.append(results["units"]["T-1"]["reflux_ratio"]["value"])
        assert results["streams"]["S2" if product == "distillate" else "S3"]["mole_fractions"][component] == pytest.approx(fraction, abs=2e-6)
        again = older(bubble_point_column(R=found[-1]))  # the found reflux, given
        assert again["units"]["T-1"]["reboiler_duty"]["value"] == pytest.approx(results["units"]["T-1"]["reboiler_duty"]["value"], rel=1e-6)
    assert found == sorted(found)


@pytest.mark.parametrize("product,component,fractions", [("distillate", "benzene", (0.9, 0.95, 0.985)), ("bottoms", "toluene", (0.985, 0.95, 0.9))])
def test_recovery_sets_the_distillate(product, component, fractions):
    found = []
    for fraction in fractions:
        results = older(target("recovery", product, component, fraction, 25, 60))
        found.append(results["units"]["T-1"]["distillate_rate"]["value"])
        fed = {"benzene": 40, "toluene": 60}[component]
        assert flows(results["streams"]["S2" if product == "distillate" else "S3"])[component] == pytest.approx(fraction * fed, abs=2e-4)
    assert found == sorted(found)


@pytest.mark.parametrize("metric,fraction,low,high", [("purity", 0.99999999, 0.8, 12), ("recovery", 0.99999, 25, 38)])
def test_targets_out_of_reach_say_so(metric, fraction, low, high):
    result = simulate(target(metric, "distillate", "benzene", fraction, low, high))
    assert not result["converged"] and "column_target_unreachable" in {i["code"] for i in result["issues"]}


@pytest.mark.parametrize("fraction,reflux", [(0.1, 2.4), (0.35, 1.8), (0.8, 4.0)])
def test_circulation_of_a_thermosiphon_carries_the_boilup(fraction, reflux):
    doc = bubble_point_column(R=reflux, options={"reboiler_type": "thermosiphon"})
    doc["units"][1]["specs"]["reboiler_vapor_fraction"] = n(fraction)
    results = older(doc)
    unit, bottoms = results["units"]["T-1"], results["streams"]["S3"]["molar_flow"]["value"]
    liquid = results["profiles"]["T-1"]["series"]["liquid_flow"]["values"][-2]
    assert unit["boilup_rate"]["value"] == pytest.approx(liquid - bottoms, rel=1e-6)
    assert unit["reboiler_circulation_rate"]["value"] == pytest.approx((liquid - bottoms) / fraction, rel=1e-6)


# ---- absorbers and strippers


def test_absorbed_share_grows_with_stages_oil_pressure_and_cold():
    doc = case_document("oil-absorber-232psia")

    def absorbed(**change):
        d = json.loads(json.dumps(doc))
        unit = next(u for u in d["units"] if u["id"] == "U")
        for name, value in change.items():
            if name == "oil":
                d["streams"][1]["state"]["molar_flow"]["value"] *= value
            elif name == "warmer":
                for s in d["streams"][:2]:
                    s["state"]["temperature"]["value"] += value
            elif name == "pressure":
                for s in d["streams"][:2]:
                    s["state"]["pressure"]["value"] *= value
            else:
                unit["specs"][name] = n(value)
        out = solved(d)[1]["top"]
        gas = d["streams"][0]["state"]
        return 1 - flows(out)["c3"] / (gas["molar_flow"]["value"] * gas["mole_fractions"]["c3"])

    base = absorbed()
    assert absorbed(oil=1.3) > base + 0.03 and absorbed(pressure=1.3) > base + 0.03
    assert absorbed(warmer=15) < base - 0.02
    assert absorbed(number_of_stages=2, feed_stage=2) < base


@pytest.mark.parametrize("stages,steam", [(3, 1.5), (6, 1.2), (10, 2.0)])
def test_dilute_stripper_follows_kremser(stages, steam):
    """Traces of n-pentane stripped from hexadecane by nitrogen at a fixed temperature: S = K V/L is constant and
    the share left is (S − 1)/(S^(N+1) − 1)."""
    comps = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "nc5", "name": "n-Pentane", "cas": "109-66-0"}, {"id": "oil", "name": "n-Hexadecane", "cas": "544-76-3"}]
    T, P, L = 400.0, 2e5, 50.0
    _, one, _ = solved(one_unit({"id": "U", "type": "flash", "specs": {"temperature": q(T, "K"), "pressure": q(P, "Pa")}}, comps, {"in": st(T, P, 1, {"n2": 0.5, "nc5": 1e-6, "oil": 0.499999})}, ["vapor", "liquid"]))
    K = one["vapor"]["mole_fractions"]["nc5"] / one["liquid"]["mole_fractions"]["nc5"]
    V = steam * L / K
    # gas and oil are saturated with each other on entering, so that the flows stay constant
    gas, oil = one["vapor"]["mole_fractions"], one["liquid"]["mole_fractions"]
    gas = {"n2": gas["n2"], "nc5": 0.0, "oil": 1 - gas["n2"]}
    liquid = {"n2": oil["n2"], "nc5": 1e-6, "oil": 1 - oil["n2"] - 1e-6}
    _, out, result = solved(stage_column({}, comps, {"in": st(T, P, V, gas), "in2": st(T, P, L, liquid)}, number_of_stages=n(stages), feed_stage=n(stages), feed_stage_in2=n(1), temperature=q(T, "K")))
    S = K * profile(result, "vapor_flow")[stages // 2] / profile(result, "liquid_flow")[stages // 2]
    left = flows(out["bottom"])["nc5"] / (L * 1e-6)
    assert left == pytest.approx((S - 1) / (S ** (stages + 1) - 1), rel=0.01)


def test_murphree_efficiency_holds_on_every_stage():
    """(y_j − y_j+1)/(y*_j − y_j+1) from the profile, with y* from the relative volatility of the reboiler and a separate flash."""
    _, _, result = solved(stage_column(FULL, BT, None, number_of_stages=n(24), feed_stage=n(12), reflux_ratio=n(2.5), top_rate=q(50, "mol/s"), murphree_efficiency=n(0.7)))
    x, y = profile(result, "x_benzene"), profile(result, "y_benzene")
    for j in (2, 6, 16, 21):
        _, out, _ = solved(one_unit({"id": "U", "type": "flash", "specs": {"vapor_fraction": n(1e-6), "pressure": q(1.2e5, "Pa")}}, BT, {"in": st(365, 1.2e5, 1, {"benzene": x[j], "toluene": 1 - x[j]})}, ["vapor", "liquid"]))
        assert (y[j] - y[j + 1]) / (out["vapor"]["mole_fractions"]["benzene"] - y[j + 1]) == pytest.approx(0.7, abs=0.02)


# ---- published columns


def test_butane_splitter_agrees_with_another_simulator():
    """ChemSep with Peng and Robinson's equation, 74 ideal trays (tutorial on efficiencies): mass % of the products and tray
    temperatures. The plant itself is the case `butane-splitter-74-trays` of the Validation Center."""
    _, out, result = solved(case_document("butane-splitter-74-trays"))
    top, bottom = (out[k]["mass_fractions"] for k in ("top", "bottom"))
    assert 100 * top["ic4"] == pytest.approx(93.67, abs=0.3) and 100 * top["nc4"] == pytest.approx(0.73, abs=0.2)
    assert 100 * bottom["nc4"] == pytest.approx(97.89, abs=0.2) and 100 * bottom["ic4"] == pytest.approx(0.53, abs=0.1)
    T = profile(result, "temperature")
    assert [T[k] - 273.15 for k in (9, 65, 74)] == pytest.approx([48.6, 62.5, 63.1], abs=0.7)


def test_feed_of_the_depropanizer_against_another_simulator():
    """CHEMCAD with SRK, Gómez Siurana and Font-Escamilla (2021), tables 3 and 4: dew point, vapour share and K-values at 357.1 K."""
    P = 21.7e5

    def flash(**specs):
        return solved(one_unit({"id": "U", "type": "flash", "specs": {**specs, "pressure": q(P, "Pa")}}, PARAFFINS, {"in": st(330, P, 1, SIX)}, ["vapor", "liquid"], "SRK"))

    values, out, _ = flash(temperature=q(357.1, "K"))
    assert values["vapor_fraction"] == pytest.approx(0.66, abs=0.015)
    K = [out["vapor"]["mole_fractions"][i] / out["liquid"]["mole_fractions"][i] for i in SIX]
    assert K == pytest.approx([8.610, 2.976, 1.351, 0.613, 0.287, 0.137], rel=0.06)
    assert flash(vapor_fraction=n(0.999999))[0]["temperature"] == pytest.approx(389.7, abs=1.0)
    # The bubble point lies 4.6 K below the published 217.3 K: at −56 °C it hangs on the dissolved methane.
    assert flash(vapor_fraction=n(1e-6))[0]["temperature"] == pytest.approx(217.3, abs=5.0)


def hetp(pressure, diameter, factor, share=None, surface="gauze", height=3.0, slices=10):
    """HETP of a sheet packing (250 m²/m³, 45°) for cyclohexane and n-heptane near total reflux: a feed of 1 % of the vapour
    between two equal beds. The ideal stages between the ends are stepped off with separate flashes."""
    comps = [{"id": "a", "name": "Cyclohexane", "cas": "110-82-7"}, {"id": "b", "name": "n-Heptane", "cas": "142-82-5"}]
    M, T = 0.0922, 365 if pressure > 1e5 else 325
    rho = pressure * M / 8.314 / T
    V = factor / math.sqrt(rho) * math.pi / 4 * diameter**2 * rho / M
    h = 2 * math.sqrt(2) / 250  # height of right-angled corrugations with this area, the base is twice as long
    doc = rate_based_column({**FULL, "internals": "structured", "packing_surface": surface}, comps, {"in": st(None, pressure, V / 100, {"a": 0.5, "b": 0.5}, 0.0)}, number_of_stages=n(2 * slices + 2), feed_stage=n(slices + 1),
                            stage_packing_height=q(height / 2 / slices, "m"), column_diameter=q(diameter, "m"), reflux_ratio=n(199), top_rate=q(V / 200, "mol/s"), pressure=q(pressure, "Pa"),
                            packing_area=q(250, "1/m"), voidage=n(0.98), corrugation_height=q(h, "m"), corrugation_base=q(2 * h, "m"), **({"wetted_share": n(share)} if share else {}))
    _, _, result = solved(doc)
    y = profile(result, "y_a")
    step, count = y[-1], 0.0
    odds = lambda v: math.log(v / (1 - v))  # noqa: E731
    while True:
        _, out, _ = solved(one_unit({"id": "U", "type": "flash", "specs": {"vapor_fraction": n(1e-6), "pressure": q(pressure, "Pa")}}, comps, {"in": st(T, pressure, 1, {"a": step, "b": 1 - step})}, ["vapor", "liquid"]))
        new = out["vapor"]["mole_fractions"]["a"]
        if new >= y[1]:
            return height / (count + (odds(y[1]) - odds(step)) / (odds(new) - odds(step)))
        step, count = new, count + 1


@pytest.mark.parametrize("pressure,diameter,measured,tolerance", [(1.65e5, 1.22, 0.38, 0.15), (1.03e5, 0.43, 0.36, 0.15), (0.33e5, 0.43, 0.36, 0.15), (0.33e5, 1.22, 0.48, 0.30)])
def test_sheet_packing_against_measured_heights(pressure, diameter, measured, tolerance):
    """Mellapak 250.Y (FRI, 1.22 m) and Montz B1-250 (0.43 m) at total reflux and medium loads, table 1 of paper 22 of Distillation &
    Absorption 2006. With the whole surface wetted, as Bravo, Rocha and Fair (1985) assume, the calculated height lies within 15 %;
    Mellapak at 0.33 bar, where the measured height rises, is 20 to 25 % too low."""
    assert hetp(pressure, diameter, 1.75, share=1.0) == pytest.approx(measured, rel=tolerance)


def test_wetted_share_of_gauze_makes_sheet_packings_too_tall():
    """Known difference: without `wetted_share` the equation for gauze is used, and the height of sheet metal comes out 1.6 to 2.1 times too large."""
    assert 1.6 < hetp(1.65e5, 1.22, 1.75) / 0.38 < 2.1


@pytest.mark.parametrize("pressure,diameter,measured,ratio", [(1.65e5, 1.22, 0.38, 1.07), (1.03e5, 0.43, 0.36, 1.18), (0.33e5, 0.43, 0.36, 1.28), (0.33e5, 1.22, 0.48, 0.96)])
def test_steel_sheet_is_near_or_above_the_measured_heights(pressure, diameter, measured, ratio):
    """The same beds with the area of Song, Seibert and Rochelle (2018) for steel sheets (T1291): 4 % lower to 28 % taller than measured."""
    assert hetp(pressure, diameter, 1.75, surface="steel") / measured == pytest.approx(ratio, abs=0.03)


# ---- two liquids on the stages (T395)

AZEOTROPE = [{"id": "w", "name": "Water", "cas": "7732-18-5"}, {"id": "e", "name": "Ethanol", "cas": "64-17-5"}, {"id": "c", "name": "Cyclohexane", "cas": "110-82-7"}]


def dehydration(entrainer, **specs):
    feeds = {"in": st(340, 1.1e5, 50, {"w": 0.12, "e": 0.88, "c": 0.0}), "in2": st(320, 1.1e5, 60, entrainer)}
    return stage_column({"condenser": "none", "reboiler": "kettle"}, AZEOTROPE, feeds, "UNIFAC_DORTMUND", number_of_stages=n(10), feed_stage=n(4), feed_stage_in2=n(1), pressure=q(101325, "Pa"),
                        **(specs or {"bottom_rate": q(35, "mol/s")}))


def test_a_second_liquid_on_the_stages_is_reported():
    """Water and cyclohexane fed to the top split there; ethanol with little cyclohexane does not."""
    wet = simulate(dehydration({"w": 0.25, "e": 0.05, "c": 0.7}))
    warned = [i for i in wet["issues"] if i["code"] == "column_two_liquids"]
    assert wet["converged"] and warned and warned[0]["params"]["first"] == 1
    dry = simulate(dehydration({"w": 0.02, "e": 0.9, "c": 0.08}))
    assert dry["converged"] and "column_two_liquids" not in {i["code"] for i in dry["issues"]}


@pytest.mark.parametrize("butanol,double", [(0.01, False), (0.05, True), (0.3, True), (0.47, True), (0.6, False)])
def test_stability_agrees_with_the_measured_tie_line(butanol, double):
    """1-Butanol and water at 25 °C with the NRTL parameters of the measured tie line, x = 0.0191 and 0.488 (IUPAC–NIST)."""
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.liquid_stability import splits
    from opd_engine.models import load
    from test_multiphase import separation

    fitted = [{"i": i, "j": j, "name": name, "value": value, "source": "regression"} for i, j, name, value in (
        ("butanol", "water", "nrtl_b", -56.13948499), ("water", "butanol", "nrtl_b", 1224.10866077), ("butanol", "water", "nrtl_alpha", 0.3))]
    doc = separation("decanter", "NRTL", {"butanol": 0.25, "water": 0.75}, temperature=298.15, pressure=1e5, binary_parameters=fitted)
    th = _Thermo(load(doc))
    assert splits(th.flasher.liquid, 298.15, 1e5, [butanol if i == "butanol" else 1 - butanol for i in th.ids]) is double
