import math

import pytest

from test_reference_adapter import ENGINE, q


def pressure_case(unit, specs, *, component="nitrogen", pressure=100000, temperature=300, flow=10):
    cas = {"nitrogen": "7727-37-9", "water": "7732-18-5"}[component]
    return {
        "format": "opd-flowsheet", "version": "0.1", "name": unit,
        "components": [{"id": component, "name": component, "cas": cas}], "thermo": {"package": "IDEAL"},
        "units": [{"id": "F", "type": "feed"}, {"id": "E", "type": unit, "specs": specs},
                  {"id": "P", "type": "product"}],
        "streams": [
            {"id": "in", "from": {"unit": "F", "port": "out"}, "to": {"unit": "E", "port": "in"},
             "state": {"temperature": q(temperature, "K"), "pressure": q(pressure, "Pa"),
                       "molar_flow": q(flow, "mol/s"), "mole_fractions": {component: 1}}},
            {"id": "out", "from": {"unit": "E", "port": "out"}, "to": {"unit": "P", "port": "in"}},
        ],
    }


def simulate(doc):
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    return result.document["results"]


def test_nitrogen_expansion_recovers_power_and_decreases_temperature():
    doc = pressure_case("expander", {"pressure": q(100000, "Pa"), "efficiency": q(0.8, "1")},
                        pressure=300000, temperature=350)
    result = simulate(doc)
    expected_Ts = 350 * (1 / 3)**(0.4 / 1.4)
    outlet_T = result["streams"]["out"]["temperature"]["value"]
    assert outlet_T == pytest.approx(350 - 0.8 * (350 - expected_Ts), abs=0.6)
    assert result["units"]["E"]["power"]["value"] == pytest.approx(10 * 29.1 * (350 - outlet_T), rel=0.02)


def test_polytropic_compression_matches_ideal_gas_temperature():
    doc = pressure_case("polytropic_compressor", {"pressure": q(400000, "Pa"), "efficiency": q(0.8, "1")})
    result = simulate(doc)
    expected = 300 * 4**(0.4 / (1.4 * 0.8))
    assert result["streams"]["out"]["temperature"]["value"] == pytest.approx(expected, rel=0.008)


def test_intercooled_stages_consume_less_power_and_close_energy_balance():
    specs = {"pressure": q(600000, "Pa"), "efficiency": q(0.85, "1")}
    single = simulate(pressure_case("compressor", specs))
    multi = simulate(pressure_case("multistage_compressor", {**specs, "number_of_stages": q(2, "1"),
                                                            "intercool_temperature": q(300, "K")}))
    a, b = single["units"]["E"], multi["units"]["E"]
    assert 0 < b["power"]["value"] < a["power"]["value"]
    assert b["intercooling_duty"]["value"] > 0
    T = multi["streams"]["out"]["temperature"]["value"]
    assert b["power"]["value"] - b["intercooling_duty"]["value"] == pytest.approx(10 * 29.1 * (T - 300), rel=0.01)


def test_laminar_liquid_pipe_matches_hagen_poiseuille():
    flow, diameter, length = 0.03, 0.01, 10
    doc = pressure_case("pipe", {"pipe_diameter": q(diameter, "m"), "pipe_length": q(length, "m")},
                        component="water", flow=flow, temperature=298.15, pressure=200000)
    result = simulate(doc)
    volume_flow = flow * 0.01801528 / 997
    expected = 128 * 0.000890 * length * volume_flow / (math.pi * diameter**4)
    pipe = result["units"]["E"]
    assert pipe["pressure_drop"]["value"] == pytest.approx(expected, rel=0.04)
    assert pipe["darcy_factor"]["value"] == pytest.approx(64 / pipe["reynolds"]["value"])
    assert result["streams"]["out"]["pressure"]["value"] == pytest.approx(200000 - expected, abs=0.2)


def test_ideal_gas_pipe_matches_the_isothermal_line_equation():
    # T204: an ideal gas expands at constant enthalpy, so at constant T. With a constant friction
    # factor and without the kinetic-energy term, P1² − P2² = G² R T f L / (M D).
    diameter, length, flow = 0.05, 300.0, 10.0  # nitrogen, mol/s
    doc = pressure_case("pipe", {"pipe_diameter": q(diameter, "m"), "pipe_length": q(length, "m")},
                        pressure=500000, flow=flow)
    result = simulate(doc)
    pipe = result["units"]["E"]
    M, R, T = 0.0280134, 8.314462618, 300.0
    G = flow * M / (math.pi * diameter**2 / 4)
    P2 = math.sqrt(500000**2 - G**2 * R * T * pipe["darcy_factor"]["value"] * length / (M * diameter))
    assert result["streams"]["out"]["pressure"]["value"] == pytest.approx(P2, rel=2e-3)
    assert result["streams"]["out"]["temperature"]["value"] == pytest.approx(300.0, abs=1e-6)


def test_rising_liquid_pipe_adds_the_static_head_and_fittings():
    flow, diameter, length, rise = 50.0, 0.05, 40.0, 12.0  # water, mol/s, m
    base = {"pipe_diameter": q(diameter, "m"), "pipe_length": q(length, "m"), "pipe_roughness": q(4.6e-5, "m")}
    plain = simulate(pressure_case("pipe", base, component="water", flow=flow, temperature=298.15, pressure=400000))
    doc = pressure_case("pipe", {**base, "pipe_elevation": q(rise, "m")}, component="water", flow=flow,
                        temperature=298.15, pressure=400000)
    elbow = "Elbow, 90°, Standard (R/D = 1), Flanged/welded"
    doc["units"][1]["options"] = {"fittings": [{"method": "2K", "name": elbow, "count": 3}]}
    climb = simulate(doc)
    a, b = plain["units"]["E"], climb["units"]["E"]
    density = 997.05  # water at 25 °C
    assert b["static_pressure_drop"]["value"] == pytest.approx(density * 9.80665 * rise, rel=3e-3)
    # Hooper 2-K: K = 800/Re + 0.25 (1 + 1/D[in]) for a flanged standard elbow.
    K = 800 / b["reynolds"]["value"] + 0.25 * (1 + 0.0254 / diameter)
    assert b["fittings_k"]["value"] == pytest.approx(3 * K, rel=1e-9)
    velocity = b["velocity"]["value"]
    extra = b["static_pressure_drop"]["value"] + 3 * K * density * velocity**2 / 2
    assert b["pressure_drop"]["value"] == pytest.approx(a["pressure_drop"]["value"] + extra, rel=3e-3)


def test_unknown_fitting_is_refused():
    doc = pressure_case("pipe", {"pipe_diameter": q(0.05, "m"), "pipe_length": q(10, "m")}, component="water")
    doc["units"][1]["options"] = {"fittings": [{"method": "2K", "name": "Wormhole", "count": 1}]}
    assert any(i.code == "invalid_option" for i in ENGINE.validate(doc))


@pytest.mark.parametrize("unit, component", [("pump", "water"), ("compressor", "nitrogen"),
                                             ("polytropic_compressor", "nitrogen"),
                                             ("multistage_compressor", "nitrogen")])
def test_driver_sizing_preserves_the_operating_point(unit, component):
    specs = {"pressure": q(4e5, "Pa")}
    if unit == "multistage_compressor":
        specs.update({"number_of_stages": q(2, "1"), "intercool_temperature": q(300, "K")})
    base = simulate(pressure_case(unit, specs, component=component))
    design = simulate(pressure_case(unit, {**specs, "shaft_design_factor": q(1.25, "1"),
                                          "driver_efficiency": q(0.8, "1")}, component=component))
    normal, rated = base["units"]["E"], design["units"]["E"]
    assert design["streams"]["out"] == base["streams"]["out"]
    assert "rated_shaft_power" not in normal
    assert rated["power"] == normal["power"]
    assert rated["rated_shaft_power"]["value"] == pytest.approx(normal["power"]["value"] * 1.25)
    assert rated["rated_driver_input_power"]["value"] == pytest.approx(normal["power"]["value"] * 1.25 / 0.8)


@pytest.mark.parametrize("factor, efficiency, issue_code", [
    (None, 0.8, "missing_spec"), (0.9, 0.8, "out_of_range"), (1.0, 0.0, "out_of_range"),
    (1.0, 1.1, "out_of_range"),
])
def test_driver_sizing_requires_two_valid_design_parameters(factor, efficiency, issue_code):
    specs = {"pressure": q(4e5, "Pa"), "driver_efficiency": q(efficiency, "1")}
    if factor is not None:
        specs["shaft_design_factor"] = q(factor, "1")
    result = ENGINE.simulate(pressure_case("compressor", specs))
    assert not result.converged
    assert any(issue.code == issue_code for issue in result.issues)


def valve_case(mode, diameter, fl, fd, p_out, xt=None, **feed):
    specs = {"pressure": q(p_out, "Pa"), "valve_diameter": q(diameter, "m"),
             "valve_fl": q(fl, "1"), "valve_fd": q(fd, "1")}
    if xt is not None:
        specs["valve_xt"] = q(xt, "1")
    doc = pressure_case("valve", specs, **feed)
    doc["units"][1]["options"] = {"valve_sizing": mode}
    return doc


def test_water_valve_matches_iec_globe_valve_example():
    # IEC 60534-2-1 example 1: water at 90 °C, 0.1 m³/s, 680 to 220 kPa.
    doc = valve_case("liquid", 0.15, 0.9, 0.46, 220000, component="water",
                     pressure=680000, temperature=363.15, flow=0.1 * 965.4 / 0.01801528)
    result = simulate(doc)
    assert result["units"]["E"]["valve_kv"]["value"] * 3600 == pytest.approx(164.9955, rel=0.015)
    doc["units"][1]["options"] = {}
    plain = simulate(doc)
    assert result["streams"]["out"] == plain["streams"]["out"]
    assert "valve_kv" not in plain["units"]["E"]


def test_gas_valve_matches_choked_nitrogen_flow_equation():
    p1, temperature, flow, xt = 400000, 300.0, 10.0, 0.7
    doc = valve_case("gas", 0.05, 0.9, 0.46, 50000, xt=xt, pressure=p1, temperature=temperature, flow=flow)
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    # IEC turbulent choked gas coefficient with ideal nitrogen, gamma ≈ 1.4 and Y = 2/3.
    q_std_h = flow * 8.314462618 * 273.15 / 101325 * 3600
    expected = q_std_h / (24.6 * p1 / 1000 * (2 / 3)) * math.sqrt(28.0134 * temperature / xt)
    assert result.document["results"]["units"]["E"]["valve_kv"]["value"] * 3600 == pytest.approx(expected, rel=0.01)
    assert any(issue.code == "valve_sizing_choked" for issue in result.issues)


def test_valve_phase_mismatch_only_skips_sizing():
    doc = valve_case("liquid", 0.05, 0.9, 0.46, 50000)
    result = ENGINE.simulate(doc)
    assert result.converged
    assert "valve_kv" not in result.document["results"]["units"]["E"]
    assert any(issue.code == "valve_sizing_phase" for issue in result.issues)
