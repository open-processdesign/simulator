"""Flow meters, pipe transients and the steam-jet ejector (T459, T465, T466)."""

import math

import pytest

from opd_engine.calc import run
from opd_engine.calc.steam_ejector import TORR

G = 9.80665


def solved(tool, request):
    out = run(tool, None, request)
    assert out["ok"], out["issues"]
    return {k: v["value"] for k, v in out["values"].items()}, out


def codes(tool, request):
    return [i.code for i in run(tool, None, request)["issues"]]


# ---- flow meters (T466)

OIL = {"meter": "orifice", "taps": "corner", "fluid": "liquid", "pipe_diameter": 0.1541, "bore": 0.0566, "pressure_difference": 93200.0, "inlet_pressure": 5e5, "density": 878.0, "viscosity": 0.0041}


def test_oil_orifice_of_geankoplis():
    """Transport Processes and Unit Operations, example 3.2-2: 0.02257 m³/s with C = 0.61. The equation of ISO 5167 gives C = 0.60."""
    v, out = solved("flow_meter", {**OIL, "discharge_coefficient": 0.61})
    assert v["volume_flow"] == pytest.approx(0.02257, rel=1e-3) and v["expansibility"] == 1 and not out["issues"]
    own, _ = solved("flow_meter", OIL)
    assert own["discharge_coefficient"] == pytest.approx(0.60, abs=0.005) and own["volume_flow"] == pytest.approx(0.02257, rel=0.025)


@pytest.mark.parametrize("meter", ["orifice", "nozzle", "venturi_machined", "venturi_cast", "venturi_welded"])
@pytest.mark.parametrize("fluid", ["liquid", "gas"])
def test_the_three_unknowns_agree(meter, fluid):
    base = {"meter": meter, "fluid": fluid, "pipe_diameter": 0.2, "inlet_pressure": 6e5, "density": 7.0 if fluid == "gas" else 990.0, "viscosity": 1.8e-5 if fluid == "gas" else 6e-4, **({"isentropic_exponent": 1.4} if fluid == "gas" else {})}
    v, out = solved("flow_meter", {**base, "bore": 0.11, "pressure_difference": 3e4})
    by_drop, _ = solved("flow_meter", {**base, "solve_for": "pressure_difference", "bore": 0.11, "mass_flow": v["mass_flow"]})
    by_bore, _ = solved("flow_meter", {**base, "solve_for": "bore", "pressure_difference": 3e4, "mass_flow": v["mass_flow"]})
    assert by_drop["pressure_difference"] == pytest.approx(3e4, rel=1e-6) and by_bore["bore"] == pytest.approx(0.11, rel=1e-7)
    assert v["mass_flow"] == pytest.approx(v["discharge_coefficient"] * v["expansibility"] / math.sqrt(1 - v["beta"] ** 4) * math.pi / 4 * 0.11**2 * math.sqrt(2 * base["density"] * 3e4), rel=1e-9)
    assert (v["expansibility"] < 1) == (fluid == "gas") and 0 < v["lasting_loss"] < 3e4 and not out["issues"]
    if meter != "orifice":
        assert v["lasting_loss"] < solved("flow_meter", {**base, "meter": "orifice", "bore": 0.11, "pressure_difference": 3e4})[0]["lasting_loss"]


def test_flow_meter_limits():
    assert codes("flow_meter", {**OIL, "bore": 0.0100}) == ["meter_outside_range"] and codes("flow_meter", {**OIL, "viscosity": 10.0}) == ["meter_outside_range"]
    assert codes("flow_meter", {**OIL, "bore": 0.2}) == ["meter_bore"] and codes("flow_meter", {**OIL, "pressure_difference": 6e5}) == ["meter_pressure"]
    assert codes("flow_meter", {**OIL, "solve_for": "bore", "mass_flow": 1e5}) == ["meter_no_solution"]
    gas = {**OIL, "fluid": "gas", "density": 6.0, "viscosity": 1.8e-5}
    assert codes("flow_meter", gas) == ["missing_spec"] and codes("flow_meter", {**gas, "isentropic_exponent": 1.4, "pressure_difference": 1.6e5}) == ["meter_outside_range"]


# ---- pipe transients (T459)

LINE = {"service": "liquid", "length": 1000.0, "diameter": 0.5, "roughness": 0.0, "density": 1000.0, "viscosity": 1e-12, "velocity": 1.0, "reservoir_head": 200.0, "wave_speed": 1000.0, "closure_time": 0.0, "time": 8.0}


def test_sudden_closure_without_friction_is_a_square_wave():
    """Joukowsky: a V/g, above and below the reservoir head, with a period of 4 L/a."""
    v, out = solved("pipe_transient", {**LINE, "velocity": 0.5})
    rise = 500 / G
    assert v["joukowsky_head"] == pytest.approx(rise) and v["highest_head"] == pytest.approx(200 + rise, abs=0.2) and v["lowest_head"] == pytest.approx(200 - rise, abs=0.2) and v["reflection_time"] == pytest.approx(2)
    t, H = out["columns"]["time"]["values"], out["columns"]["valve_head"]["values"]
    for when, sign in ((1.0, 1), (3.0, -1), (5.0, 1), (7.0, -1)):
        assert H[min(range(len(t)), key=lambda k: abs(t[k] - when))] == pytest.approx(200 + sign * rise, abs=0.2)
    assert abs(v["volume_error"]) < 1e-6


@pytest.mark.parametrize(("velocity", "measured", "calculated"), [(0.1, 45.8, 45.8), (0.3, 71.9, 73.1)])
def test_measured_water_hammer_of_adelaide(velocity, measured, calculated):
    """Copper pipe of 37.23 m and 22.1 mm, a = 1319 m/s, 32 m in the tank, valve shut within 9 ms (Bergant, Simpson and Vítkovský): highest head at the
    valve measured and calculated with the method of characteristics, both as given in Strojniški vestnik (2025), doi 10.5545/sv-jme.2024.1179, CC BY 4.0."""
    v, _ = solved("pipe_transient", {"service": "liquid", "length": 37.23, "diameter": 0.0221, "roughness": 0.0, "density": 999.0, "viscosity": 1.13e-3, "velocity": velocity, "reservoir_head": 32.0, "wave_speed": 1319.0,
                                    "closure_time": 0.009, "time": 0.2})
    assert v["highest_head"] == pytest.approx(calculated, rel=0.011) and v["highest_head"] == pytest.approx(measured, rel=0.01)


def test_wave_speed_and_slow_closure():
    """Steel pipe: a = √(K/ρ)/√(1 + K D/(E e)); a closure of many reflections gives the rigid-column rise ρ L ΔV/t."""
    v, _ = solved("pipe_transient", {**LINE, "wave_speed": None, "bulk_modulus": 2.2e9, "wall_modulus": 2e11, "wall_thickness": 0.01, "time": 1.0})
    assert v["wave_speed"] == pytest.approx(math.sqrt(2.2e6 / (1 + 2.2e9 * 0.5 / 2e9)))
    slow, _ = solved("pipe_transient", {**LINE, "closure_time": 60.0, "time": 70.0, "velocity": 0.2})
    assert slow["highest_head"] - 200 < 0.1 * slow["joukowsky_head"] and slow["highest_head"] > 200
    assert abs(slow["volume_error"]) < 1e-6


def test_friction_brings_the_water_to_rest():
    v, out = solved("pipe_transient", {**LINE, "viscosity": 1e-3, "roughness": 1e-3, "velocity": 2.0, "diameter": 0.1, "reservoir_head": 1000.0, "time": 60.0})
    H = out["columns"]["valve_head"]["values"]
    assert max(H[-60:]) - min(H[-60:]) < 0.35 * (max(H[:100]) - min(H[:100])) and v["steady_valve_head"] < 1000
    assert v["volume_error"] == pytest.approx(0, abs=0.03)
    assert "transient_line_packing" in {i.code for i in out["issues"]}


GAS = {"service": "gas", "length": 50000.0, "diameter": 0.4, "roughness": 4.6e-5, "inlet_pressure": 6e6, "mass_flow": 20.0, "new_flow": 30.0, "temperature": 288.0, "molar_mass": 0.017, "compressibility": 0.88, "viscosity": 1.1e-5, "time": 4e5}


def test_gas_line_goes_from_one_steady_state_to_the_other():
    v, out = solved("pipe_transient", GAS)
    assert v["end_outlet_pressure"] == pytest.approx(v["steady_outlet_pressure"], rel=1e-3) and v["start_outlet_pressure"] > v["end_outlet_pressure"]
    from fluids.friction import friction_factor

    f = friction_factor(Re=120 / math.pi / 0.4 / 1.1e-5, eD=4.6e-5 / 0.4)
    c2 = 0.88 * 8.314462618 * 288 / 0.017
    assert v["steady_outlet_pressure"] == pytest.approx(math.sqrt(36e12 - f * 50000 * c2 * 900 / 0.4 / (math.pi * 0.04) ** 2), rel=1e-6)
    # gas stored in steady flow: (A L/c²) · 2/3 (P1³ − P2³)/(P1² − P2²)
    ends = 6e6, v["start_outlet_pressure"]
    assert v["start_inventory"] == pytest.approx(math.pi * 0.04 * 50000 / c2 * 2 / 3 * (ends[0] ** 3 - ends[1] ** 3) / (ends[0] ** 2 - ends[1] ** 2), rel=1e-3)
    assert abs(v["volume_error"]) < 1e-9 and out["columns"]["inflow"]["values"][-1] == pytest.approx(30, rel=1e-3) and out["columns"]["inflow"]["values"][0] == pytest.approx(20, rel=1e-2)


def test_shut_outlet_packs_the_line_at_the_right_rate():
    """At first the outlet cannot tell the inlet: the inventory rises by what comes in, and in the end the line stands at the inlet pressure."""
    v, out = solved("pipe_transient", {**GAS, "new_flow": 0.0})
    assert v["end_outlet_pressure"] == pytest.approx(6e6, rel=1e-3)
    _, out = solved("pipe_transient", {**GAS, "new_flow": 0.0, "time": 600.0})
    t, stored, inflow = (out["columns"][k]["values"] for k in ("time", "inventory", "inflow"))
    assert (stored[1] - stored[0]) / (t[1] - t[0]) == pytest.approx((inflow[0] + inflow[1]) / 2, rel=0.02)


def test_transient_problems():
    assert codes("pipe_transient", {**GAS, "new_flow": 200.0})[0] == "transient_gas_empty" and codes("pipe_transient", {**GAS, "mass_flow": 200.0}) == ["transient_gas_start"]
    assert codes("pipe_transient", {**LINE, "velocity": 3.0}) == ["transient_column_separation"] and codes("pipe_transient", {**LINE, "time": 1e5}) == ["transient_too_long"]
    assert codes("pipe_transient", {**LINE, "wave_speed": None}) == ["missing_spec"] and codes("pipe_transient", {**LINE, "viscosity": 1.0, "diameter": 0.01}) == ["transient_reservoir_low"]


# ---- steam-jet ejector (T465)


def test_ejector_of_chen_and_sun():
    """Their design example: 12 Torr to 36 Torr, Mach 4.35: motive steam 2.52 bar, 1.2 g/s for 0.45 g/s, nozzle of 2.0 mm in a throat of 17.8 mm."""
    _, out = solved("steam_ejector", {"suction_pressure": 12 * TORR, "suction_flow": 4.5e-4, "discharge_pressure": 36 * TORR})
    row = next(r for r in out["tables"]["ejectors"]["rows"] if r[0] == 4.35)
    assert row[1] == pytest.approx(2.52e5, rel=0.005) and row[3] == pytest.approx(1.2e-3, rel=0.02) and row[4] == pytest.approx(0.0020, rel=0.05) and row[5] == pytest.approx(0.0178, rel=0.05)


@pytest.mark.parametrize(("mach", "entrained"), [(2.70, 0.15), (4.35, 0.35), (5.00, 0.40)])
def test_ejector_entrainment_stated_in_the_text(mach, entrained):
    """At a compression ratio of 3.2; the Mach 2.70 ejector reaches 200 Torr over 10 Torr at 27.4 Torr."""
    _, out = solved("steam_ejector", {"suction_pressure": 10 * TORR, "suction_flow": 1e-3, "discharge_pressure": 32 * TORR})
    assert next(r for r in out["tables"]["ejectors"]["rows"] if r[0] == mach)[2] == pytest.approx(entrained, abs=0.005)
    _, low = solved("steam_ejector", {"suction_pressure": 10 * TORR, "suction_flow": 1e-3, "discharge_pressure": 27.4 * TORR})
    assert low["tables"]["ejectors"]["rows"][0][1] == pytest.approx(200 * TORR, rel=0.005)


def test_ejector_limits():
    base = {"suction_pressure": 1300.0, "suction_flow": 1e-3, "discharge_pressure": 4000.0}
    assert codes("steam_ejector", {**base, "discharge_pressure": 1e5}) == ["ejector_ratio"] and codes("steam_ejector", {**base, "discharge_pressure": 1000.0}) == ["ejector_pressures"]
    assert codes("steam_ejector", {**base, "suction_pressure": 13000.0, "discharge_pressure": 40000.0}) == ["ejector_suction_range"]
