"""Freeze-out drum with an outlet for the solid (T1301)."""

import copy
import math
import random

import pytest

pytest.importorskip("thermo")

from opd_engine.exergy import exergy  # noqa: E402
from opd_engine.runtime import simulate, validate  # noqa: E402
from opd_engine.simultaneous import simultaneous  # noqa: E402

from test_units_t09 import one_unit, q, st  # noqa: E402

FLUE = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9"}]
AROMATICS = [{"id": "b", "name": "Benzene", "cas": "71-43-2"}, {"id": "p", "name": "Naphthalene", "cas": "91-20-3"}]
ATM = 101325.0


def drum(z=None, T=300.0, P=ATM, flow=100.0, comps=FLUE, package="PR", outlets=("vapor", "liquid", "frozen"), options=None, **specs):
    specs = specs or {"temperature": q(153.15, "K")}
    return one_unit({"id": "U", "type": "freeze_out_drum", "specs": specs, "options": options or {}}, comps, {"in": st(T, P, flow, z or {"n2": 0.85, "co2": 0.15})}, list(outlets), package)


EXAMPLES = {"freeze_out_drum": drum}


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    balance = results["balance"]["units"]["U"]
    assert abs(balance["mass_error"]["value"]) < 1e-9 and abs(balance["energy_error"]["value"]) < 1e-8
    return {k: v["value"] for k, v in results["units"]["U"].items()}, {s["from"]["port"]: results["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == "U"}, {i["code"] for i in result["issues"]}


def antoine(T):
    """Sublimation pressure of carbon dioxide, Pa: Giauque and Egan (1937) in the NIST WebBook, 154.26 to 195.89 K. The engine uses Span and Wagner."""
    return 1e5 * 10 ** (6.81228 - 1301.679 / (T - 3.494))


@pytest.mark.parametrize("y", [0.05, 0.15, 0.4])
def test_carbon_dioxide_out_of_flue_gas(y):
    """At 1 atm the gas is nearly ideal: it leaves saturated at the measured sublimation pressure."""
    for T in (155.0, 160.0):
        values, out, codes = solved(drum({"n2": 1 - y, "co2": y}, temperature=q(T, "K")))
        left = antoine(T) / ATM
        assert out["vapor"]["mole_fractions"]["co2"] == pytest.approx(left, rel=0.035)
        assert values["frozen_flow"] == pytest.approx(100 * (y - left) / (1 - left), abs=100 * 0.035 * left * (1 - y) / (1 - left) ** 2)  # the same 3.5 % in the gas
        assert out["frozen"]["mole_fractions"] == {"n2": 0, "co2": 1} and out["liquid"]["molar_flow"]["value"] == 0 and "stream_freezes" not in codes
    assert antoine(values["freezing_point"]) == pytest.approx(y * ATM, rel=0.03)


def test_heat_of_pure_carbon_dioxide():
    """300 K to dry ice at 194.67 K: 25.23 kJ/mol (Giauque and Egan's calorimeter) and the gas cooled with 32.4 to 37.3 J/(mol K), mean about 34.9 (NIST-JANAF)."""
    values, out, codes = solved(drum({"co2": 1.0}, temperature=q(194.6, "K")))
    assert values["duty"] / 100 == pytest.approx(-(25230 + 34.9 * 105.4), rel=0.015)
    assert codes >= {"frozen_all"} and out["frozen"]["density"]["value"] == pytest.approx(1563)
    # Entropy of sublimation at equilibrium is ΔH/T.
    half, parts, _ = solved(drum({"co2": 1.0}, duty=q(-2.0e6, "W")))
    gas, ice = parts["vapor"], parts["frozen"]
    assert half["temperature"] == pytest.approx(194.686, abs=0.01)
    assert gas["molar_entropy"]["value"] - ice["molar_entropy"]["value"] == pytest.approx((gas["molar_enthalpy"]["value"] - ice["molar_enthalpy"]["value"]) / half["temperature"], rel=1e-4)


def test_naphthalene_from_benzene():
    """Ideal solubility: ln x = −Δh/R (1/T − 1/T_m) with 19.1 kJ/mol and 353.4 K (NIST WebBook)."""
    for T in (290.0, 305.0):
        values, out, codes = solved(drum({"b": 0.5, "p": 0.5}, T=350.0, comps=AROMATICS, package="IDEAL", temperature=q(T, "K")))
        x = math.exp(-19100 / 8.314463 * (1 / T - 1 / 353.4))
        assert out["liquid"]["mole_fractions"]["p"] == pytest.approx(x, rel=0.01)
        assert values["frozen_share"] == pytest.approx((0.5 - x) / (1 - x), abs=0.01 * x * 0.5 / (1 - x) ** 2)  # the same 1 % in the liquid
        assert values["frozen_mass_flow"] == pytest.approx(values["frozen_flow"] * 0.12817, rel=1e-3) and "solid_fusion_data" in codes


def test_heat_and_temperature_are_two_ways_to_one_state():
    rng = random.Random(1301)
    for _ in range(12):
        y, P, T = rng.uniform(0.05, 0.9), 10 ** rng.uniform(5, 6.3), rng.uniform(120, 215)
        cold, out, _ = solved(drum({"n2": 1 - y, "co2": y}, P=P, temperature=q(T, "K")))
        if abs(cold["duty"]) < 1:
            continue
        back, again, _ = solved(drum({"n2": 1 - y, "co2": y}, P=P, duty=q(cold["duty"], "W")))
        assert back["temperature"] == pytest.approx(T, abs=1e-3)
        assert back["frozen_flow"] == pytest.approx(cold["frozen_flow"], abs=1e-3)
        twice, *_ = solved(drum({"n2": 1 - y, "co2": y}, P=P, flow=200, temperature=q(T, "K")))
        assert twice["duty"] == pytest.approx(2 * cold["duty"], rel=1e-9) and twice["frozen_flow"] == pytest.approx(2 * cold["frozen_flow"], rel=1e-9)


def test_without_solid_it_is_the_flash_drum():
    values, out, codes = solved(drum(temperature=q(200, "K")))
    assert codes == {"frozen_nothing"} and values["frozen_flow"] == 0 and out["frozen"]["molar_flow"]["value"] == 0
    plain = drum(temperature=q(200, "K"), pressure=q(ATM, "Pa"), outlets=("vapor", "liquid"))
    plain["units"][0].update(type="flash")
    assert simulate(plain)["document"]["results"]["units"]["U"]["duty"]["value"] == pytest.approx(values["duty"], rel=1e-9)


def test_only_carbon_dioxide_on_request():
    wet = [*FLUE, {"id": "w", "name": "Water", "cas": "7732-18-5"}]
    z = {"n2": 0.8, "co2": 0.15, "w": 0.05}
    every, out, _ = solved(drum(z, comps=wet, temperature=q(150, "K")))
    one, alone, _ = solved(drum(z, comps=wet, temperature=q(150, "K"), options={"solids": "co2"}))
    assert out["frozen"]["mole_fractions"]["w"] > 0.2 and alone["frozen"]["mole_fractions"]["w"] == 0
    assert every["frozen_flow"] == pytest.approx(one["frozen_flow"] + 5, abs=0.1)


def link(sid, a, out, b, into, state=None):
    return {"id": sid, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": into}, **({"state": state} if state else {})}


def plant():
    """Flue gas and a part of the carbon dioxide that was melted out of it go into the drum."""
    doc = drum()
    doc["units"] = [{"id": "F", "type": "feed"}, {"id": "M", "type": "mixer"}, {"id": "U", "type": "freeze_out_drum", "specs": {"temperature": q(150, "K")}}, {"id": "H", "type": "heater", "specs": {"temperature": q(250, "K")}},
                    {"id": "X", "type": "splitter", "specs": {"split_out1": q(0.3, "1")}}, {"id": "PG", "type": "product"}, {"id": "PC", "type": "product"}]
    doc["streams"] = [link("feed", "F", "out", "M", "in1", st(300, ATM, 100, {"n2": 0.85, "co2": 0.15})), link("mix", "M", "out", "U", "in"), link("gas", "U", "vapor", "PG", "in"), link("ice", "U", "frozen", "H", "in"),
                      link("warm", "H", "out", "X", "in"), link("back", "X", "out1", "M", "in2"), link("co2", "X", "out2", "PC", "in")]
    return doc


def test_the_solid_is_warmed_and_returned_in_a_loop():
    result = simulate(plant())
    results = result["document"]["results"]
    assert result["converged"] and {i["code"] for i in result["issues"]} == {"recycle_converged"}
    overall = results["balance"]["overall"]
    assert abs(overall["mass_error"]["value"]) < 1e-9 and abs(overall["energy_error"]["value"]) < 1e-9
    # Overall: feed to gas at 150 K and carbon dioxide gas at 250 K, whatever circulates. The heater gives the heat of sublimation back.
    ice, heat = results["streams"]["ice"], results["units"]["H"]["duty"]["value"]
    assert 25000 < heat / ice["molar_flow"]["value"] < 31000
    assert ice["molar_flow"]["value"] * 0.7 == pytest.approx(results["streams"]["co2"]["molar_flow"]["value"], rel=1e-6)
    assert exergy(result["document"], {})["ok"]

    start = copy.deepcopy(plant())
    next(s for s in start["streams"] if s["id"] == "ice")["state"] = st(150, ATM, 20, {"co2": 1.0})  # now the solid is the stream that is cut
    for other in (simulate(start), simultaneous(plant()), simultaneous(plant(), {"unknowns": "streams"})):
        streams = other["document"]["results"]["streams"]
        for sid, s in results["streams"].items():
            assert streams[sid]["molar_flow"]["value"] == pytest.approx(s["molar_flow"]["value"], rel=1e-5) and streams[sid]["molar_enthalpy"]["value"] == pytest.approx(s["molar_enthalpy"]["value"], abs=0.5)


def test_problems():
    cases = [(drum({"n2": 1.0}, options={"solids": "co2"}), "solid_no_co2"), (drum(temperature=q(60, "K")), "solid_too_cold"), (drum(duty=q(-5e6, "W")), "solid_too_cold"),
             (drum(outlets=("vapor", "liquid")), "unconnected_port"), (drum(outlets=("frozen",)), "unconnected_port"), (drum(package="NRTL"), "solid_package"), (drum(temperature=q(150, "K"), duty=q(1, "W")), "conflicting_specs")]
    for doc, code in cases:
        result = simulate(doc)
        assert not result["converged"] and code in {i["code"] for i in result["issues"]}, code
    doc = plant()
    next(u for u in doc["units"] if u["id"] == "H").update(type="valve", specs={"pressure": q(5e4, "Pa")})
    assert [i["params"] for i in validate(doc) if i["code"] == "frozen_destination"] == [{"target": "H", "stream": "ice"}]


def test_an_empty_feed():
    result = simulate(drum(flow=0.0))
    assert result["converged"] and result["document"]["results"]["units"]["U"]["duty"]["value"] == 0
    assert all(result["document"]["results"]["streams"][s["id"]]["molar_flow"]["value"] == 0 for s in result["document"]["streams"])


def test_outlet_pressure_and_pressure_drop():
    """The drum works at its outlet pressure: a feed that already has it gives the same products; a higher pressure freezes more."""
    cold = {"temperature": q(155, "K")}
    given, drop, fed = (solved(drum(P=P, **cold, **more)) for P, more in ((3e5, {"pressure": q(1.2e5, "Pa")}), (3e5, {"pressure_drop": q(1.8e5, "Pa")}), (1.2e5, {})))
    for _, out, _ in (given, drop):
        assert all(s["pressure"]["value"] == pytest.approx(1.2e5) for s in out.values())
        assert out["vapor"]["mole_fractions"]["co2"] == pytest.approx(fed[1]["vapor"]["mole_fractions"]["co2"], rel=1e-8)
        assert out["frozen"]["molar_flow"]["value"] == pytest.approx(fed[1]["frozen"]["molar_flow"]["value"], rel=1e-8)
    assert solved(drum(P=3e5, **cold))[0]["frozen_flow"] > given[0]["frozen_flow"] > 0
