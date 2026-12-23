"""Independent stream and steady-flow exergy checks (T251 and T252)."""

import json
import math
from pathlib import Path

import pytest

from opd_engine.adapters.steam import SteamFlasher
from opd_engine.exergy import exergy, exergy_balance
from opd_engine.runtime import simulate

T0, P0, R = 298.15, 101325.0, 8.314462618
CAS = {"N2": "7727-37-9", "O2": "7782-44-7", "CO2": "124-38-9",
       "H2O": "7732-18-5", "Ar": "7440-37-1", "CH4": "74-82-8", "He": "7440-59-7",
       "CH3OH": "67-56-1"}


def q(value, unit):
    return {"value": value, "unit": unit}


def state(zs, T=T0, P=P0, flow=1.0):
    return {"temperature": q(T, "K"), "pressure": q(P, "Pa"),
            "molar_flow": q(flow, "mol/s"), "mole_fractions": zs}


def document(streams, species=None, package="IDEAL"):
    if species is None:
        species = sorted({c for st in streams.values() for c in st["mole_fractions"]})
    return {"name": "Exergy test", "components": [{"id": c, "name": c, "cas": CAS[c]} for c in species],
            "thermo": {"package": package}, "results": {"converged": True, "streams": streams}}


def run(doc, request=None):
    result = exergy(doc, request or {})
    assert result["ok"], result["issues"]
    json.dumps(result, allow_nan=False)
    return result


@pytest.mark.parametrize(("component", "package"), [("N2", "IDEAL"), ("H2O", "PR"), ("H2O", "IAPWS97")])
def test_physical_exergy_zero_at_dead_state(component, package):
    doc = document({"dead": state({component: 1})}, package=package)
    assert run(doc)["streams"]["dead"]["physical"] == {"molar": q(0.0, "J/mol"), "flow": q(0.0, "W")}


def test_ideal_gas_pressure_exergy():
    doc = document({"compressed": state({"N2": 1}, P=3 * P0, flow=2)})
    physical = run(doc)["streams"]["compressed"]["physical"]
    # At fixed T, delta H = 0 and delta S = -R ln(3). Two mol/s double the rate.
    assert physical["molar"]["value"] == pytest.approx(R * T0 * math.log(3))
    assert physical["flow"] == q(pytest.approx(2 * R * T0 * math.log(3)), "W")


def test_heated_monatomic_ideal_gas():
    doc = document({"hot": state({"Ar": 1}, T=2 * T0)})
    physical = run(doc)["streams"]["hot"]["physical"]
    # Monatomic ideal gas: integral Cp dT = (5R/2)*T0; integral Cp/T dT = (5R/2)*ln(2).
    assert physical["molar"]["value"] == pytest.approx(2.5 * R * T0 * (1 - math.log(2)), rel=1e-5)


def test_saturated_water_preserves_solved_phase():
    streams = {}
    for label, vf in (("liquid", 0), ("steam", 1)):
        sat = SteamFlasher().flash(P=P0, VF=vf)
        streams[label] = {**state({"H2O": 1}, T=sat.T), "molar_enthalpy": q(sat.H(), "J/mol"),
                          "vapor_fraction": q(vf, "1")}
        if vf == 0:
            streams[label]["molar_entropy"] = q(sat.S(), "J/(mol*K)")
    result = run(document(streams, package="IAPWS97"))["streams"]
    liquid, steam = (result[s]["physical"]["molar"]["value"] for s in ("liquid", "steam"))
    # Near 100 C the IAPWS water/steam tables give latent heat about 2257 kJ/kg.
    # At coexistence delta S = latent heat / Tsat, with 0.018015 kg/mol of water.
    assert steam - liquid == pytest.approx(2257000 * 0.018015 * (1 - T0 / 373.15), rel=0.001)


def test_reference_gases_and_default_humidity():
    gases = ("N2", "O2", "CO2", "Ar")
    result = run(document({gas: state({gas: 1}) for gas in gases}))
    # Water saturation pressure is about 3169 Pa at 25 C (IAPWS-IF97).
    water = 3169 / 2
    dry_pressure = P0 - water
    partial = {"N2": .7808 * dry_pressure, "O2": .2095 * dry_pressure, "CO2": .0004 * dry_pressure,
               "Ar": .0093 * dry_pressure, "H2O": water}
    assert result["environment"]["partial_pressures"] == pytest.approx(partial, rel=5e-4)
    assert sum(result["environment"]["partial_pressures"].values()) == pytest.approx(P0)
    for gas in gases:
        # Isothermal reversible expansion of the pure gas from P0 to its partial pressure.
        chemical = result["streams"][gas]["chemical"]["molar"]["value"]
        assert chemical == pytest.approx(R * T0 * math.log(P0 / partial[gas]), abs=1.0)


@pytest.mark.parametrize(("package", "rh", "tolerance"), [
    ("IDEAL", 0.5, 0.2), ("IAPWS97", 0.5, 1e-8), ("PR", 0.5, 450),
    ("IDEAL", 1.0, 0.2), ("IAPWS97", 1.0, 1e-8),
])
def test_liquid_water_chemical_exergy(package, rh, tolerance):
    doc = document({"water": state({"H2O": 1})}, species=["H2O", "N2"] if package == "IDEAL" else ["H2O"],
                   package=package)
    water = run(doc, {"relative_humidity": rh})["streams"]["water"]
    # At 25 C, f_liquid ~= Psat, and water in air is at RH*Psat.
    # Allow 0.2 J/mol for different Psat correlations and 450 J/mol for PR's liquid fugacity.
    expected = R * T0 * math.log(1 / rh)
    assert water["chemical_components"]["H2O"]["value"] == pytest.approx(expected, abs=tolerance)
    assert water["chemical"]["molar"]["value"] == pytest.approx(expected, abs=tolerance)


def test_ideal_liquid_mixture_chemical_exergy():
    streams = {"mix": state({"CH3OH": 0.3, "H2O": 0.7}), "methanol": state({"CH3OH": 1})}
    result = run(document(streams))
    # Raoult: f_water = 0.7*Psat_water, and p_w = 0.5*Psat_water.
    water = R * T0 * math.log(0.7 / 0.5)
    # At the same T and P, the reference potentials and Psat_methanol cancel
    # between pure and mixed methanol. Its change is RT*ln(0.3*Psat/Psat).
    pure = result["streams"]["methanol"]["chemical"]["molar"]["value"]
    methanol = pure + R * T0 * math.log(0.3)
    mix = result["streams"]["mix"]
    assert mix["chemical_components"]["H2O"]["value"] == pytest.approx(water, abs=0.2)
    assert mix["chemical_components"]["CH3OH"]["value"] == pytest.approx(methanol, abs=1e-8)
    assert mix["chemical"]["molar"]["value"] == pytest.approx(0.7 * water + 0.3 * methanol, abs=0.2)


def test_methane_chemical_exergy_from_its_combustion():
    dry_air = {"N2": 0.79, "O2": 0.20, "CO2": 0.01}
    result = run(document({"fuel": state({"CH4": 1}, P=100000)}),
                 {"P0": 100000, "relative_humidity": 0.8, "dry_air_mole_fractions": dry_air})
    # CH4 + 2 O2 -> CO2 + 2 H2O(g). NIST-JANAF gas formation Gibbs energies
    # near 298 K give delta G° = -394.4 + 2*(-228.6) - (-50.8) = -800.8 kJ/mol.
    # At 1 bar use pH2O ≈ 0.8*3169 Pa and Q = yCO2*yH2O²/yO2² (pure CH4).
    y_water = 0.8 * 3169 / 100000
    quotient = 0.01 * (1 - y_water) * y_water**2 / (0.20 * (1 - y_water))**2
    expected = 800800 - R * T0 * math.log(quotient)
    fuel = result["streams"]["fuel"]
    assert fuel["chemical"]["molar"]["value"] == pytest.approx(expected, abs=600)
    assert fuel["total"]["flow"]["value"] == pytest.approx(fuel["chemical"]["molar"]["value"])


def test_solved_adiabatic_mixer():
    inlet_a, inlet_b = state({"N2": 1}), state({"O2": 1})
    doc = document({"A": inlet_a, "B": inlet_b})
    del doc["results"]
    doc["units"] = [{"id": uid, "type": kind} for uid, kind in
                    [("A", "feed"), ("B", "feed"), ("M", "mixer"), ("P", "product")]]
    doc["streams"] = [
        {"id": "S1", "from": {"unit": "A", "port": "out"}, "to": {"unit": "M", "port": "in1"}, "state": inlet_a},
        {"id": "S2", "from": {"unit": "B", "port": "out"}, "to": {"unit": "M", "port": "in2"}, "state": inlet_b},
        {"id": "S3", "from": {"unit": "M", "port": "out"}, "to": {"unit": "P", "port": "in"}},
    ]
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    streams = run(solved["document"])["streams"]
    a, b, mixed = (streams[s]["total"]["flow"]["value"] for s in ("S1", "S2", "S3"))
    # Rates of the pure-component contributions add across the mixer.
    # For two mol/s at x=1/2 each, entropy of mixing is 2 R ln(2) J/(s K).
    assert a + b >= mixed
    assert a + b - mixed == pytest.approx(2 * R * T0 * math.log(2), abs=1e-5)


def test_missing_chemical_values_preserve_physical():
    doc = document({"mixed": state({"He": 0.2, "N2": 0.8}, P=2 * P0),
                    "dry": state({"H2O": 1}), "pure": state({"N2": 1})})
    result = run(doc, {"relative_humidity": 0})
    mixed, dry, pure = (result["streams"][s] for s in ("mixed", "dry", "pure"))
    assert mixed["physical"]["molar"]["value"] == pytest.approx(R * T0 * math.log(2))
    assert mixed["chemical"] == mixed["total"] == {"molar": None, "flow": None}
    assert mixed["chemical_components"]["He"] is None
    assert mixed["missing_components"] == ["He"]
    assert dry["missing_components"] == ["H2O"]
    assert pure["missing_components"] == []
    assert [i["severity"] for i in result["issues"]] == ["warning", "warning"]


def test_empty_stream_has_zero_rates_and_no_molar_values():
    doc = document({"S": {"molar_flow": q(0, "mol/s")}}, species=["N2"])
    stream = run(doc)["streams"]["S"]
    for part in ("physical", "chemical", "total"):
        assert stream[part] == {"molar": None, "flow": q(0, "W")}


@pytest.mark.parametrize(("options", "code"), [
    ({"T0": 330}, "out_of_range"), ({"P0": 500}, "out_of_range"),
    ({"relative_humidity": float("nan")}, "out_of_range"),
    ({"relative_humidity": True}, "out_of_range"),
    ({"dry_air_mole_fractions": {"N2": 1}}, "invalid_option"),
    ({"dry_air_mole_fractions": {"N2": 0.79, "O2": 0.20, "CO2": 0.02}}, "fractions_not_normalized"),
])
def test_bad_environment(options, code):
    result = exergy(document({"S": state({"N2": 1})}), options)
    assert not result["ok"] and result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)


def test_bad_results_are_json():
    doc = document({"S": state({"N2": 1})})
    doc["results"]["streams"]["S"]["molar_flow"]["value"] = float("inf")
    result = exergy(doc, {})
    assert not result["ok"] and result["issues"][0]["code"] == "out_of_range"
    json.dumps(result, allow_nan=False)
    result = exergy({"results": {"converged": False}}, {})
    assert not result["ok"] and result["issues"][0]["code"] == "utilities_need_results"


def argon(T=T0, P=P0, flow=1):
    # Ideal monatomic gas with constant Cp = 5R/2 by equipartition.
    cp = 2.5 * R
    return {**state({"Ar": 1}, T, P, flow), "molar_enthalpy": q(cp * (T - T0), "J/mol"),
            "molar_entropy": q(cp * math.log(T / T0) - R * math.log(P / P0), "J/(mol*K)")}


def solved_unit(kind, inlets, outlets, duties=None):
    doc = document({**inlets, **outlets})
    doc["units"] = [{"id": "U", "type": kind}]
    doc["streams"] = []
    for sid in inlets:
        doc["units"].append({"id": f"F_{sid}", "type": "feed"})
        doc["streams"].append({"id": sid, "from": {"unit": f"F_{sid}", "port": "out"},
                               "to": {"unit": "U", "port": sid}})
    for sid in outlets:
        doc["units"].append({"id": f"P_{sid}", "type": "product"})
        doc["streams"].append({"id": sid, "from": {"unit": "U", "port": sid},
                               "to": {"unit": f"P_{sid}", "port": "in"}})
    doc["results"]["units"] = {"U": {key: q(value, "W") for key, value in (duties or {}).items()}}
    return doc


def run_balance(doc, request=None):
    result = exergy_balance(doc, request or {})
    assert result["ok"], result["issues"]
    json.dumps(result, allow_nan=False)
    return result


def check_entropy_balance(unit, inlets, outlets, heat_entropy=0):
    def entropy_rate(streams):
        return sum(s["molar_flow"]["value"] * s["molar_entropy"]["value"] for s in streams.values())

    generation = entropy_rate(outlets) - entropy_rate(inlets) - heat_entropy
    assert unit["destruction"]["value"] == pytest.approx(T0 * generation, abs=1e-7)


def test_adiabatic_valve_destroys_pressure_exergy():
    inlets, outlets = {"in": argon(P=4 * P0, flow=2)}, {"out": argon(flow=2)}
    unit = run_balance(solved_unit("valve", inlets, outlets))["units"]["U"]
    # Isenthalpic pressure drop at constant T: two mol/s gain 2 R ln(4) J/(s K).
    assert unit["destruction"] == q(pytest.approx(2 * T0 * R * math.log(4)), "W")
    check_entropy_balance(unit, inlets, outlets)


def test_process_exchanger_uses_only_streams():
    inlets = {"hot_in": argon(600), "cold_in": argon(300)}
    outlets = {"hot_out": argon(500), "cold_out": argon(400)}
    result = run_balance(solved_unit("heat_exchanger", inlets, outlets, {"duty": 250 * R}))
    unit = result["units"]["U"]
    # Equal 100 K changes cancel enthalpy, leaving Cp ln[(500*400)/(600*300)].
    assert unit["heat"] == q(0, "W") and unit["heat_transfers"] == []
    assert unit["destruction"]["value"] == pytest.approx(T0 * 2.5 * R * math.log(10 / 9))
    check_entropy_balance(unit, inlets, outlets)


def test_equal_stream_mixer_has_no_destruction_with_missing_chemical_exergy():
    inlets = {"a": argon(350), "b": argon(350)}
    outlets = {"out": argon(350, flow=2)}
    # No atmospheric argon in this reference makes its stream chemical exergy unavailable.
    request = {"dry_air_mole_fractions": {"N2": .78, "O2": .21, "CO2": .01}}
    result = run_balance(solved_unit("mixer", inlets, outlets), request)
    unit = result["units"]["U"]
    assert unit["basis"] == result["totals"]["basis"] == "physical"
    assert result["complete"] and unit["complete"]
    assert unit["destruction"]["value"] == pytest.approx(0, abs=1e-8)
    assert result["totals"]["residual"]["value"] == pytest.approx(0, abs=1e-8)
    check_entropy_balance(unit, inlets, outlets)


@pytest.mark.parametrize(("start", "end", "source", "flow"), [(300, 400, 500, 1), (270, 250, 230, .001)])
def test_heater_at_constant_boundary_temperature(start, end, source, flow):
    inlets, outlets = {"in": argon(start, flow=flow)}, {"out": argon(end, flow=flow)}
    duty = flow * 2.5 * R * (end - start)
    doc = solved_unit("heater", inlets, outlets, {"duty": duty})
    result = run_balance(doc, {"heat_temperatures": {"U": source}})
    unit = result["units"]["U"]
    # Cp n [ln(Tout/Tin) - (Tout-Tin)/Tsource] is the process plus source entropy rise.
    expected = T0 * flow * 2.5 * R * (math.log(end / start) - (end - start) / source)
    assert unit["heat"]["value"] == pytest.approx(duty * (1 - T0 / source))
    assert unit["destruction"]["value"] == pytest.approx(expected)
    # Refrigeration below T0 consumes exergy even though it removes heat.
    assert unit["heat"]["value"] > 0
    assert result["totals"]["losses"] == q(0, "W")
    check_entropy_balance(unit, inlets, outlets, duty / source)


def test_cooling_water_uses_thermodynamic_mean_and_exports_heat_exergy():
    inlets, outlets = {"in": argon(400)}, {"out": argon(350)}
    duty = -125 * R
    result = run_balance(solved_unit("heater", inlets, outlets, {"duty": duty}))
    unit = result["units"]["U"]
    transfer, = unit["heat_transfers"]
    # Water gains 10 K. Its entropy gain for constant Cp is |Q| ln(313.15/303.15)/10.
    entropy = duty * math.log(313.15 / 303.15) / 10
    assert transfer["utility"] == "cooling_water"
    assert transfer["temperature"]["value"] == pytest.approx(duty / entropy)
    assert result["totals"]["losses"]["value"] == pytest.approx(-duty + T0 * entropy)
    check_entropy_balance(unit, inlets, outlets, entropy)


def test_expander_exports_full_shaft_work():
    inlets, outlets = {"in": argon(450, 4 * P0)}, {"out": argon(300)}
    power = 375 * R
    result = run_balance(solved_unit("expander", inlets, outlets, {"power": power}),
                         {"outlets": {"P_out": "loss"}})
    unit = result["units"]["U"]
    # The 150 K enthalpy drop at one mol/s supplies Cp * 150 of shaft work.
    assert unit["work"] == q(-power, "W")
    assert result["totals"]["products"] == q(power, "W")
    assert result["totals"]["losses"] == result["outlets"]["out"]["exergy"]
    check_entropy_balance(unit, inlets, outlets)


@pytest.mark.parametrize("kind", ["mixer", "conversion_reactor"])
def test_missing_chemical_exergy_leaves_changing_or_reacting_unit_incomplete(kind):
    pure, helium = state({"Ar": 1}), state({"He": 1})
    if kind == "mixer":
        inlets, outlets = {"a": pure, "b": helium}, {"out": state({"Ar": .5, "He": .5}, flow=2)}
    else:
        inlets, outlets = {"in": helium}, {"out": helium}
    result = run_balance(solved_unit(kind, inlets, outlets))
    assert not result["units"]["U"]["complete"] and not result["complete"]
    assert result["units"]["U"]["destruction"] is result["totals"]["residual"] is None


def test_unselected_utility_leaves_destruction_unavailable():
    doc = solved_unit("heater", {"in": argon(300)}, {"out": argon(1700)}, {"duty": 3500 * R})
    result = run_balance(doc)
    assert result["units"]["U"]["heat"] is result["units"]["U"]["destruction"] is None
    assert not result["complete"] and any(i["code"] == "no_utility" for i in result["issues"])


def test_solved_column_example_closes_with_two_heat_transfers_and_loss_outlet():
    path = Path(__file__).resolve().parents[2] / "examples" / "benzene-toluene-column.opd.json"
    solved = simulate(json.loads(path.read_text(encoding="utf-8")))
    assert solved["converged"], solved["issues"]
    doc = solved["document"]
    temperatures = {"condenser_duty": 300, "reboiler_duty": 500}
    result = run_balance(doc, {"outlets": {"PROD-2": "loss"}, "heat_temperatures": {"T-1": temperatures}})
    assert result["complete"] and set(result["units"]) == {"P-1", "H-1", "T-1"}
    column = result["units"]["T-1"]
    assert {r["result"]: r["temperature"]["value"] for r in column["heat_transfers"]} == temperatures
    condenser, reboiler = column["heat_transfers"]
    assert condenser["exergy"]["value"] < 0 < reboiler["exergy"]["value"]
    total = result["totals"]
    assert total["basis"] == "total"
    assert total["residual"]["value"] == pytest.approx(0, abs=1e-6)
    assert total["products"] == result["outlets"]["S4"]["exergy"]
    assert total["losses"]["value"] == pytest.approx(result["outlets"]["S5"]["exergy"]["value"]
                                                    - condenser["exergy"]["value"])
    assert total["efficiency"]["value"] == pytest.approx(total["products"]["value"] / total["exergy_in"]["value"])
    states = doc["results"]["streams"]
    for uid in result["units"]:
        unit = result["units"][uid]
        ins = {s["id"]: states[s["id"]] for s in doc["streams"] if s["to"]["unit"] == uid}
        outs = {s["id"]: states[s["id"]] for s in doc["streams"] if s["from"]["unit"] == uid}
        # PR stream properties and shortcut duties have finite solve tolerances.
        entropy_transfer = sum(r["duty"]["value"] / r["temperature"]["value"] for r in unit["heat_transfers"])
        entropy = sum(s["molar_flow"]["value"] * s["molar_entropy"]["value"] for s in outs.values())
        entropy -= sum(s["molar_flow"]["value"] * s["molar_entropy"]["value"] for s in ins.values())
        assert unit["destruction"]["value"] == pytest.approx(T0 * (entropy - entropy_transfer), abs=.1)


@pytest.mark.parametrize(("options", "code"), [
    ({"outlets": {"P_out": "vented"}}, "invalid_option"),
    ({"heat_temperatures": {"U": float("nan")}}, "out_of_range"),
    ({"heat_temperatures": {"U": {"duty": 0}}}, "out_of_range"),
    ({"heat_temperatures": {"missing": 300}}, "invalid_option"),
])
def test_bad_balance_request_is_json(options, code):
    doc = solved_unit("heater", {"in": argon(300)}, {"out": argon(400)}, {"duty": 250 * R})
    result = exergy_balance(doc, options)
    assert not result["ok"] and result["issues"][-1]["code"] == code
    json.dumps(result, allow_nan=False)


def test_balance_rejects_missing_stream_and_nonfinite_power():
    doc = solved_unit("expander", {"in": argon(450, 4 * P0)}, {"out": argon(300)}, {"power": float("inf")})
    result = exergy_balance(doc, {})
    assert not result["ok"] and result["issues"][-1]["code"] == "out_of_range"
    json.dumps(result, allow_nan=False)
    del doc["results"]["streams"]["out"]
    result = exergy_balance(doc, {})
    assert not result["ok"] and result["issues"][-1]["code"] == "missing_spec"
    json.dumps(result, allow_nan=False)


def test_the_app_gets_the_balance_and_the_stream_exergy_in_one_answer():
    """T251, T252 in the app: the runtime answer repeats the engine's balance and stream values."""
    from opd_engine.runtime import exergy_json

    path = Path(__file__).resolve().parents[2] / "examples" / "benzene-toluene-column.opd.json"
    solved = simulate(json.loads(path.read_text(encoding="utf-8")))
    doc = solved["document"]
    request = {"outlets": {"PROD-2": "loss"}, "heat_temperatures": {"T-1": {"condenser_duty": 300, "reboiler_duty": 500}}}
    answer = json.loads(exergy_json(json.dumps(doc), json.dumps(request)))
    assert answer["ok"] is True
    balance = exergy_balance(doc, request)
    for key in ("complete", "units", "outlets", "totals"):
        assert answer["exergy"][key] == json.loads(json.dumps(balance[key]))
    streams = exergy(doc, {})["streams"]
    assert set(answer["exergy"]["streams"]) == set(streams)
    for sid, values in answer["exergy"]["streams"].items():
        assert "chemical_components" not in values
        assert values["total"] == streams[sid]["total"]
    bad = json.loads(exergy_json(json.dumps(doc), json.dumps({"outlets": {"PROD-2": "vented"}})))
    assert bad["ok"] is False and bad["issues"][-1]["code"] == "invalid_option"
    unsolved = json.loads(exergy_json(json.dumps({**doc, "results": None}), "{}"))
    assert unsolved["ok"] is False and unsolved["issues"][0]["code"] == "utilities_need_results"
