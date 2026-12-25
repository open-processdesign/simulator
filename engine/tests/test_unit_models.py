"""Flowsheet units described as data (D502): the description against the web app, and what every one of them must do."""

import json
import math
from pathlib import Path

import jsonschema
import pytest

from opd_engine.runtime import simulate, validate
from opd_engine.unit_models import MODELS
from test_models import SCHEMA
from test_units_t09 import BT, N2, WATER, one_unit, q, st

ROOT = Path(__file__).resolve().parents[2]
WEB = {m["type"]: m for m in json.loads((Path(__file__).parent / "data" / "unit_models.json").read_text(encoding="utf-8"))}
GLYCEROL = [*WATER, {"id": "glycerol", "name": "Glycerol", "cas": "56-81-5"}]


def texts():
    out = {}
    for name in ("en", "tools"):
        for key, value in json.loads((ROOT / "web" / "locales" / f"{name}.json").read_text(encoding="utf-8")).items():
            if key in ("flowsheet", "issues"):
                for k, v in value.items():
                    out.setdefault(key, {}).setdefault(k, {}).update(v) if isinstance(v, dict) else out.setdefault(key, {}).update({k: v})
    return out


def fired():
    return one_unit({"id": "U", "type": "fired_heater", "specs": {"temperature": q(600, "K")}}, BT, {"in": st(400, 3e5, 50, {"benzene": 0.5, "toluene": 0.5})}, ["out"])


def multistream(**specs):
    return one_unit({"id": "U", "type": "multistream_exchanger", "specs": specs or {"outlet_temperature_hot_1": q(320, "K"), "outlet_temperature_hot_2": q(330, "K")}}, N2,
                    {"hot_1": st(400, 5e5, 40, {"n2": 1}), "hot_2": st(380, 5e5, 20, {"n2": 1}), "cold_1": st(300, 2e5, 80, {"n2": 1})}, ["hot_1_out", "hot_2_out", "cold_1_out"], "IDEAL")


def evaporator(options=None, outlets=("concentrate", "condensate", "vapor"), **specs):
    return one_unit({"id": "U", "type": "multi_effect_evaporator", "specs": specs or {"product_fraction": q(0.5, "1")}, "options": {"solvent": "water", **(options or {})}}, GLYCEROL,
                    {"in": st(300, 2e5, 222, {"water": 0.98, "glycerol": 0.02})}, list(outlets), "IDEAL")


BENZENE = [{"id": "b", "name": "Benzene", "cas": "71-43-2"}, {"id": "h2", "name": "Hydrogen", "cas": "1333-74-0"}, {"id": "c6", "name": "Cyclohexane", "cas": "110-82-7"}, {"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}]
HYDROGENATION = {"stoichiometry": {"b": -1, "h2": -3, "c6": 1}, "k0": 200.0, "Ea": 40000, "orders": {"b": 1}, "per": "catalyst_mass"}  # made-up constants


def _reactor(kind, specs, feeds, outlets, reaction, **options):
    return one_unit({"id": "U", "type": kind, "specs": specs, "options": {"reactions": [reaction], **options}}, BENZENE, feeds, outlets)


def packed(options=None, k0=200.0, **specs):
    return _reactor("packed_bed_reactor", {"bed_length": q(0.5, "m"), "bed_diameter": q(0.05, "m"), "tubes": q(100, "1"), "particle_diameter": q(0.004, "m"), "catalyst_density": q(900, "kg/m3"), **specs},
                    {"in": st(450, 1e6, 20, {"b": 0.03, "h2": 0.5, "n2": 0.47})}, ["out"], {**HYDROGENATION, "k0": k0}, **(options or {}))


def fluidised(**specs):
    return _reactor("fluidised_bed_reactor", {"temperature": q(450, "K"), "bed_height": q(2, "m"), "bed_diameter": q(1, "m"), "particle_diameter": q(1e-4, "m"), "particle_density": q(1500, "kg/m3"),
                    "bubble_diameter": q(0.1, "m"), "gas_diffusivity": q(2e-5, "m2/s"), **specs}, {"in": st(400, 2e5, 10, {"b": 0.01, "h2": 0.1, "n2": 0.89})}, ["out"], HYDROGENATION)


def _with_liquid(kind, specs, reaction, gas=10, liquid=20, **options):
    return _reactor(kind, specs, {"gas_in": st(400, 2e6, gas, {"h2": 1}), "liquid_in": st(400, 2e6, liquid, {"b": 0.3, "c6": 0.7})}, ["vapor", "liquid"], {"stoichiometry": HYDROGENATION["stoichiometry"], "Ea": 0, **reaction}, **options)


def trickle(liquid=20, **specs):
    return _with_liquid("trickle_bed_reactor", {"temperature": q(400, "K"), "bed_length": q(5, "m"), "bed_diameter": q(0.5, "m"), "catalyst_density": q(800, "kg/m3"), "gas_liquid_transfer": q(0.05, "1/s"),
                        "liquid_solid_transfer": q(0.1, "1/s"), **specs}, {"k0": 1e-4, "orders": {"h2": 1}, "per": "catalyst_mass"}, liquid=liquid)


def gas_liquid(k0=1e-6, gas=50, **specs):
    return _with_liquid("gas_liquid_reactor", {"temperature": q(400, "K"), "liquid_volume": q(2, "m3"), "gas_liquid_transfer": q(0.05, "1/s"), "interfacial_area": q(200, "1/m"),
                        "gas_reactant_diffusivity": q(1e-8, "m2/s"), "liquid_reactant_diffusivity": q(4e-9, "m2/s"), **specs}, {"k0": k0, "orders": {"h2": 1, "b": 1}}, gas=gas, gas_reactant="h2", liquid_reactant="b")


CURVE = [{"flow": f / 3600, "head": h, "efficiency": e / 100, "npsh": n} for f, h, e, n in ((36, 50, 45, 1.5), (72, 45, 68, 2.2), (108, 37, 76, 3.2), (144, 26, 70, 4.6), (180, 12, 55, 6.5))]


def rated_pump(flow=0.03, P=1.5e5, curve=CURVE, **specs):
    return one_unit({"id": "U", "type": "rated_pump", "specs": specs, "options": {"curve": curve}}, WATER, {"in": st(298.15, P, flow / 1.807e-5, {"water": 1})}, ["out"])


MAP = [{"speed": n, "flow": f / 3600, "head": h * 9.80665, "efficiency": e} for n, points in ((7500, [(3000, 8500, .72), (3500, 8000, .75), (4000, 7500, .74), (4500, 6500, .70)]),
       (10500, [(4100, 16500, .72), (4600, 16000, .73), (5000, 15500, .74), (5500, 14500, .74), (6000, 13500, .72), (6500, 12000, .70)])) for f, h, e in points]


def rated_compressor(volume=4500, **specs):
    return one_unit({"id": "U", "type": "rated_compressor", "specs": specs or {"speed": q(9000, "1")}, "options": {"map": MAP}}, N2, {"in": st(300, 5e5, volume / 3600 * 5e5 / 8.314462618 / 300, {"n2": 1})}, ["out"], "IDEAL")


def rated_valve(options=None, T=300.0, P=6e5, flow=1000, comps=WATER, fractions=None, package="PR", **specs):
    base = {"valve_kv_full": q(100 / 3600, "m3/s"), "valve_size": q(0.1, "m"), **(specs or {"pressure": q(4e5, "Pa")})}
    return one_unit({"id": "U", "type": "rated_valve", "specs": base, "options": options or {}}, comps, {"in": st(T, P, flow, fractions or {"water": 1})}, ["out"], package)


def manifold(ends=(1.5e5, 1.2e5), feeds=1, package="PR", state=None, **specs):
    lines = {f"{name}_out{k}": q(value, unit) for k, P in enumerate(ends, start=1) for name, value, unit in (("end_pressure", P, "Pa"), ("line_length", 100 * k, "m"), ("line_diameter", 0.1, "m"))}
    return one_unit({"id": "U", "type": "line_manifold", "specs": {**lines, **specs}}, WATER if state is None else N2, {f"in{k}": state or st(298.15, 4e5, 1500 / feeds, {"water": 1}) for k in range(1, feeds + 1)},
                    [f"out{k}" for k in range(1, len(ends) + 1)], package)


METHYL_ACETATE = [{"id": "meoh", "name": "Methanol", "cas": "67-56-1"}, {"id": "hac", "name": "Acetic acid", "cas": "64-19-7"}, {"id": "meac", "name": "Methyl acetate", "cas": "79-20-9"}, WATER[0]]
ESTERIFICATION = {"stoichiometry": {"meoh": -1, "hac": -1, "meac": 1, "water": 1}, "k0": 1e-3, "Ea": 0, "orders": {"meoh": 1, "hac": 1}, "reverse": {"k0": 2e-4, "Ea": 0, "orders": {"meac": 1, "water": 1}}}  # made-up constants
FULL = {"condenser": "total", "reboiler": "kettle"}


def stage_column(options=None, comps=BT, feeds=None, package="PR", kind="stage_column", **specs):
    specs = specs or {"number_of_stages": q(20, "1"), "feed_stage": q(10, "1"), "reflux_ratio": q(2, "1"), "top_rate": q(50, "mol/s")}
    return one_unit({"id": "U", "type": kind, "specs": specs, "options": FULL if options is None else options}, comps, feeds or {"in": st(365, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5})}, ["top", "bottom"], package)


def rate_based_column(options=None, comps=BT, feeds=None, package="PR", **specs):
    specs = specs or {"number_of_stages": q(20, "1"), "feed_stage": q(10, "1"), "reflux_ratio": q(2, "1"), "top_rate": q(50, "mol/s"), "column_diameter": q(1.8, "m")}
    return stage_column(options, comps, feeds, package, "rate_based_column", **specs)


def reactive_column(holdup=0.01, reaction=ESTERIFICATION, **specs):
    return stage_column({**FULL, "reactions": [reaction], "phase": "liquid"}, METHYL_ACETATE, {"in": st(330, 1.1e5, 50, {"hac": 1}), "in2": st(330, 1.1e5, 50, {"meoh": 1})}, "UNIFAC", "reactive_column", **{
        "number_of_stages": q(12, "1"), "feed_stage": q(3, "1"), "feed_stage_in2": q(9, "1"), "reflux_ratio": q(2, "1"), "top_rate": q(50, "mol/s"), "first_reactive_stage": q(3, "1"), "last_reactive_stage": q(9, "1"),
        "stage_holdup": q(holdup, "m3"), **specs})


from test_adsorption import EXAMPLES as ADSORPTION_EXAMPLES  # noqa: E402
from test_freeze_out import EXAMPLES as FREEZING_EXAMPLES  # noqa: E402
from test_membranes import EXAMPLES as MEMBRANE_EXAMPLES  # noqa: E402
from test_solids_units import EXAMPLES as SOLIDS_EXAMPLES  # noqa: E402

EXAMPLES = {**SOLIDS_EXAMPLES, "stage_column": stage_column, "rate_based_column": rate_based_column, "reactive_column": reactive_column, "rated_pump": rated_pump, "rated_compressor": rated_compressor, "rated_valve": rated_valve, "line_manifold": manifold, "fired_heater": fired, "multistream_exchanger": multistream, "multi_effect_evaporator": evaporator, "packed_bed_reactor": packed, "fluidised_bed_reactor": fluidised,
            "trickle_bed_reactor": trickle, "gas_liquid_reactor": gas_liquid}
EXAMPLES |= {**MEMBRANE_EXAMPLES, **ADSORPTION_EXAMPLES, **FREEZING_EXAMPLES}


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    values = {k: v["value"] for k, v in results["units"]["U"].items()}
    states = {s["from"]["port"]: results["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == "U"}
    return values, states, result


def test_web_and_engine_describe_the_same_units():
    assert set(WEB) == set(MODELS) == set(EXAMPLES)
    for kind, model in MODELS.items():
        web = WEB[kind]
        assert web["inlets"] == sorted(model.inlets) and web["outlets"] == sorted(model.outlets), kind
        assert web["specs"] == {name: s.unit for name, s in sorted(model.specs.items())}, kind
        assert web["options"] == {k: list(v) for k, v in model.options.items()} and web["components"] == list(model.components) and web["tables"] == list(model.tables) and web["by_component"] == list(model.by_component), kind


@pytest.mark.parametrize("kind", sorted(MODELS))
def test_every_unit_closes_its_balances_and_names_its_results(kind):
    doc = EXAMPLES[kind]()
    values, _, result = solved(doc)
    jsonschema.validate(result["document"], SCHEMA)
    balance = result["document"]["results"]["balance"]["units"]["U"]
    assert abs(balance["mass_error"]["value"]) < 1e-9
    if "energy_error" in balance:
        assert abs(balance["energy_error"]["value"]) < 1e-6
    named = texts()["flowsheet"]["specs"]
    values = {k: v for k, v in values.items() if not k.startswith("extent_")}
    assert values and set(values) <= set(named), sorted(set(values) - set(named))
    assert all(math.isfinite(v) for v in values.values())


def test_every_issue_of_the_units_has_a_text():
    import re

    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "engine" / "opd_engine" / "unit_models").glob("*.py"))
    used = set(re.findall(r'(?:Problem|warning|note|error)\(\s*"(\w+)"', source)) | set(re.findall(r'append\(\("(\w+)"', source))
    assert "choose_component" in used and used <= set(texts()["issues"]), sorted(used - set(texts()["issues"]))


@pytest.mark.parametrize(("change", "code"), [
    (lambda u: u["specs"].pop("temperature"), "missing_spec"), (lambda u: u["specs"].update(duty=q(1, "W")), "conflicting_specs"),
    (lambda u: u["specs"].update(excess_air=q(-1, "1")), "out_of_range"), (lambda u: u["specs"].update(rows=q(1, "1")), "unknown_spec"),
    (lambda u: u["specs"].update(stack_temperature=q(200, "degC")), "non_si_unit"), (lambda u: u.update(options={"fuel": "coal"}), "invalid_option"),
])
def test_input_checks(change, code):
    doc = fired()
    change(doc["units"][0])
    assert code in {i["code"] for i in validate(doc)}
    assert not simulate(doc)["converged"]


def test_ports_are_checked():
    doc = fired()
    doc["streams"][1]["from"]["port"] = "vapor"
    assert {"unconnected_port", "unknown_port"} <= {i["code"] for i in validate(doc)}


# ---- fired heater (T431)


def test_fired_heater_is_the_heater_with_a_fire():
    values, states, _ = solved(fired())
    plain = fired()
    plain["units"][0]["type"] = "heater"
    heater, heated, _ = solved(plain)
    assert values["duty"] == heater["duty"] and states["out"]["temperature"] == heated["out"]["temperature"]
    # fuel energy = process heat + stack loss + casing loss, with 2 % of the fuel lost through the casing
    assert values["fuel_energy"] == pytest.approx(values["duty"] + values["stack_loss"] + values["casing_loss"], rel=1e-9)
    assert values["casing_loss"] == pytest.approx(0.02 * values["fuel_energy"])
    assert values["efficiency"] == pytest.approx(values["duty"] / values["fuel_energy"])
    # methane: 50.0 MJ/kg lower heating value, 2 mol O2 per mol, 15 % excess air of 28.85 g/mol
    assert values["fuel_energy"] / values["fuel_flow"] == pytest.approx(50.0e6, rel=0.002)
    assert values["combustion_air_flow"] / values["fuel_flow"] == pytest.approx(2 * 1.15 / 0.21 * 28.85 / 16.04, rel=0.002)
    assert values["flue_flow"] == pytest.approx(values["combustion_air_flow"] + values["fuel_flow"])


def test_fired_heater_needs_heat_and_a_warm_stack():
    for specs, code in (({"temperature": q(350, "K")}, "fired_heater_duty"), ({"temperature": q(600, "K"), "stack_temperature": q(390, "K")}, "fired_heater_stack")):
        doc = fired()
        doc["units"][0]["specs"] = specs
        assert code in {i["code"] for i in simulate(doc)["issues"]}


# ---- multistream exchanger (T419, T420)


def test_two_streams_agree_with_the_two_stream_exchanger():
    feeds = {"hot_1": st(400, 5e5, 40, {"n2": 1}), "cold_1": st(300, 2e5, 60, {"n2": 1})}
    ours, states, _ = solved(one_unit({"id": "U", "type": "multistream_exchanger", "specs": {"outlet_temperature_hot_1": q(320, "K")}}, N2, feeds, ["hot_1_out", "cold_1_out"], "IDEAL"))
    other, plain, _ = solved(one_unit({"id": "U", "type": "heat_exchanger", "specs": {"hot_outlet_temperature": q(320, "K")}}, N2, {"hot_in": feeds["hot_1"], "cold_in": feeds["cold_1"]}, ["hot_out", "cold_out"], "IDEAL"))
    assert states["cold_1_out"]["temperature"]["value"] == pytest.approx(plain["cold_out"]["temperature"]["value"], abs=1e-6)
    assert ours["exchanged_heat"] == pytest.approx(other["duty"], rel=1e-9)
    assert ours["ua"] == pytest.approx(other["ua"], rel=1e-3)


def test_targets_give_back_the_exchanger():
    base, states, _ = solved(multistream())
    fixed = {"outlet_temperature_hot_2": q(330, "K")}
    for target in ({"target_ua": q(base["ua"], "W/K")}, {"target_approach": q(base["minimum_approach"], "K")}):
        values, again, _ = solved(multistream(**fixed, **target))
        assert again["hot_1_out"]["temperature"]["value"] == pytest.approx(320, abs=0.02)
        assert values["outlet_temperature_hot_1"] == pytest.approx(320, abs=0.02)


def test_multistream_input_problems():
    cases = [({"outlet_temperature_hot_1": q(320, "K")}, "multistream_open"), ({"outlet_temperature_hot_1": q(420, "K"), "outlet_temperature_hot_2": q(330, "K")}, "multistream_direction"),
             ({"outlet_temperature_hot_1": q(290, "K"), "outlet_temperature_hot_2": q(290, "K")}, "multistream_cross"),
             ({"outlet_temperature_hot_1": q(320, "K"), "outlet_temperature_cold_1": q(305, "K")}, "multistream_balance"),
             ({"outlet_temperature_hot_2": q(330, "K"), "target_approach": q(90, "K")}, "multistream_target")]
    for specs, code in cases:
        assert code in {i["code"] for i in simulate(multistream(**specs))["issues"]}, code
    doc = multistream()
    doc["streams"] = [s for s in doc["streams"] if s["from"]["port"] != "hot_2_out"]
    assert "unconnected_port" in {i["code"] for i in validate(doc)}


LNG = [{"id": i, "name": n, "cas": c} for i, n, c in (("n2", "Nitrogen", "7727-37-9"), ("c1", "Methane", "74-82-8"), ("c2", "Ethane", "74-84-0"), ("c3", "Propane", "74-98-6"),
                                                     ("nc4", "n-Butane", "106-97-8"), ("ic4", "Isobutane", "75-28-5"), ("nc5", "n-Pentane", "109-66-0"))]


def lng(*percent):
    return {c["id"]: p / sum(percent) for c, p in zip(LNG, percent)}


def test_dual_mixed_refrigerant_plant():
    """Vikse, Watson, Kim, Barton and Gundersen, "Simulation of dual mixed refrigerant natural gas liquefaction
    processes using a nonsmooth framework", Processes 6 (2018) 193, example 1, case I: Peng and Robinson with the binary parameters of
    Aspen Plus, which we do not have. Ours are zero, so the comparison shows that difference too."""
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.models import load

    gas, cold, warm = lng(1, 85.6, 4.93, 3.71, 2.9, 1.3, 0.56), lng(10, 43.8, 35.2, 11, 0, 0, 0), lng(0, 0, 53.30, 26.64, 20.06, 0, 0)
    th = _Thermo(load(one_unit({"id": "U", "type": "heater", "specs": {}}, LNG, {"in": st(300, 1e5, 1, gas)}, ["out"])))

    def throttled(z, T, P, low, flow):
        state = th.flash(list(z.values()), P=low, H=th.flash(list(z.values()), T=T, P=P).H)
        return st(None, low, flow, z, VF=state.VF)

    # warm exchanger: 1 kmol/s gas, 1.55 kmol/s cold and 1.48 kmol/s warm refrigerant from 295.15 to 245.15 K
    values, states, _ = solved(one_unit({"id": "U", "type": "multistream_exchanger", "specs": {f"outlet_temperature_hot_{k}": q(245.15, "K") for k in (1, 2, 3)}}, LNG, {
        "hot_1": st(295.15, 4e6, 1000, gas), "hot_2": st(295.15, 6.53e6, 1550, cold), "hot_3": st(295.15, 1.67e6, 1480, warm), "cold_1": throttled(warm, 245.15, 1.67e6, 0.57e6, 1480)},
        ["hot_1_out", "hot_2_out", "hot_3_out", "cold_1_out"]))
    assert states["cold_1_out"]["temperature"]["value"] == pytest.approx(290.15, abs=1.0)
    assert values["ua"] == pytest.approx(2.69e6, rel=0.03)
    assert values["minimum_approach"] == pytest.approx(3.0, abs=0.5)
    # cold exchanger: the gas that leaves the separator at 245.15 K, both cooled to 120.15 K
    split = th.flash_raw(list(gas.values()), T=245.15, P=4e6)
    values, states, _ = solved(one_unit({"id": "U", "type": "multistream_exchanger", "specs": {f"outlet_temperature_hot_{k}": q(120.15, "K") for k in (1, 2)}}, LNG, {
        "hot_1": st(245.15, 4e6, 1000 * split.VF, dict(zip(th.ids, split.gas.zs))), "hot_2": st(245.15, 6.53e6, 1550, cold), "cold_1": throttled(cold, 120.15, 6.53e6, 0.25e6, 1550)},
        ["hot_1_out", "hot_2_out", "cold_1_out"]))
    assert states["cold_1_out"]["temperature"]["value"] == pytest.approx(242.15, abs=1.5)
    assert values["ua"] == pytest.approx(1.89e6, rel=0.07)


# ---- evaporator (T432)


def test_evaporator_is_the_train_of_the_calculator():
    from opd_engine.evaporator import evaporator as train

    doc = evaporator(product_fraction=q(0.4, "1"), boiling_point_rise=q(4, "K"), effects=q(2, "1"))
    values, states, _ = solved(doc)
    mass = 222 * (0.98 * 18.01528 + 0.02 * 92.09382) / 1000
    x = 222 * 0.02 * 92.09382 / 1000 / mass
    # the solute leaves only with the concentrate; water leaves with all three
    assert states["concentrate"]["molar_flow"]["value"] * states["concentrate"]["mole_fractions"]["glycerol"] == pytest.approx(222 * 0.02)
    assert states["vapor"]["mole_fractions"]["water"] == states["condensate"]["mole_fractions"]["water"] == 1
    assert values["evaporated_mass_flow"] == pytest.approx(mass * (1 - x / 0.4), rel=1e-6)
    assert values["boiling_point_rise"] == pytest.approx(4, abs=1e-6)
    direct = train({"feed": {"mass_flow": mass, "temperature": 300, "solute_fraction": x}, "product_fraction": 0.4, "steam_pressure": 2e5, "last_pressure": 2e4,
                    "heat_transfer_coefficients": [2500, 1200], "boiling_point_rise": [10]})  # heat capacity of water, so a little more steam
    assert values["effect_area"] == pytest.approx(direct["values"]["area"]["value"], rel=0.05)
    assert values["steam_mass_flow"] == pytest.approx(direct["values"]["steam"]["value"], rel=0.05)
    # the duty with the property package's enthalpies is close to that of the train
    assert values["duty"] == pytest.approx(values["steam_duty"], rel=0.05)
    assert 1.4 < values["steam_economy"] < 2  # two effects, the first also heats the cold feed


def test_evaporator_rating_gives_back_the_design():
    values, *_ = solved(evaporator())
    again, *_ = solved(evaporator(effect_area=q(values["effect_area"], "m2")))
    assert again["product_fraction"] == pytest.approx(0.5, rel=2e-3)


def test_one_effect_has_no_condensate_and_backward_feed_works():
    one, *_ = solved(evaporator(outlets=("concentrate", "vapor"), product_fraction=q(0.5, "1"), effects=q(1, "1")))
    assert one["steam_economy"] < 1
    solved(evaporator({"arrangement": "backward"}))


def test_evaporator_problems():
    cases = [(evaporator({"solvent": "glycerol"}), "evaporator_solvent"), (evaporator({"solvent": "x"}), "choose_component"), (evaporator(product_fraction=q(0.05, "1")), "evaporator_product"),
             (evaporator(outlets=("concentrate", "vapor")), "unconnected_port")]
    ethanol = json.loads(json.dumps(evaporator()).replace("56-81-5", "64-17-5"))
    for doc, code in (*cases, (ethanol, "evaporator_volatile")):
        assert code in {i["code"] for i in simulate(doc)["issues"]}, code
