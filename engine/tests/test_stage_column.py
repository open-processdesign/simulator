"""Equilibrium-stage column by simultaneous correction (T382, T383, T386, T388, T394)."""

import math

import pytest

from opd_engine.runtime import simulate, validate
from test_unit_models import ESTERIFICATION, FULL, METHYL_ACETATE, reactive_column, solved, stage_column
from test_units_t09 import one_unit, q, st

GAS = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "ac", "name": "Acetone", "cas": "67-64-1"}, {"id": "w", "name": "Water", "cas": "7732-18-5"}]
OIL = [{"id": i, "name": i, "cas": c} for i, c in (("c1", "74-82-8"), ("c2", "74-84-0"), ("c3", "74-98-6"), ("c12", "112-40-3"))]


def n(x):
    return q(x, "1")


def profile(result, name):
    return result["document"]["results"]["profiles"]["U"]["series"][name]["values"]


def absorber(stages=10, gas=0.05, package="IDEAL", water=100.0, T=298.0, **specs):
    return stage_column({}, GAS, {"in": st(T, 1.1e5, 50, {"n2": 1 - gas, "ac": gas}), "in2": st(T, 1.1e5, water, {"w": 1})}, package,
                        number_of_stages=n(stages), feed_stage=n(stages), feed_stage_in2=n(1), **specs)


def oil(options=None, liquid=60.0, stages=13, feed=6, **specs):
    return stage_column(options or {}, OIL, {"in": st(313.7, 2.76e6, 100, {"c1": 0.2, "c2": 0.5, "c3": 0.3}), "in2": st(305.4, 2.76e6, liquid, {"c12": 1})}, "PR",
                        number_of_stages=n(stages), feed_stage=n(feed), feed_stage_in2=n(1), **specs)


@pytest.mark.parametrize("options", [FULL, {**FULL, "condenser": "partial"}])
def test_agrees_with_the_bubble_point_method(options):
    """`distillation_column` solves the same equations by another algorithm (Wang and Henke)."""
    doc = stage_column(options)
    values, states, result = solved(doc)
    other = one_unit({"id": "U", "type": "distillation_column", "options": {"condenser_type": options["condenser"]}, "specs": {
        "number_of_stages": n(20), "feed_stage": n(10), "reflux_ratio": n(2), "distillate_rate": q(50, "mol/s")}}, doc["components"],
        {"in": st(365, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5})}, ["distillate", "bottoms"], "PR")
    expected, plain, reference = solved(other)
    assert values["condenser_duty"] == pytest.approx(expected["condenser_duty"], rel=1e-5)
    assert values["reboiler_duty"] == pytest.approx(expected["reboiler_duty"], rel=1e-5)
    assert states["top"]["mole_fractions"]["benzene"] == pytest.approx(plain["distillate"]["mole_fractions"]["benzene"], abs=1e-6)
    for name in ("temperature", "liquid_flow"):
        assert profile(result, name) == pytest.approx(profile(reference, name), rel=1e-5)


def test_every_pair_of_specifications_gives_the_same_column():
    base, states, _ = solved(stage_column())
    size = {"number_of_stages": n(20), "feed_stage": n(10)}
    for specs in ({"boilup_ratio": n(base["boilup_ratio"]), "top_rate": q(50, "mol/s")}, {"reflux_ratio": n(2), "reboiler_duty": q(base["reboiler_duty"], "W")},
                  {"reflux_ratio": n(2), "boilup_ratio": n(base["boilup_ratio"])}, {"reflux_ratio": n(2), "bottom_rate": q(50, "mol/s")}):
        values, again, _ = solved(stage_column(**size, **specs))
        assert values["condenser_duty"] == pytest.approx(base["condenser_duty"], rel=1e-6)
        assert again["bottom"]["mole_fractions"]["benzene"] == pytest.approx(states["bottom"]["mole_fractions"]["benzene"], rel=1e-5)


@pytest.mark.parametrize("efficiency", [1.0, 0.6, 0.3])
def test_dilute_absorber_follows_kremser_and_lewis(efficiency):
    """Exact for straight lines: Kremser with N E_o stages, E_o = ln(1 + E_MV (λ − 1))/ln λ, λ = K V/L (Lewis, 1936;
    Seader, Henley and Roper, ch. 6). The gas is water-saturated on entering, so that the flows are nearly constant."""
    doc = stage_column({}, GAS, {"in": st(298, 1.1e5, 50, {"n2": 0.97119, "ac": 1e-5, "w": 0.0288}), "in2": st(298, 1.1e5, 25, {"w": 1})}, "IDEAL",
                       number_of_stages=n(8), feed_stage=n(8), feed_stage_in2=n(1), temperature=q(298, "K"), murphree_efficiency=n(efficiency))
    _, states, result = solved(doc)
    x, y, L, V = (profile(result, k) for k in ("x_ac", "y_ac", "liquid_flow", "vapor_flow"))
    # K from the vapour pressure that the property package uses for a single flash
    flash, *_ = [solved(one_unit({"id": "U", "type": "flash", "specs": {"temperature": q(298, "K"), "pressure": q(1.1e5, "Pa")}}, GAS,
                                 {"in": st(298, 1.1e5, 1, {"n2": 0.5, "ac": 1e-5, "w": 0.49999})}, ["vapor", "liquid"], "IDEAL"))[1]]
    K = flash["vapor"]["mole_fractions"]["ac"] / flash["liquid"]["mole_fractions"]["ac"]
    lam = K * V[4] / L[4]
    equivalent = 8 * math.log(1 + efficiency * (lam - 1)) / math.log(lam)
    A = 1 / lam
    absorbed = (A ** (equivalent + 1) - A) / (A ** (equivalent + 1) - 1)
    assert 1 - states["top"]["molar_flow"]["value"] * states["top"]["mole_fractions"]["ac"] / 5e-4 == pytest.approx(absorbed, rel=2e-3)
    assert y[3] == pytest.approx(efficiency * K * x[3] + (1 - efficiency) * y[4], rel=1e-6)


def test_absorption_heats_the_liquid_and_lowers_the_recovery():
    def lost(doc):
        values, states, result = solved(doc)
        return states["top"]["molar_flow"]["value"] * states["top"]["mole_fractions"]["ac"], values, result

    adiabatic, values, result = lost(absorber(stages=4, gas=0.15, water=30))
    isothermal, cooled, _ = lost(absorber(stages=4, gas=0.15, water=30, temperature=q(298, "K")))
    assert abs(values["duty"]) < 1e-2 and max(profile(result, "temperature")) > 303
    assert cooled["duty"] < 0 and isothermal < adiabatic
    # the heat that the isothermal stages give off, taken from the adiabatic ones, brings most of the recovery back
    between, *_ = lost(absorber(stages=4, gas=0.15, water=30, stage_heat_loss=q(-cooled["duty"], "W")))
    assert isothermal < between * 3 and between < adiabatic


def test_isothermal_absorber_agrees_with_the_contact_column():
    ours, states, _ = solved(absorber(4, water=30, temperature=q(298, "K"), pressure=q(1.1e5, "Pa")))
    doc = one_unit({"id": "U", "type": "absorber", "specs": {"number_of_stages": n(4), "temperature": q(298, "K")}}, GAS,
                   {"gas_in": st(298, 1.1e5, 50, {"n2": 0.95, "ac": 0.05}), "liquid_in": st(298, 1.1e5, 30, {"w": 1})}, ["vapor", "liquid"], "IDEAL")
    values, plain, _ = solved(doc)
    assert ours["duty"] == pytest.approx(values["duty"], rel=1e-6)
    assert states["top"]["mole_fractions"]["ac"] == pytest.approx(plain["vapor"]["mole_fractions"]["ac"], rel=1e-5)


def test_reboiled_absorber_and_refluxed_stripper():
    plain, gas, _ = solved(oil(feed=13))
    assert "reboiler_duty" not in plain
    reboiled, states, _ = solved(oil({"reboiler": "kettle"}, reboiler_duty=q(1.5e6, "W")))
    # the reboiler drives methane out of the rich oil and little propane with it
    assert states["bottom"]["mole_fractions"]["c1"] < 0.1 * gas["bottom"]["mole_fractions"]["c1"]
    again, same, _ = solved(oil({"reboiler": "kettle"}, top_rate=q(states["top"]["molar_flow"]["value"], "mol/s")))
    assert again["reboiler_duty"] == pytest.approx(1.5e6, rel=1e-5)
    # stripping steam and a condenser: the reflux keeps the water back
    feeds = {"in": st(350, 1.1e5, 100, {"ac": 0.1, "w": 0.9}), "in2": st(376, 1.1e5, 20, {"w": 1.0})}
    specs = {"number_of_stages": n(12), "feed_stage": n(5), "feed_stage_in2": n(12)}
    _, open_top, _ = solved(stage_column({}, GAS[1:], feeds, "UNIFAC", **{**specs, "feed_stage": n(1)}))
    assert "stage_column_dry" in {i["code"] for i in simulate(stage_column({}, GAS[1:], feeds, "UNIFAC", **specs))["issues"]}
    heats = stage_column({"condenser": "partial"}, GAS[1:], feeds, "UNIFAC", reflux_ratio=n(1), **{**specs, "feed_stage": n(1)})
    assert "stage_column_duty_sign" in {i["code"] for i in solved(heats)[2]["issues"]}
    refluxed, closed, _ = solved(stage_column({"condenser": "partial"}, GAS[1:], feeds, "UNIFAC", reflux_ratio=n(1), **specs))
    assert refluxed["condenser_duty"] < 0
    assert closed["top"]["mole_fractions"]["ac"] > 1.3 * open_top["top"]["mole_fractions"]["ac"]


def test_low_efficiency_costs_separation_and_not_balance():
    """T386: products and duties follow the efficiency; the same purity needs more reflux and duty."""
    purity, duty = [], []
    for eta in (1.0, 0.75, 0.5):
        values, states, _ = solved(stage_column(number_of_stages=n(20), feed_stage=n(10), reflux_ratio=n(2), top_rate=q(50, "mol/s"), murphree_efficiency=n(eta)))
        purity.append(states["top"]["mole_fractions"]["benzene"])
        duty.append(values["reboiler_duty"])
    assert purity[0] > purity[1] > purity[2] > 0.9
    assert duty == pytest.approx([duty[0]] * 3, rel=0.02)
    more, better, _ = solved(stage_column(number_of_stages=n(20), feed_stage=n(10), reflux_ratio=n(6), top_rate=q(50, "mol/s"), murphree_efficiency=n(0.5)))
    assert better["top"]["mole_fractions"]["benzene"] > purity[1] and more["reboiler_duty"] > 1.8 * duty[2]


def test_pressure_follows_the_trays():
    """T388: the drop of every tray is that of `hydraulics.py` at the state of that tray."""
    from opd_engine.hydraulics import orifice_coefficient, weir_length

    specs = {"number_of_stages": n(20), "feed_stage": n(10), "reflux_ratio": n(2), "top_rate": q(50, "mol/s"), "column_diameter": q(2.4, "m")}
    values, _, result = solved(stage_column({**FULL, "pressure_profile": "trays"}, **specs))
    P, V, L, T = (profile(result, k) for k in ("pressure", "vapor_flow", "liquid_flow", "temperature"))
    assert P[0] == P[1] == 1.2e5 and all(b > a + 300 for a, b in zip(P[1:], P[2:]))
    assert values["column_pressure_drop"] == pytest.approx(P[-1] - P[0])
    # tray 5 by hand (Sinnott, ch. 11), ideal gas and 800 kg/m³ of liquid
    y, x = profile(result, "y_benzene")[4], profile(result, "x_benzene")[4]
    rho_v = P[4] * (78.11 * y + 92.14 * (1 - y)) / 1000 / 8.314 / T[4]
    area = math.pi / 4 * 2.4**2
    hole_velocity = V[4] * 8.314 * T[4] / P[4] / (0.1 * 0.76 * area)
    crest = 0.750 * (L[4] * (78.11 * x + 92.14 * (1 - x)) / 1000 / 800 / (weir_length(0.12) * 2.4)) ** (2 / 3)
    head = 0.051 * (hole_velocity / orifice_coefficient(0.1)) ** 2 * rho_v / 800 + 0.05 + crest + 12.5 / 800
    assert P[5] - P[4] == pytest.approx(head * 800 * 9.80665, rel=0.03)
    plain, *_ = solved(stage_column())
    assert values["bottom_temperature"] > plain["bottom_temperature"] + 2


def test_pressure_follows_the_packing():
    specs = {"number_of_stages": n(20), "feed_stage": n(10), "reflux_ratio": n(2), "top_rate": q(50, "mol/s"), "packing_area": q(110, "1/m"), "voidage": n(0.95),
             "packing_c1": n(0.05), "packing_c2": n(1), "packing_c3": n(3)}
    wide, *_ = solved(stage_column({**FULL, "pressure_profile": "packing"}, column_diameter=q(2.4, "m"), **specs))
    tall, *_ = solved(stage_column({**FULL, "pressure_profile": "packing"}, column_diameter=q(2.4, "m"), stage_packing_height=q(1.0, "m"), **specs))
    assert tall["column_pressure_drop"] == pytest.approx(2 * wide["column_pressure_drop"], rel=0.02)
    result = simulate(stage_column({**FULL, "pressure_profile": "packing"}, column_diameter=q(1.0, "m"), **specs))
    assert "stage_column_flooded" in {i["code"] for i in result["issues"]}


def test_order_of_components_and_size_do_not_matter():
    base, states, _ = solved(absorber(package="NRTL"))
    doc = absorber(package="NRTL")
    doc["components"].reverse()
    _, turned, _ = solved(doc)
    assert turned["top"]["mole_fractions"]["ac"] == pytest.approx(states["top"]["mole_fractions"]["ac"], rel=1e-6)
    double = absorber(package="NRTL")
    for s in double["streams"]:
        if "molar_flow" in s.get("state", {}):
            s["state"]["molar_flow"]["value"] *= 2
    bigger, same, _ = solved(double)
    assert bigger["bottom_temperature"] == pytest.approx(base["bottom_temperature"], abs=1e-5)
    assert same["top"]["molar_flow"]["value"] == pytest.approx(2 * states["top"]["molar_flow"]["value"])


# ---- reactive distillation (T394)


def test_reaction_vanishes_with_the_holdup():
    values, states, _ = solved(reactive_column(1e-9))
    specs = {"number_of_stages": n(12), "feed_stage": n(3), "feed_stage_in2": n(9), "reflux_ratio": n(2), "top_rate": q(50, "mol/s")}
    plain, same, _ = solved(stage_column(FULL, METHYL_ACETATE, {"in": st(330, 1.1e5, 50, {"hac": 1}), "in2": st(330, 1.1e5, 50, {"meoh": 1})}, "UNIFAC", **specs))
    assert values["conversion"] < 1e-4
    assert values["reboiler_duty"] == pytest.approx(plain["reboiler_duty"], rel=1e-3)
    assert states["top"]["mole_fractions"]["meoh"] == pytest.approx(same["top"]["mole_fractions"]["meoh"], abs=1e-4)


def test_large_holdup_reaches_equilibrium_and_passes_the_closed_vessel():
    values, states, result = solved(reactive_column(100.0))
    for stage in range(2, 9):
        x = {c: profile(result, f"x_{c}")[stage] for c in ("meoh", "hac", "meac", "water")}
        assert x["meac"] * x["water"] / x["meoh"] / x["hac"] == pytest.approx(1e-3 / 2e-4, rel=0.01)
    # an equimolar batch stops at ξ/(1 − ξ) = √5; the column takes the products away
    assert values["conversion"] > 1.2 * math.sqrt(5) / (1 + math.sqrt(5))
    made = values["extent_1"]
    for c, fed in (("meoh", 50), ("hac", 50), ("meac", 0), ("water", 0)):
        left = sum(s["molar_flow"]["value"] * s["mole_fractions"][c] for s in states.values())
        assert left == pytest.approx(fed + made * ESTERIFICATION["stoichiometry"][c], abs=1e-6)


def test_more_holdup_gives_more_conversion():
    found = [solved(reactive_column(h))[0]["conversion"] for h in (1e-5, 1e-4, 1e-3)]
    assert found[0] < found[1] < found[2]


# ---- input


@pytest.mark.parametrize(("doc", "code"), [
    (lambda: stage_column({}), "stage_column_specs"),
    (lambda: stage_column(FULL, number_of_stages=n(20), feed_stage=n(10), top_rate=q(50, "mol/s"), bottom_rate=q(50, "mol/s")), "stage_column_specs"),
    (lambda: stage_column({"reboiler": "kettle"}, number_of_stages=n(20), feed_stage=n(1), reflux_ratio=n(2)), "stage_column_specs"),
    (lambda: stage_column(FULL, number_of_stages=n(20), feed_stage=n(21), reflux_ratio=n(2), top_rate=q(50, "mol/s")), "out_of_range"),
    (lambda: stage_column(FULL, number_of_stages=n(20), reflux_ratio=n(2), top_rate=q(50, "mol/s")), "missing_spec"),
    (lambda: absorber(bottom_temperature=q(300, "K")), "missing_spec"),
    (lambda: stage_column({**FULL, "pressure_profile": "packing"}), "missing_spec"),
    (lambda: reactive_column(first_reactive_stage=n(10)), "out_of_range"),
])
def test_input_checks(doc, code):
    assert code in {i["code"] for i in validate(doc())}


def test_impossible_columns_say_why():
    cases = [(stage_column(FULL, number_of_stages=n(20), feed_stage=n(10), reflux_ratio=n(2), top_rate=q(120, "mol/s")), "stage_column_rate"),
             (oil(liquid=3000.0, feed=13), "stage_column_dry"),
             (reactive_column(reaction={**ESTERIFICATION, "per": "catalyst_mass"}), "missing_spec")]
    for doc, code in cases:
        assert code in {i["code"] for i in simulate(doc)["issues"]}, code
