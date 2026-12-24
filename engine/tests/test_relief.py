"""Relief devices, headers and letting down (T491, T493, T494, T496 to T499)."""

import math

import numpy as np
import pytest

from opd_engine.calc import run
from opd_engine.calc.expansion import Line, Medium, nozzle, omega_flux, quick_gas
from opd_engine.calc.relief import fanno, fanno_inlet
from opd_engine.calc.solved import thermo_of

R, ATM, PSI = 8.314462618, 101325.0, 6894.757293168
CAS = {"nitrogen": "7727-37-9", "oxygen": "7782-44-7", "methane": "74-82-8", "propane": "74-98-6", "butane": "106-97-8", "water": "7732-18-5"}


def document(z, T=300.0, P=1e6, flow=1.0, package="PR"):
    v = lambda value, unit: {"value": value, "unit": unit}
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in z], "thermo": {"package": package},
            "results": {"converged": True, "streams": {"S": {"temperature": v(T, "K"), "pressure": v(P, "Pa"), "mass_flow": v(flow, "kg/s"), "mole_fractions": z}}}}


def ask(tool, doc, **request):
    r = run(tool, doc, {**({"stream": "S"} if doc else {}), **request})
    assert r["ok"], r["issues"]
    return r


def codes(r):
    return {i.code for i in r["issues"]}


def value(r, key):
    return r["values"][key]["value"]


def medium(z, package="PR"):
    return Medium(thermo_of(document(z, package=package)), list(z.values()))


# ---- nozzle
def test_ideal_gas_nozzle():
    m = medium({"nitrogen": 1.0}, "IDEAL")
    start = m.point(T=300.0, P=1e6)
    k = 1.4
    exact = 1e6 * math.sqrt(k * m.M / R / 300) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
    t = nozzle(m, start, ATM)
    assert t.choked and t.flux == pytest.approx(exact, rel=3e-4) and t.point.P == pytest.approx(0.5283e6, rel=1e-3)
    r = 0.8  # not choked
    exact = 1e6 * math.sqrt(m.M / R / 300 * 2 * k / (k - 1) * (r ** (2 / k) - r ** ((k + 1) / k)))
    assert nozzle(m, start, 8e5).flux == pytest.approx(exact, rel=3e-4)


@pytest.mark.parametrize(("rankine", "psi", "printed"), [(450, 100, 0.6793), (450, 500, 0.7137), (600, 100, 0.6701), (600, 500, 0.6830), (600, 1000, 0.7004)])
def test_critical_flow_factor_of_methane(rankine, psi, printed):
    """Table 6 of R. C. Johnson, NASA TM X-52994 (1971): C* = G sqrt(R T0/M)/P0 from the equation of state of Vennix and Kobayashi. Peng and Robinson's
    equation is up to 1.1 % higher here and 2.3 % at 450 °R and 1000 psi, the coldest and densest point of the table."""
    m = medium({"methane": 1.0})
    T, P = rankine / 1.8, psi * PSI
    assert nozzle(m, m.point(T=T, P=P), ATM).flux * math.sqrt(R * T / m.M) / P == pytest.approx(printed, rel=0.012)


def test_liquid_nozzle_is_bernoulli():
    m = medium({"water": 1.0})
    start = m.point(T=300.0, P=1e6)
    t = nozzle(m, start, ATM)
    assert not t.choked and t.flux == pytest.approx(math.sqrt(2 * (1e6 - ATM) / start.v), rel=1e-4)


def test_omega_method():
    """API 520 Part 1, annex C, as repeated by the documentation of `polykin`: crude column overhead, 216,560 kg/h, 5.564 to 2.045 bar."""
    flux, omega, throat = omega_flux(5.564e5, 0.01945, 0.02265, 2.045e5)
    assert omega == pytest.approx(1.482, abs=2e-3) and throat == pytest.approx(3.65e5, rel=2e-3)
    assert 216560 / 3600 / (0.85 * flux) == pytest.approx(2.45e-2, rel=3e-3)


@pytest.mark.parametrize(("z", "P", "x"), [({"water": 1.0}, 1e6, 0.0), ({"water": 1.0}, 5e6, 0.0), ({"propane": 0.5, "butane": 0.5}, 1e6, 0.3)])
def test_flashing_flow_agrees_with_the_omega_method(z, P, x):
    m = medium(z)
    start = m.point(P=P, VF=x)
    start.x = x
    flux, _, throat = omega_flux(P, start.v, m.point(P=0.9 * P, S=start.s).v, ATM)
    t = nozzle(m, start, ATM)
    assert t.flux == pytest.approx(flux, rel=0.01) and t.point.P == pytest.approx(throat, rel=0.02)


def test_subcooled_liquid_boils_in_the_throat():
    """API's rule for strong subcooling: the throat is at the vapour pressure and G = sqrt(2 (P0 - Ps)/v)."""
    m = medium({"propane": 1.0})
    start = m.point(T=290.0, P=2.0733e6)
    boiling = m.point(T=290.0, VF=0.0).P
    t = nozzle(m, start, 1.7e5)
    assert t.choked and t.point.P == pytest.approx(boiling, rel=0.03) and t.flux == pytest.approx(math.sqrt(2 * (start.P - boiling) / start.v), rel=0.02)


def test_quick_gas_flux():
    m = medium({"methane": 0.8, "propane": 0.2})
    for P, T, behind in ((6e6, 300.0, 1e5), (6e6, 300.0, 4e6), (3e6, 250.0, 1e5)):  # the last one is at 86 % vapour
        start = m.point(T=T, P=P)
        full = nozzle(m, start, behind)
        flux, _, ratio = quick_gas(m, start, behind, 0.5)
        assert flux == pytest.approx(full.flux, rel=2e-4) and ratio * P == pytest.approx(full.point.P, rel=2e-3)


# ---- pipe
def test_pipe_is_fanno_flow():
    m = medium({"nitrogen": 1.0}, "IDEAL")
    start = m.point(T=300.0, P=1e6)
    line, k = Line(m, start.h, 5e4, 1e6), 1.4
    for mach in (0.3, 0.9):
        G = 1.2e5 * mach * math.sqrt(k * m.M / R / 300 * (1 + 0.2 * mach**2))
        exact = fanno_inlet(G, 300.0, m.M, k, 1.2e5, 5.0)
        P1, P2, choked = line.inlet(G, 1.2e5, 5.0)
        assert exact[3] == pytest.approx(mach, rel=1e-9) and not choked and P1 == pytest.approx(exact[0], rel=1e-3)
        assert fanno(exact[1], k) - fanno(mach, k) == pytest.approx(5.0, rel=1e-9)
    # choked: the pressure at the end is that of Mach 1
    G = 1.2e5 * 2 * math.sqrt(k * m.M / R / 300)
    P1, P2, choked = line.inlet(G, 1.2e5, 1.0)
    assert choked and P2 == pytest.approx(fanno_inlet(G, 300.0, m.M, k, 1.2e5, 1.0)[2], rel=1e-3)


def test_header_against_a_worked_isothermal_example():
    """midstreamcalculator.com, "PSV header design fundamentals", example 1: 50,000 lb/h of gas, M = 19, in 8 inch pipe with 282.5 ft of equivalent length and f = 0.014;
    100 psia at the start gives 96.8 psia at the end. Here the end is given and the start wanted. The drop comes out 7 % larger: Colebrook's factor is 0.0144, Z is 1
    instead of 0.98, and the example leaves the acceleration out."""
    D, w = 0.2027, 50000 * 0.45359237 / 3600
    pipe = {"name": "1", "to": "tip", "length": 282.5 * 0.3048, "diameter": D, "losses": 0}
    source = {"name": "a", "pipe": "1", "mass_flow": w, "molar_mass": 0.019, "temperature": 560 / 1.8, "heat_capacity_ratio": 1.3}
    r = ask("flare_header", None, pipes=[pipe], sources=[source], end_pressure=96.8 * PSI, viscosity=7.4e-6 * 1.48816, roughness=0.00023 * D)
    assert value(r, "highest_pressure") / PSI == pytest.approx(100.0, abs=0.25)


# ---- valves
def test_relief_flow_is_the_equation_of_the_standard_for_a_gas():
    from fluids.safety_valve import API520_A_g

    r = ask("relief_flow", document({"nitrogen": 1.0}, flow=5.0, package="IDEAL"), set_pressure=1.1e6)
    P0 = ATM + 1.1 * (1.1e6 - ATM)
    assert value(r, "area") == pytest.approx(API520_A_g(m=5.0, T=300.0, Z=1.0, MW=28.0134, k=1.4, P1=P0, P2=ATM), rel=1e-3)
    assert "relief_choked" in codes(r) and value(r, "capacity") >= 5.0
    held = ask("relief_flow", document({"nitrogen": 1.0}, flow=5.0, package="IDEAL"), set_pressure=1.1e6, back_pressure=9e5, combination=True)
    assert value(held, "area") == pytest.approx(API520_A_g(m=5.0, T=300.0, Z=1.0, MW=28.0134, k=1.4, P1=P0, P2=9e5, Kc=0.9), rel=1e-3)


def test_two_phase_inlet():
    lpg = document({"propane": 0.6, "butane": 0.4}, flow=5.0)
    r = ask("relief_flow", lpg, set_pressure=1.5e6, condition="quality", quality=0.2)
    assert value(r, "discharge_coefficient") == 0.85 and "relief_equilibrium" in codes(r)
    assert value(r, "omega_area") == pytest.approx(value(r, "area"), rel=0.01)


GAS = document({"nitrogen": 1.0}, flow=2.0, package="IDEAL")
LINES = {"inlet_length": 1.0, "inlet_diameter": 0.0779, "inlet_losses": 0.5, "outlet_length": 20.0, "outlet_diameter": 0.1023, "outlet_losses": 1.0}


def test_rating_closes_on_its_own_equations():
    """The flow found, put into the ideal-gas equations of inlet, nozzle and outlet one after the other."""
    r = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="L", **LINES)
    w, k, M = value(r, "capacity"), 1.4, 0.0280134
    P0 = ATM + 1.1 * (1.1e6 - ATM)
    from opd_engine.calc.expansion import friction
    from opd_engine.calc.relief import _viscosity

    m = medium({"nitrogen": 1.0}, "IDEAL")
    mu = _viscosity(m, m.point(T=300.0, P=P0))
    G = [w / (math.pi / 4 * D**2) for D in (0.0779, 0.1023)]
    loss = (friction(G[0], 0.0779, mu, 4.5e-5) / 0.0779 + 0.5) * G[0] ** 2 * R * 300 / (M * P0) / 2
    back = fanno_inlet(G[1], 300.0, M, k, ATM, friction(G[1], 0.1023, mu, 4.5e-5) * 20 / 0.1023 + 1.0)
    assert value(r, "inlet_loss") == pytest.approx(loss, rel=1e-3) and value(r, "outlet_pressure") == pytest.approx(back[0], rel=2e-3) and value(r, "outlet_mach") == pytest.approx(back[3], rel=5e-3)
    ratio = max(back[0] / (P0 - loss), (2 / 2.4) ** 3.5)
    flux = (P0 - loss) * math.sqrt(M / (R * 300) * 7 * (ratio ** (2 / k) - ratio ** (2.4 / k)))
    assert w == pytest.approx(0.975 * value(r, "orifice_area") * flux, rel=1e-3)
    assert "relief_built_up" in codes(r) and w < value(r, "capacity_free")


def test_rating_limits():
    good = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="H", **LINES)
    assert not {"relief_inlet_loss", "relief_built_up"} & codes(good)
    thin = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="L", **{**LINES, "inlet_length": 5.0, "inlet_diameter": 0.0525})
    assert "relief_inlet_loss" in codes(thin) and value(thin, "inlet_loss_share") > 0.03
    pilot = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="L", valve="pilot", **LINES)
    assert "relief_built_up" not in codes(pilot)
    small = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="D", **LINES)
    assert "relief_too_small" in codes(small) and value(small, "load_share") > 1


def test_balanced_valve_uses_the_generic_curve():
    from fluids.safety_valve import API520_B

    r = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="L", valve="balanced", **{**LINES, "back_pressure": 4e5, "outlet_length": 40.0})
    back = value(r, "outlet_pressure")
    P0 = ATM + 1.1 * (1.1e6 - ATM)
    flux = (P0 - value(r, "inlet_loss")) * math.sqrt(1.4 * 0.0280134 / R / 300) * (2 / 2.4) ** 3
    assert (back - ATM) / (1.1e6 - ATM) > 0.3 and value(r, "capacity") == pytest.approx(0.975 * value(r, "orifice_area") * API520_B(1.1e6, back) * flux, rel=2e-3)
    wrong = run("relief_rating", GAS, {"stream": "S", "set_pressure": 1.1e6, "orifice": "L", "valve": "balanced", "overpressure": 0.12, **LINES})
    assert not wrong["ok"] and wrong["issues"][0].code == "relief_balanced_overpressure"


def test_flashing_line_is_refused():
    hot = document({"water": 1.0}, T=440.0, P=1e6)
    r = run("relief_rating", hot, {"stream": "S", "set_pressure": 1.1e6, "orifice": "L", **LINES})
    assert not r["ok"] and r["issues"][0].code == "relief_two_phase_line"


# ---- bursting disc
def test_disc_example_of_the_maker():
    """Fike TB8102, vapour example: air at 1114.7 psia and 960 °R through a 3 inch disc with K_R = 0.99 and 61 ft of pipe, K = 7.33 with entrance and exit:
    45,066 scfm (Crane's expansion factors). The Fanno equations used here, without the exit loss that the jet leaves behind, give 1 to 2 % more or less."""
    air = document({"nitrogen": 0.79, "oxygen": 0.21}, T=960 / 1.8, flow=20000 * 0.0283168 * 1.2217 / 60, package="IDEAL")
    D = 3.068 * 0.0254
    K = 0.54 + (1 + 20 + 40) * 0.3048 / D * 0.018
    r = ask("rupture_disk", air, design_pressure=1000 * PSI + ATM, diameter=D, disk_resistance=0.99, entrance=0.5, inlet_length=0.0, outlet_length=0.0, losses=K)
    scfm = value(r, "resistance_capacity") / (0.0283168 * 1.2217) * 60
    assert value(r, "relieving_pressure") / PSI == pytest.approx(1114.7, abs=0.1) and scfm == pytest.approx(45066, rel=0.03)


def test_disc_with_a_liquid():
    """The same bulletin, liquid example: water at 550 psig, K = 8.77 and 21 ft down; 90.78 ft/s at the end. Without the height."""
    water = document({"water": 1.0}, T=294.3, flow=10.0)
    D = 2.067 * 0.0254
    r = ask("rupture_disk", water, design_pressure=500 * PSI + ATM, diameter=D, disk_resistance=0.38, entrance=0.09, inlet_length=0.0, outlet_length=0.0, losses=7.30)
    speed = value(r, "resistance_capacity") / 0.9 / (math.pi / 4 * D**2) * 0.001002
    height = math.sqrt(1 + 21 / (550 * 144 / 62.3))
    assert speed * height / 0.3048 == pytest.approx(math.sqrt(2 * 32.174 * (550 * 144 / 62.3 + 21) / 8.77), rel=3e-3)
    assert speed * height / 0.3048 == pytest.approx(90.78, rel=0.08)  # the bulletin's own balance is not legible in the copy that could be read


def test_disc_rules():
    short = ask("rupture_disk", GAS, design_pressure=1.1e6, diameter=0.08, inlet_length=0.3, outlet_length=0.3)
    m = medium({"nitrogen": 1.0}, "IDEAL")
    P0 = ATM + 1.1 * (1.1e6 - ATM)
    assert "disk_short" in codes(short) and value(short, "capacity") == pytest.approx(0.62 * math.pi / 4 * 0.08**2 * nozzle(m, m.point(T=300.0, P=P0), ATM).flux, rel=1e-6)
    assert value(short, "burst_high") - 1.1e6 == pytest.approx(0.05 * (1.1e6 - ATM))
    low = ask("rupture_disk", GAS, design_pressure=ATM + 20 * PSI, diameter=0.2, inlet_length=0.3, outlet_length=5.0)
    assert value(low, "relieving_pressure") == pytest.approx(ATM + 23 * PSI) and value(low, "burst_high") == pytest.approx(ATM + 22 * PSI)
    fire = ask("rupture_disk", GAS, design_pressure=1.1e6, burst_pressure=1.3e6, service="fire", diameter=0.08, inlet_length=0.3, outlet_length=5.0)
    assert "disk_marked_high" in codes(fire) and value(fire, "marked_limit") == pytest.approx(ATM + 1.1 * (1.1e6 - ATM))
    again = ask("rupture_disk", GAS, design_pressure=1.1e6, diameter=value(fire, "least_diameter"), service="fire", inlet_length=0.3, outlet_length=5.0)
    assert value(again, "capacity") == pytest.approx(2.0, rel=1e-3)


# ---- header
PIPES = [{"name": "stack", "to": "tip", "length": 60.0, "diameter": 0.4, "losses": 1.0}, {"name": "A", "to": "stack", "length": 30.0, "diameter": 0.2}, {"name": "B", "to": "stack", "length": 50.0, "diameter": 0.2}]
SOURCES = [{"name": "1", "pipe": "A", "mass_flow": 5.0, "molar_mass": 0.03, "temperature": 350.0, "heat_capacity_ratio": 1.25, "allowed": 1.1e5}, {"name": "2", "pipe": "B", "mass_flow": 3.0, "molar_mass": 0.044, "temperature": 320.0, "heat_capacity_ratio": 1.13}]


def test_header_mixes_and_carries_pressures():
    r = ask("flare_header", None, pipes=PIPES, sources=SOURCES)
    n = (5 / 0.03, 3 / 0.044)
    cp = (R * 1.25 / 0.25, R * 1.13 / 0.13)
    assert value(r, "mixed_molar_mass") == pytest.approx(8 / sum(n)) and value(r, "total_flow") == 8
    assert value(r, "mixed_temperature") == pytest.approx((n[0] * cp[0] * 350 + n[1] * cp[1] * 320) / (n[0] * cp[0] + n[1] * cp[1]))
    rows = {row[0]: row for row in r["tables"]["header_pipes"]["rows"]}
    assert rows["stack"][3] == ATM and rows["A"][3] == rows["B"][3] == rows["stack"][2]
    assert "header_back_pressure" in codes(r)
    alone = ask("flare_header", None, pipes=PIPES, sources=SOURCES[:1])
    assert {row[0]: row for row in alone["tables"]["header_pipes"]["rows"]}["B"][1] == 0
    assert value(alone, "highest_pressure") < value(r, "highest_pressure")


def test_header_choke_and_mistakes():
    fast = ask("flare_header", None, pipes=[{**PIPES[0], "diameter": 0.12}], sources=[{**SOURCES[0], "pipe": "stack"}])
    assert {"header_choked", "header_fast"} <= codes(fast) and value(fast, "tip_mach") == pytest.approx(1.0)
    for pipes, sources, code in (([{**PIPES[0], "to": "A"}, *PIPES[1:]], SOURCES, "header_loop"), (PIPES + [{**PIPES[0], "name": "x"}], SOURCES, "header_one_end"), (PIPES, [{**SOURCES[0], "pipe": "Z"}], "header_unknown_pipe"),
                                 (PIPES + [PIPES[1]], SOURCES, "header_name"), (PIPES, [{**SOURCES[0], "mass_flow": 0.0}], "header_no_flow")):
        r = run("flare_header", None, {"pipes": pipes, "sources": sources})
        assert not r["ok"] and r["issues"][0].code == code


# ---- letting down
MEASURED = ((10.214, 65.72), (19.77, 39.226), (29.847, 25.806), (39.644, 17.548), (49.436, 12.043), (59.225, 8.2581), (78.798, 3.7849))


@pytest.mark.parametrize(("coefficient", "pressures", "coldest"), [(0.8, 0.36, 8.0), (0.7, 0.07, 3.0)])
def test_nitrogen_blowdown_experiment(coefficient, pressures, coldest):
    """Haque's experiment I1 as given with HydDown (examples/input.yml): nitrogen at 150 bar in an upright vessel of 0.273 m by 1.524 m with a wall of 25 mm and an orifice of
    6.35 mm. The gas was coldest at about 40 s: 207 K at the top and 188 K at the bottom; at the end the wall had 282 to 286 K. No discharge coefficient was measured. With the
    0.8 that HydDown uses the pressure falls faster here (the real-gas flux is larger than that of an ideal gas); 0.7 follows the measured pressure within 7 %."""
    doc = document({"nitrogen": 1.0}, T=288.9, P=1.5e7)
    r = ask("blowdown", doc, diameter=0.273, length=1.524, wall_thickness=0.025, orifice=0.00635, discharge_coefficient=coefficient, duration=100.0, target_time=100.0)
    c = {k: np.array(v["values"]) for k, v in r["columns"].items()}
    for t, P in MEASURED:
        assert float(np.interp(t, c["time"], c["pressure"])) == pytest.approx(1e5 * P, rel=pressures)
    assert value(r, "lowest_temperature") == pytest.approx((206.7 + 187.7) / 2, abs=coldest) and 281.7 < c["coldest_wall"][-1] < 286.1
    assert value(r, "material_error") < 1e-8 and value(r, "energy_error") < 1e-5


def test_isolated_gas_vessel_is_isentropic():
    """With next to no wall the gas left inside expands isentropically: T = T0 (P/P0)^(2/7), and the time follows from choked flow."""
    doc = document({"nitrogen": 1.0}, T=300.0, P=2e6, package="IDEAL")
    r = ask("blowdown", doc, diameter=1.0, length=2.0, wall_thickness=1e-7, orifice=0.02, discharge_coefficient=1.0, outside_coefficient=0.0, target_pressure=6e5, target_time=100.0, duration=60.0)
    c = {k: np.array(v["values"]) for k, v in r["columns"].items()}
    k = 1.4
    assert c["contents"][-1] == pytest.approx(300 * (c["pressure"][-1] / 2e6) ** (0.4 / k), rel=2e-3)
    rate = math.pi / 4 * 0.02**2 / (math.pi / 2) * math.sqrt(k * R * 300 / 0.0280134) * (2 / 2.4) ** 3
    exact = ((2e6 / 6e5) ** (0.4 / (2 * k)) - 1) / (0.2 * rate)
    assert value(r, "aim_time") == pytest.approx(exact, rel=3e-3)


def test_orifice_is_found():
    doc = document({"nitrogen": 1.0}, T=300.0, P=5e6)
    r = ask("blowdown", doc, diameter=1.0, length=3.0, wall_thickness=0.03, target_time=300.0)
    assert value(r, "aim_pressure") == pytest.approx(ATM + 6.9e5) and value(r, "aim_time") == pytest.approx(300.0, rel=0.02) and value(r, "aim_time") <= 300.6
    assert "blowdown_slow" not in codes(r)


LPG = document({"propane": 1.0}, T=279.0, P=5.5e5)
DRUM = {"position": "lying", "diameter": 1.7, "length": 4.64, "wall_thickness": 0.01185, "level": 0.4668}


def test_liquid_vessel():
    vapour = ask("blowdown", LPG, **DRUM, orifice=0.03, duration=600.0)
    assert vapour["columns"]["liquid_level"]["values"][0] == pytest.approx(0.4668 * 1.7, rel=1e-3) and vapour["columns"]["contents"]["values"][-1] < 279
    m = medium({"propane": 1.0})
    P, T = (vapour["columns"][k]["values"][-1] for k in ("pressure", "contents"))
    assert P == pytest.approx(m.point(T=T, VF=0.0).P, rel=2e-3)  # stays on the vapour pressure curve
    liquid = ask("blowdown", LPG, **DRUM, orifice=0.03, outlet="liquid", duration=600.0)
    assert value(liquid, "released_mass") > 3 * value(vapour, "released_mass")
    assert liquid["columns"]["pressure"]["values"][-1] > P
    for r in (vapour, liquid):
        assert value(r, "material_error") < 1e-8 and value(r, "energy_error") < 1e-5


def test_fire():
    r = ask("blowdown", LPG, **DRUM, orifice=0.04, fire="pool", duration=600.0)
    assert {"blowdown_hot_wall", "blowdown_one_temperature"} <= codes(r)
    # thin gas hardly cools the wall, which then follows ρ c δ dT/dt = q(T)
    from opd_engine.calc.blowdown import ABSORBED, EMITTED, SIGMA, flame_temperature

    thin = ask("blowdown", document({"nitrogen": 1.0}, T=300.0, P=1.5e5), diameter=2.0, length=6.0, wall_thickness=0.02, orifice=0.02, fire="pool", target_pressure=1.2e5, duration=600.0)
    flame, T = flame_temperature(1e5, 30.0), 300.0
    assert SIGMA * flame**4 + 30 * (flame - 293.15) == pytest.approx(1e5)
    for _ in range(6000):
        T += 0.1 * (ABSORBED * SIGMA * flame**4 + 30 * (flame - T) - EMITTED * SIGMA * T**4) / (7800 * 500 * 0.02)
    assert 0.97 * T < value(thin, "highest_wall") < T


def test_gas_that_condenses():
    doc = document({"methane": 0.8, "propane": 0.2}, T=300.0, P=7e6)
    r = ask("blowdown", doc, diameter=2.0, length=6.0, wall_thickness=0.05, orifice=0.03, duration=300.0)
    assert max(r["columns"]["liquid_level"]["values"]) > 0.05 and value(r, "material_error") < 1e-8


@pytest.mark.parametrize(("doc", "change", "code"), [
    (document({"nitrogen": 1.0}), {"level": 0.5}, "blowdown_no_liquid"), (document({"propane": 1.0}, T=280.0, P=1e6), {}, "blowdown_has_liquid"),
    (document({"nitrogen": 1.0}), {"target_pressure": 2e6}, "blowdown_pressures"), (document({"nitrogen": 1.0}), {"outlet": "liquid"}, "blowdown_no_liquid"),
    ({}, {}, "solve_first")])
def test_blowdown_mistakes(doc, change, code):
    r = run("blowdown", doc, {"stream": "S", "diameter": 1.0, "length": 2.0, "wall_thickness": 0.02, **change})
    assert not r["ok"] and r["issues"][0].code == code
