"""T1554 controls and internal comparisons. Reference scope and limits are in D1067."""

import json
from pathlib import Path

import pytest

from opd_engine.adapters.reference import ReferenceAdapter
from test_recycle import BT, FEED_STATE, doc, flow, mixer_splitter_loop, q, run, s


DUTY = {"rel": 1e-7, "abs": 1e-5}
TEMPERATURE = {"abs": 1e-6, "rel": 0}
FLOW = {"rel": 1e-7, "abs": 1e-8}
PHASE = {"abs": 1e-7, "rel": 0}
PRESSURE = {"abs": 1e-6, "rel": 1e-7}
PURDUE_SATURATION_LIMIT = 1.005  # K, fixed before running the comparison


def single(kind, specs, state=None, components=None, package="PR"):
    d = doc(
        [{"id": "FEED", "type": "feed"}, {"id": "U", "type": kind, "specs": specs},
         {"id": "P", "type": "product"}],
        [s("in", "FEED", "out", "U", "in", state or FEED_STATE), s("out", "U", "out", "P", "in")],
        package,
    )
    if components:
        d["components"] = components
    return d


def value(results, category, id_, field):
    return results[category][id_][field]["value"]


def refusal(d, target, code, *details):
    result = ReferenceAdapter().simulate(d)
    assert not result.converged
    issue = next(i for i in result.issues if i.target.id == target and i.code == code)
    for detail in details:
        assert detail in issue.params["detail"]


@pytest.mark.parametrize("pure", [False, True])
@pytest.mark.parametrize(("name", "offset", "vf"), [
    ("subcooling", 5, 0), ("superheat", 5, 1),
    ("temperature_change", -10, None), ("temperature_change", 10, None),
    ("subcooling", 0, 0), ("superheat", 0, 1),
])
def test_heater_and_cooler_outlet_modes(pure, name, offset, vf):
    state = {**FEED_STATE, "temperature": q(410 if name == "subcooling" else 300, "K"),
             "mole_fractions": {"benzene": 1} if pure else FEED_STATE["mole_fractions"]}
    pressure = {"pressure_drop": q(1325, "Pa")}
    d = single("heater", {**pressure, name: q(offset, "K")}, state, BT[:1] if pure else BT)
    results, _ = run(d)
    T = value(results, "streams", "out", "temperature")
    duty = value(results, "units", "U", "duty")
    assert value(results, "units", "U", name) == offset
    assert any(step["key"] == f"heater.{name}" for step in results["traces"]["U"]["steps"])
    h_in = value(results, "streams", "in", "molar_enthalpy")
    h_out = value(results, "streams", "out", "molar_enthalpy")
    assert duty == pytest.approx(flow(results, "out") * (h_out - h_in), **DUTY)
    if vf is None:
        assert T == pytest.approx(300 + offset, **TEMPERATURE)
        assert duty * offset > 0
    else:
        sat = single("heater", {**pressure, "vapor_fraction": q(vf, "1")}, state, d["components"])
        saturated, _ = run(sat)
        T_sat = value(saturated, "streams", "out", "temperature")
        assert T == pytest.approx(T_sat + (-offset if vf == 0 else offset), **TEMPERATURE)
        assert value(results, "streams", "out", "vapor_fraction") == pytest.approx(vf, **PHASE)
        if offset == 0:
            assert duty == pytest.approx(value(saturated, "units", "U", "duty"), **DUTY)
            return
    d["units"][1]["specs"] = {**pressure, "temperature": q(T, "K")}
    fixed, _ = run(d)
    assert duty == pytest.approx(value(fixed, "units", "U", "duty"), **DUTY)


@pytest.mark.parametrize("name", ["subcooling", "superheat"])
def test_saturation_refusals(name):
    refusal(single("heater", {name: q(-1, "K")}), "U", "out_of_range")
    refusal(single("heater", {name: q(5, "K"), "temperature": q(300, "K")}), "U", "conflicting_specs")
    refusal(single("heater", {name: q(5, "K"), "pressure": q(5e7, "Pa")}),
            "U", "calculation_failed", "point", "Pa")
    air = [{"id": "nitrogen", "name": "Nitrogen", "cas": "7727-37-9"},
           {"id": "oxygen", "name": "Oxygen", "cas": "7782-44-7"}]
    state = {**FEED_STATE, "mole_fractions": {"nitrogen": 0.79, "oxygen": 0.21}}
    refusal(single("heater", {name: q(5, "K"), "pressure": q(1e7, "Pa")}, state, air),
            "U", "calculation_failed", "point")
    solids = {**FEED_STATE, "molar_flow": q(0, "mol/s"), "solids": {"sand": {"mass_flow": 1}}}
    refusal(single("heater", {name: q(5, "K")}, solids), "U", "calculation_failed", "point")


def test_impossible_temperature_change():
    refusal(single("heater", {"temperature_change": q(-300, "K")}), "U", "out_of_range")


def test_purdue_saturated_condenser_state():
    # T1531, Purdue ME 200 HW36 solution, states 2 and 3. Flow is an arbitrary unit basis.
    state = {"temperature": q(313.55, "K"), "pressure": q(700000, "Pa"),
             "molar_flow": q(1, "mol/s"), "mole_fractions": {"r134a": 1}}
    components = [{"id": "r134a", "name": "R-134a", "cas": "811-97-2"}]
    d = single("heater", {"subcooling": q(0, "K")}, state, components, "PRSV")
    results, _ = run(d)
    T = value(results, "streams", "out", "temperature")
    assert T == pytest.approx(299.86, abs=PURDUE_SATURATION_LIMIT, rel=0)


def splitter(specs, state=None):
    d = single("splitter", specs, state)
    d["units"].append({"id": "Q", "type": "product"})
    d["streams"].append(s("open", "U", "rest", "Q", "in"))
    return d


@pytest.mark.parametrize(("field", "unit", "rate"), [
    ("molar_flow", "mol/s", 20), ("mass_flow", "kg/s", 2),
])
def test_splitter_rate_balance(field, unit, rate):
    results, _ = run(splitter({f"{field}_out": q(rate, unit)}))
    assert value(results, "streams", "out", field) == pytest.approx(rate, **FLOW)
    assert value(results, "units", "U", f"{field}_out") == rate
    assert results["traces"]["U"]["steps"][0]["key"] == f"splitter.{field}"
    for quantity in ("molar_flow", "mass_flow"):
        a, b, feed = [value(results, "streams", port, quantity) for port in ("out", "open", "in")]
        assert a + b == pytest.approx(feed, **FLOW)
    for name in ("temperature", "pressure", "molar_enthalpy", "mole_fractions"):
        streams = results["streams"]
        assert streams["out"][name] == streams["open"][name] == streams["in"][name]


def test_splitter_rate_refusals_and_zero_feed():
    refusal(splitter({"molar_flow_out": q(120, "mol/s")}), "U", "calculation_failed", "120 mol/s", "100 mol/s")
    refusal(splitter({"molar_flow_out": q(20, "mol/s"), "molar_flow_rest": q(80, "mol/s")}),
            "U", "calculation_failed", "2 of 2", "100 mol/s")
    refusal(splitter({"mass_flow_out": q(-1, "kg/s")}), "U", "invalid_split")
    refusal(splitter({"mass_flow_out": q(1, "mol/s")}), "U", "non_si_unit")
    refusal(splitter({"mass_flow_out": q(1, "kg/s"), "split_rest": q(0.5, "1")}), "U", "unknown_spec")
    state = {**FEED_STATE, "molar_flow": q(0, "mol/s")}
    results, _ = run(splitter({"mass_flow_out": q(2, "kg/s")}, state))
    assert flow(results, "out") == flow(results, "open") == 0
    slurry = {**FEED_STATE, "solids": {"sand": {"mass_flow": 1}}}
    refusal(splitter({"mass_flow_out": q(1, "kg/s")}, slurry), "U", "calculation_failed", "solids")


def test_splitter_rate_in_recycle():
    d = mixer_splitter_loop(0.2)
    d["units"][2]["specs"] = {"molar_flow_back": q(20, "mol/s")}
    results, _ = run(d, recycle_method="direct")
    assert flow(results, "S3") == pytest.approx(20, **FLOW)
    assert flow(results, "S2") == pytest.approx(120, **FLOW)
    assert flow(results, "S4") == pytest.approx(100, **FLOW)
    assert value(results, "units", "SP", "split_back") == pytest.approx(1 / 6, **FLOW)


def test_splitter_rate_in_recycle_with_starting_values():
    d = mixer_splitter_loop(0.2)
    d["units"][2]["specs"] = {"molar_flow_back": q(120, "mol/s")}
    d["streams"][2]["state"] = {**FEED_STATE, "molar_flow": q(120, "mol/s")}
    results, _ = run(d)
    assert flow(results, "S3") == pytest.approx(120, **FLOW)
    assert flow(results, "S2") == pytest.approx(220, **FLOW)
    assert flow(results, "S4") == pytest.approx(100, **FLOW)


def test_selected_heater_uses_the_same_offset():
    engine = ReferenceAdapter()
    d = single("heater", {"temperature": q(360, "K")})
    prior = engine.simulate(d)
    d["units"][1]["specs"] = {"superheat": q(5, "K")}
    full, _ = run(d)
    selected = engine.simulate_scope(d, ["U"], prior.document, prior.inlet_details)
    assert selected.converged, selected.issues
    results = selected.document["results"]
    assert value(results, "units", "U", "duty") == pytest.approx(value(full, "units", "U", "duty"), **DUTY)
    assert any(step["key"] == "heater.superheat" for step in results["traces"]["U"]["steps"])


def test_legacy_saved_simulator_case():
    path = Path(__file__).resolve().parents[2] / "validation" / "dwsim-mixer-pump-splitter.case.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    results, _ = run(d["document"])
    assert flow(results, "S5") == pytest.approx(20, abs=0.001, rel=0)
    power = value(results, "units", "P-1", "power")
    assert power == pytest.approx(6775.8, rel=0.01)  # original case limit is relative for power


@pytest.mark.parametrize("mode", ["pressure_ratio", "shaft_power"])
def test_pump_spec_matches_existing_pressure(mode):
    common = {"efficiency": q(0.7, "1")}
    reference, _ = run(single("pump", {**common, "pressure": q(405300, "Pa")}))
    power = value(reference, "units", "U", "power")
    spec = q(4, "1") if mode == "pressure_ratio" else q(power, "W")
    results, _ = run(single("pump", {**common, mode: spec}))
    assert value(results, "streams", "out", "pressure") == pytest.approx(405300, **PRESSURE)
    assert value(results, "units", "U", "power") == pytest.approx(power, **DUTY)
    assert value(results, "units", "U", mode) == spec["value"]
    assert results["traces"]["U"]["steps"][0]["key"] == f"pump.{mode}"
    assert value(results, "streams", "out", "temperature") == pytest.approx(
        value(reference, "streams", "out", "temperature"), **TEMPERATURE)


def test_a_pump_that_is_switched_off_passes_the_liquid_unchanged():
    doc = single("pump", {"pressure": q(405300, "Pa")})
    doc["units"][next(k for k, u in enumerate(doc["units"]) if u["id"] == "U")]["options"] = {"switched_off": True}
    results, _ = run(doc)
    for name in ("temperature", "pressure", "molar_flow"):
        inlet = next(s["id"] for s in doc["streams"] if s["to"]["unit"] == "U")
        assert value(results, "streams", "out", name) == value(results, "streams", inlet, name)
    assert value(results, "units", "U", "power") == value(results, "units", "U", "pressure_increase") == 0
    # Without a pressure it can still be switched off; running, it needs one.
    unit = next(u for u in doc["units"] if u["id"] == "U")
    unit["specs"] = {}
    run(doc)
    unit["options"] = {}
    refusal(doc, "U", "missing_spec")


def test_npsh_available_of_water_against_the_steam_table():
    """Water at 20 °C and 1 atm: saturation pressure 2339 Pa and density 998.2 kg/m3 (IAPWS-IF97), so 10.112 m."""
    doc = single("pump", {"pressure_increase": q(1e5, "Pa")},
                 {"temperature": q(293.15, "K"), "pressure": q(101325, "Pa"), "molar_flow": q(10, "mol/s"),
                  "mole_fractions": {"water": 1.0}})
    doc["components"] = [{"id": "water", "name": "water", "cas": "7732-18-5"}]
    doc["thermo"] = {"package": "IAPWS97"}
    unit = next(u for u in doc["units"] if u["id"] == "U")
    assert "npsh_available" not in run(doc)[0]["units"]["U"]
    unit["options"] = {"npsh": True}
    assert value(run(doc)[0], "units", "U", "npsh_available") == pytest.approx((101325 - 2339) / (998.2 * 9.80665), rel=2e-3)


def test_pump_refusals():
    refusal(single("pump", {"pressure_ratio": q(0.5, "1")}), "U", "out_of_range")
    refusal(single("pump", {"shaft_power": q(-1, "W")}), "U", "out_of_range")
    refusal(single("pump", {"shaft_power": q(10, "W"), "pressure_ratio": q(2, "1")}),
            "U", "conflicting_specs")
    refusal(single("pump", {"shaft_power": q(10, "W")},
                   {**FEED_STATE, "molar_flow": q(0, "mol/s")}),
            "U", "calculation_failed", "flowing liquid")
    refusal(single("pump", {"pressure_ratio": q(2, "1")},
                   {**FEED_STATE, "temperature": q(600, "K")}), "U", "pump_vapor_inlet")
