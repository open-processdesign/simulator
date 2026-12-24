"""Pumps, compressors and valves with their curves, and the header with lines (T460 to T462, T467, T468)."""

import math

import pytest

from opd_engine.runtime import simulate
from test_unit_models import CURVE, manifold, rated_compressor, rated_pump, rated_valve, solved
from test_units_t09 import N2, WATER, one_unit, q, st

G = 9.80665


def codes(doc):
    return {i["code"] for i in simulate(doc)["issues"]}


# ---- pump (T461)


def test_pump_runs_on_its_curve_and_is_the_pump_unit_there():
    """At a point of the curve: 108 m³/h, 37 m, 76 %, NPSH 3.2 m."""
    probe, _, _ = solved(rated_pump())
    values, states, result = solved(rated_pump(0.03 * 0.03 / probe["flow_per_pump"]))
    assert values["flow_per_pump"] == pytest.approx(0.03) and values["pump_head"] == pytest.approx(37) and values["efficiency"] == pytest.approx(0.76) and values["npsh_required"] == pytest.approx(3.2)
    rho = values["pressure_increase"] / G / 37
    assert values["power"] == pytest.approx(rho * G * 0.03 * 37 / 0.76)
    plain = rated_pump(0.03 * 0.03 / probe["flow_per_pump"])
    plain["units"][0].update(type="pump", options={}, specs={"pressure_increase": q(values["pressure_increase"], "Pa"), "efficiency": q(0.76, "1")})
    other, there, _ = solved(plain)
    assert other["power"] == pytest.approx(values["power"], rel=1e-9) and there["out"]["temperature"]["value"] == pytest.approx(states["out"]["temperature"]["value"], abs=1e-6)
    # 1.5 bar over water that boils at 0.032 bar: (1.5e5 − 3170)/(ρ g)
    assert values["npsh_available"] == pytest.approx((1.5e5 - 3170) / rho / G, rel=0.005)
    assert "rated_pump_cavitation" not in {i["code"] for i in result["issues"]}
    assert "rated_pump_cavitation" in codes(rated_pump(P=1.5e4))


def test_speed_for_a_pressure_follows_the_affinity_laws():
    """With n = 1.2: 1.2 × 108 m³/h at 1.44 × 37 m."""
    base, _, _ = solved(rated_pump())
    scale = 0.03 / base["flow_per_pump"]
    fast, states, _ = solved(rated_pump(0.036 * scale, speed_ratio=q(1.2, "1")))
    assert fast["pump_head"] == pytest.approx(1.44 * 37)
    back, _, _ = solved(rated_pump(0.036 * scale, pressure=states["out"]["pressure"]))
    assert back["speed_ratio"] == pytest.approx(1.2, rel=1e-6) and back["power"] == pytest.approx(fast["power"], rel=1e-6)


def test_pumps_side_by_side_and_in_a_row():
    one, _, _ = solved(rated_pump())
    double, _, _ = solved(rated_pump(0.06, pumps_parallel=q(2, "1")))
    row, _, _ = solved(rated_pump(pumps_series=q(3, "1")))
    assert double["pressure_increase"] == pytest.approx(one["pressure_increase"]) and double["power"] == pytest.approx(2 * one["power"])
    assert row["pressure_increase"] == pytest.approx(3 * one["pressure_increase"]) and row["power"] == pytest.approx(3 * one["power"])


def test_pump_problems():
    assert "curve_flow_range" in codes(rated_pump(0.06)) and "curve_no_speed" in codes(rated_pump(pressure=q(1e7, "Pa")))
    assert "pump_curve_points" in codes(rated_pump(curve=CURVE[:2])) and "pump_curve_points" in codes(rated_pump(curve=None))
    bare = [{k: r[k] for k in ("flow", "head")} for r in CURVE]
    assert "curve_efficiency" in codes(rated_pump(curve=bare)) and solved(rated_pump(curve=bare, efficiency=q(0.6, "1")))[0]["efficiency"] == 0.6
    assert "pump_off_best_point" in codes(rated_pump(0.013))


# ---- compressor (T462)


def test_compressor_on_its_map_is_the_polytropic_unit():
    """Flow and head of a point of the 10 500 rpm line: 5000 m³/h, 15 500 m, 74 %."""
    values, states, _ = solved(rated_compressor(5000, speed=q(10500, "1")))
    assert values["polytropic_head"] == pytest.approx(15500 * G, rel=1e-6) and values["efficiency"] == pytest.approx(0.74, rel=1e-6)
    plain = rated_compressor(5000)
    plain["units"][0].update(type="polytropic_compressor", options={}, specs={"pressure": states["out"]["pressure"], "efficiency": q(0.74, "1")})
    other, there, _ = solved(plain)
    assert values["power"] == pytest.approx(other["power"], rel=1e-4) and states["out"]["temperature"]["value"] == pytest.approx(there["out"]["temperature"]["value"], abs=0.01)
    # ideal gas: ln(P2/P1) = ln(1 + w (n − 1)/(n R T)) n/(n − 1), with (n − 1)/n = R/(cp η)
    cp, R = 29.2, 8.314462618
    k = R / cp / 0.74
    assert states["out"]["pressure"]["value"] / 5e5 == pytest.approx((1 + k * 15500 * G * 0.0280134 / R / 300) ** (1 / k), rel=2e-3)


def test_compressor_finds_the_speed():
    fast, states, _ = solved(rated_compressor())
    back, _, _ = solved(rated_compressor(pressure=states["out"]["pressure"]))
    assert back["speed"] == pytest.approx(9000, rel=1e-4) and back["power"] == pytest.approx(fast["power"], rel=1e-4)


def test_compressor_below_surge_recycles_and_cools():
    values, states, result = solved(rated_compressor(2500))
    assert values["recycle_flow"] == pytest.approx(values["surge_flow"] - values["inlet_flow"]) and values["recycle_flow"] > 0 and values["duty"] < 0
    assert values["power"] * (1 - values["inlet_flow"] / values["surge_flow"]) == pytest.approx(-values["duty"], rel=1e-6)
    assert abs(result["document"]["results"]["balance"]["units"]["U"]["energy_error"]["value"]) < 1e-9
    assert "compressor_map_surge" in {i["code"] for i in result["issues"]}


def test_compressor_problems():
    assert "compressor_map_choke" in codes(rated_compressor(8000)) and "compressor_map_speed" in codes(rated_compressor(speed=q(20000, "1")))
    assert "compressor_map_head_low" in codes(rated_compressor(pressure=q(5e6, "Pa"))) and "compressor_map_gas_data" in codes(rated_compressor(speed=q(9000, "1"), map_temperature=q(300, "K")))
    doc = rated_compressor()
    doc["units"][0]["options"] = {}
    assert "compressor_map_points" in codes(doc)


# ---- control valve (T467, T468)


def test_valve_of_iec_60534_example_1():
    """Water at 90 °C, 360 m³/h, 680 to 220 kPa, globe valve of 150 mm with F_L 0.90: Kv 165 m³/h."""
    doc = rated_valve(T=363.15, P=680e3, flow=0.1 * 965.4 / 0.01801528, pressure=q(220e3, "Pa"), valve_size=q(0.15, "m"), valve_kv_full=q(200 / 3600, "m3/s"))
    values, _, result = solved(doc)
    volume = 0.1 / values["valve_kv"]  # the engine's own density of water enters Kv as Q √ρ
    assert values["valve_kv"] * 3600 == pytest.approx(165, rel=0.015), volume
    assert values["opening"] == pytest.approx(1 + math.log(values["valve_kv"] * 3600 / 200) / math.log(50))
    # F_F = 0.96 − 0.28 √(70.1/22 120), ΔP_choked = 0.81 (680 − F_F 70.1) kPa
    assert values["choked_drop"] == pytest.approx(0.81 * (680e3 - (0.96 - 0.28 * math.sqrt(70.1 / 22064)) * 70.1e3), rel=0.01)
    assert values["cavitation_index"] == pytest.approx((680 - 70.1) / 460, rel=0.01)
    assert not {i["code"] for i in result["issues"]} & {"rated_valve_choked", "rated_valve_flashing"}


def test_gas_valve_of_iec_60534_example_3():
    """CO₂ at 433 K, 3800 m³/h (0 °C, 1 atm), 680 to 310 kPa, F_L 0.85, F_d 0.42, x_T 0.60: Kv 72.6 with 80 and 100 mm pipe; here both have 80 mm."""
    carbon = [{"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9"}]
    doc = rated_valve(T=433.0, P=680e3, flow=3800 / 3600 * 101325 / 8.314462618 / 273.15, comps=carbon, fractions={"co2": 1}, pressure=q(310e3, "Pa"), valve_size=q(0.05, "m"), valve_diameter=q(0.08, "m"),
                      valve_kv_full=q(100 / 3600, "m3/s"), valve_fl=q(0.85, "1"), valve_fd=q(0.42, "1"), valve_xt=q(0.60, "1"))
    assert solved(doc)[0]["valve_kv"] * 3600 == pytest.approx(72.6, rel=0.03)


@pytest.mark.parametrize("kind", ["equal_percentage", "linear"])
@pytest.mark.parametrize("gas", [False, True])
def test_opening_gives_the_pressure_back(kind, gas):
    fluid = {"comps": N2, "fractions": {"n2": 1}, "flow": 30, "package": "IDEAL"} if gas else {}
    values, _, _ = solved(rated_valve({"characteristic": kind}, **fluid, pressure=q(5e5, "Pa")))
    assert 0 < values["opening"] < 1
    back, states, _ = solved(rated_valve({"characteristic": kind}, **fluid, opening=q(values["opening"], "1")))
    assert states["out"]["pressure"]["value"] == pytest.approx(5e5, abs=5)


def test_valve_warnings():
    hot = {"T": 363.15, "P": 3e5, "flow": 2000}
    found = codes(rated_valve(**hot, pressure=q(5e4, "Pa")))
    assert {"rated_valve_flashing", "rated_valve_choked"} <= found
    assert "rated_valve_cavitation" in codes(rated_valve(pressure=q(3e5, "Pa"), cavitation_limit=q(2.5, "1"))) and "rated_valve_cavitation" not in codes(rated_valve(pressure=q(3e5, "Pa"), cavitation_limit=q(1.5, "1")))
    assert "rated_valve_full_open" in codes(rated_valve(flow=9000)) and "rated_valve_nearly_shut" in codes(rated_valve(flow=20))
    assert "rated_valve_relative_capacity" in codes(rated_valve(pressure=q(5e5, "Pa"), valve_size=q(0.02, "m"), valve_kv_full=q(0.1, "m3/s")))


def test_valve_problems():
    assert "rated_valve_small" in codes(rated_valve(flow=9000, opening=q(0.5, "1"))) and "rated_valve_pressure" in codes(rated_valve(pressure=q(7e5, "Pa")))
    assert "rated_valve_two_phase" in codes(one_unit({"id": "U", "type": "rated_valve", "specs": {"pressure": q(1e5, "Pa"), "valve_kv_full": q(0.01, "m3/s"), "valve_size": q(0.05, "m")}}, WATER,
                                                     {"in": {"pressure": q(3e5, "Pa"), "vapor_fraction": q(0.5, "1"), "molar_flow": q(1, "mol/s"), "mole_fractions": {"water": 1}}}, ["out"]))


# ---- header with lines (T460)


def test_manifold_shares_the_flow_by_the_pressures():
    """Turbulent lines of 100 and 200 m: the header pressure closes both line equations and the total flow."""
    from fluids.friction import friction_factor

    values, states, result = solved(manifold())
    m = [states[f"out{k}"]["mass_flow"]["value"] for k in (1, 2)]
    assert sum(m) == pytest.approx(1500 * 0.0180153, rel=1e-5) and values["split_out1"] + values["split_out2"] == pytest.approx(1)
    assert values["throttled_pressure"] == pytest.approx(4e5 - values["header_pressure"])
    area = math.pi * 0.0025
    for k, (flow, end, length) in enumerate(((m[0], 1.5e5, 100), (m[1], 1.2e5, 200)), start=1):
        rho = flow / area / values[f"line_velocity_out{k}"]
        f = friction_factor(Re=flow * 0.1 / area / 8.9e-4, eD=4.6e-4)
        assert values["header_pressure"] - end == pytest.approx(f * length / 0.1 * rho * values[f"line_velocity_out{k}"] ** 2 / 2, rel=5e-3)
        assert states[f"out{k}"]["pressure"]["value"] == end


def test_manifold_with_gas_and_two_feeds():
    values, states, _ = solved(manifold((3e5, 3e5), 2, "IDEAL", st(300, 6e5, 40, {"n2": 1})))
    assert states["out1"]["molar_flow"]["value"] == pytest.approx(80 * values["split_out1"], rel=1e-9) and values["split_out1"] / values["split_out2"] == pytest.approx(math.sqrt(2), rel=0.03)


def test_manifold_limits():
    shut, states, result = solved(manifold((3.9e5, 1e5), line_loss_out1=q(0, "1")))
    assert states["out1"]["molar_flow"]["value"] == 0 and "manifold_line_shut" in {i["code"] for i in result["issues"]}
    assert "manifold_pressure" in codes(manifold((3.9e5, 3.8e5))) and "manifold_pressure" in codes(manifold((5e5, 6e5)))
    doc = manifold()
    del doc["units"][0]["specs"]["line_length_out2"]
    assert "missing_spec" in codes(doc)


def test_machines_with_curves_are_costed_like_the_plain_ones():
    from opd_engine.runtime import costing

    for doc, kind in ((rated_pump(), "centrifugal_pump"), (rated_compressor(), "compressor")):
        answer = costing(simulate(doc)["document"], {})
        assert any(kind in row["equipment"] for row in answer["equipment"]), answer
