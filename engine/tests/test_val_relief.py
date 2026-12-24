"""Further validation cases of relief, flare header and letting down (T994, T996, T997, T999-T1002)."""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.integrate import solve_ivp  # noqa: E402

from opd_engine.calc import run  # noqa: E402
from opd_engine.calc.expansion import friction, nozzle  # noqa: E402
from test_relief import ATM, GAS, LINES, LPG, PIPES, SOURCES, R, ask, codes, document, medium, value  # noqa: E402

NO_LINES = {f"{side}_{name}": size for side in ("inlet", "outlet") for name, size in (("length", 0.0), ("diameter", 1.0), ("losses", 0.0))}


# ---- nozzle and relief flow (T491)
@pytest.mark.parametrize(("z", "how"), [({"nitrogen": 1.0}, {"T": 300.0, "P": 5e6}), ({"propane": 0.5, "butane": 0.5}, {"P": 1e6, "VF": 0.5})])
def test_throat_closes_energy_and_entropy(z, how):
    """h0 = h + G² v²/2 at the entropy of the start."""
    m = medium(z)
    start = m.point(**how)
    t = nozzle(m, start, ATM)
    throat = m.point(P=t.point.P, S=start.s)
    assert start.h - throat.h == pytest.approx((t.flux * throat.v) ** 2 / 2, rel=2e-3)


@pytest.mark.parametrize(("P", "error"), [(5e5, 0.03), (2e6, 0.05), (6e6, 0.10)])
def test_boiling_water_against_the_steam_tables(P, error):
    """Homogeneous equilibrium with IAPWS-95 for both phases: G = max √(2 (h0 - h)) / v at the entropy of the boiling water."""
    from chemicals.iapws import iapws95_properties, iapws95_Psat, iapws95_Tsat

    def sides(T):
        sat = iapws95_Psat(T)
        out = []
        for p in (sat * (1 + 1e-6), sat * (1 - 1e-6)):
            rho, _, s, h, *_ = iapws95_properties(T, p)
            out.append(np.array([1 / rho, s, h]))
        return out

    T0 = iapws95_Tsat(P)
    start, _ = sides(T0)
    best = 0.0
    for T in np.linspace(T0 - 0.05, T0 - 40, 400):
        l, g = sides(T)
        x = (start[1] - l[1]) / (g[1] - l[1])
        v, _, h = l + x * (g - l)
        best = max(best, math.sqrt(2 * (start[2] - h)) / v)
    m = medium({"water": 1.0})
    assert nozzle(m, m.point(P=P, VF=0.0), ATM).flux == pytest.approx(best, rel=error)


def test_flux_does_not_depend_on_the_pressure_behind_once_choked():
    m = medium({"propane": 0.5, "butane": 0.5})
    start = m.point(P=1e6, VF=0.5)
    low, high = nozzle(m, start, ATM), nozzle(m, start, 4e5)
    assert low.choked and high.choked and low.flux == pytest.approx(high.flux, rel=1e-6)
    assert not nozzle(m, start, 9e5).choked and nozzle(m, start, 9e5).flux < low.flux


def test_more_vapour_passes_less_mass():
    lpg = document({"propane": 0.6, "butane": 0.4}, flow=5.0)
    areas = [value(ask("relief_flow", lpg, set_pressure=1.5e6, condition="quality", quality=x), "area") for x in (0.02, 0.2, 0.5, 1.0)]
    assert areas == sorted(areas) and areas[-1] > 1.5 * areas[0]


@pytest.mark.parametrize(("change", "factor"), [({"mass_flow": 4.0}, 2.0), ({"discharge_coefficient": 0.4875}, 2.0), ({"combination": True}, 1 / 0.9)])
def test_area_follows_load_and_coefficients(change, factor):
    base = value(ask("relief_flow", GAS, set_pressure=1.1e6), "area")
    assert value(ask("relief_flow", GAS, set_pressure=1.1e6, **change), "area") == pytest.approx(factor * base, rel=1e-6)


@pytest.mark.parametrize(("request_", "code"), [({"set_pressure": 5e4}, "out_of_range"), ({"set_pressure": 1.1e6, "back_pressure": 2e6}, None), ({"set_pressure": 1.1e6, "mass_flow": -1.0}, "out_of_range")])
def test_relief_flow_refuses(request_, code):
    r = run("relief_flow", GAS, {"stream": "S", **request_})
    assert not r["ok"] and (code is None or r["issues"][0].code == code)


# ---- rating (T496, T497)
@pytest.mark.parametrize("letter", ["D", "J", "T"])
def test_capacity_follows_the_orifice(letter):
    """Without lines the capacity is the area of API 526 times the flux of the ideal-gas nozzle."""
    r = ask("relief_rating", GAS, set_pressure=1.1e6, orifice=letter, **NO_LINES)
    P0, k = ATM + 1.1 * (1.1e6 - ATM), 1.4
    flux = P0 * math.sqrt(k * 0.0280134 / R / 300) * (2 / 2.4) ** 3
    assert value(r, "capacity") == pytest.approx(0.975 * value(r, "orifice_area") * flux, rel=1e-3)
    assert value(r, "orifice_area") == pytest.approx({"D": 0.110, "J": 1.287, "T": 26.0}[letter] * 0.0254**2, rel=1e-3)


@pytest.mark.parametrize("behind", [6.5e5, 8e5, 1e6])
def test_back_pressure_above_the_critical_one(behind):
    """API 520's subcritical equation for a conventional valve whose spring allows for the pressure behind."""
    r = ask("relief_rating", GAS, set_pressure=1.1e6, orifice="J", valve="pilot", back_pressure=behind, **NO_LINES)
    P0 = ATM + 1.1 * (1.1e6 - ATM)
    q = behind / P0
    flux = P0 * math.sqrt(0.0280134 / R / 300 * 7 * (q ** (2 / 1.4) - q ** (2.4 / 1.4)))
    assert value(r, "capacity") == pytest.approx(0.975 * value(r, "orifice_area") * flux, rel=1.5e-3)


def test_choked_flow_ignores_the_pressure_behind():
    a, b = (value(ask("relief_rating", GAS, set_pressure=1.1e6, orifice="J", valve="pilot", back_pressure=p, **NO_LINES), "capacity") for p in (ATM, 5.5e5))
    assert a == pytest.approx(b, rel=1e-5)


@pytest.mark.parametrize("back", [2.5e5, 4.5e5, 5.5e5])
def test_balanced_valve_at_other_back_pressures(back):
    from fluids.safety_valve import API520_B

    r, free = (ask("relief_rating", GAS, set_pressure=1.1e6, orifice="J", valve=v, back_pressure=back, **NO_LINES) for v in ("balanced", "pilot"))
    assert value(r, "capacity") / value(free, "capacity") == pytest.approx(API520_B(1.1e6, back), rel=2e-3)


def test_longer_outlet_raises_the_back_pressure():
    seen = [ask("relief_rating", GAS, set_pressure=1.1e6, orifice="L", valve="pilot", **{**LINES, "outlet_length": L}) for L in (5.0, 80.0, 400.0)]
    back, flow = ([value(r, k) for r in seen] for k in ("outlet_pressure", "capacity"))
    assert back == sorted(back) and flow[0] > flow[1] > flow[2]


def test_unknown_orifice_is_refused():
    r = run("relief_rating", GAS, {"stream": "S", "set_pressure": 1.1e6, "orifice": "Z", **LINES})
    assert not r["ok"]


# ---- bursting disc (T498)
def test_disc_area_by_the_coefficient():
    """Near the vessel and free to the air: twice the load needs √2 times the diameter."""
    a, b = (value(ask("rupture_disk", document({"nitrogen": 1.0}, flow=w, package="IDEAL"), design_pressure=1.1e6, diameter=0.5, inlet_length=0.0, outlet_length=0.0), "least_diameter") for w in (2.0, 4.0))
    assert b / a == pytest.approx(math.sqrt(2), rel=1e-3)


def test_longer_pipe_after_a_disc_passes_less():
    flows = [value(ask("rupture_disk", GAS, design_pressure=1.1e6, diameter=0.08, inlet_length=0.3, outlet_length=L), "resistance_capacity") for L in (2.0, 10.0, 50.0)]
    assert flows == sorted(flows, reverse=True) and flows[0] > 1.3 * flows[2]


@pytest.mark.parametrize(("service", "share"), [("sole", 0.10), ("secondary", 0.16), ("fire", 0.21)])
def test_allowed_overpressure_of_a_disc(service, share):
    """ASME VIII UG-125: 10 %, 16 % as an additional device, 21 % in a fire."""
    r = ask("rupture_disk", GAS, design_pressure=1.1e6, diameter=0.08, inlet_length=0.3, outlet_length=5.0, service=service)
    assert value(r, "relieving_pressure") == pytest.approx(ATM + (1 + share) * (1.1e6 - ATM), rel=1e-9)


def test_disc_with_a_wet_stream_is_refused():
    r = run("rupture_disk", document({"water": 1.0}, T=440.0), {"stream": "S", "design_pressure": 1.1e6, "diameter": 0.08, "inlet_length": 0.3, "outlet_length": 5.0})
    assert not r["ok"] and r["issues"][0].code == "relief_two_phase_line"


# ---- header (T499)
def rows(r):
    return {row[0]: row for row in r["tables"]["header_pipes"]["rows"]}


def test_two_short_pipes_are_one_long_pipe():
    one = {"name": "a", "to": "tip", "length": 80.0, "diameter": 0.3, "losses": 1.0}
    two = [{**one, "length": 30.0, "losses": 0.4}, {**one, "name": "b", "to": "a", "length": 50.0, "losses": 0.6}]
    source = {**SOURCES[0], "mass_flow": 10.0}
    a = ask("flare_header", None, pipes=[one], sources=[{**source, "pipe": "a"}])
    b = ask("flare_header", None, pipes=two, sources=[{**source, "pipe": "b"}])
    assert value(a, "highest_pressure") == pytest.approx(value(b, "highest_pressure"), rel=1e-5)


def test_isothermal_equation_at_low_speed():
    """P1² - P2² = G² R T/M (f L/D + K + 2 ln(P1/P2)); at a low Mach number adiabatic and isothermal flow agree."""
    D, w, M, T = 0.4, 4.0, 0.03, 350.0
    r = ask("flare_header", None, pipes=[{"name": "a", "to": "tip", "length": 200.0, "diameter": D, "losses": 1.0}], sources=[{**SOURCES[0], "pipe": "a", "mass_flow": w}])
    G = w / (math.pi / 4 * D**2)
    N, P1 = friction(G, D, 1.2e-5, 4.5e-5) * 200 / D + 1.0, ATM
    for _ in range(50):
        P1 = math.sqrt(ATM**2 + G**2 * R * T / M * (N + 2 * math.log(P1 / ATM)))
    assert value(r, "highest_pressure") - ATM == pytest.approx(P1 - ATM, rel=5e-3)


def test_twins_have_the_same_pressure():
    pipes = [PIPES[0], PIPES[1], {**PIPES[1], "name": "B"}]
    r = rows(ask("flare_header", None, pipes=pipes, sources=[SOURCES[0], {**SOURCES[0], "name": "2", "pipe": "B"}]))
    assert r["A"][1:] == pytest.approx(r["B"][1:]) and r["stack"][1] == pytest.approx(10.0)


def test_pressure_rises_against_the_flow():
    r = rows(ask("flare_header", None, pipes=PIPES, sources=SOURCES))
    assert ATM < r["stack"][2] < min(r["A"][2], r["B"][2])


def test_header_answers_the_same_in_any_order():
    a = ask("flare_header", None, pipes=PIPES, sources=SOURCES)
    b = ask("flare_header", None, pipes=PIPES[::-1], sources=SOURCES[::-1])
    assert value(a, "highest_pressure") == pytest.approx(value(b, "highest_pressure"), rel=1e-12)


@pytest.mark.parametrize("factor", [0.5, 1.5])
def test_pressure_drop_grows_with_the_square_of_a_small_flow(factor):
    base, other = (value(ask("flare_header", None, pipes=PIPES[:1], sources=[{**SOURCES[0], "pipe": "stack", "mass_flow": w}], roughness=1e-3), "highest_pressure") - ATM for w in (2.0, 2.0 * factor))
    assert other / base == pytest.approx(factor**2, rel=0.01)


# ---- letting down (T493, T494)
TIGHT = dict(diameter=1.0, length=2.0, wall_thickness=1e-7, discharge_coefficient=1.0, outside_coefficient=0.0, target_time=100.0)


def ideal(orifice, end, P0=2e6, T0=300.0):
    """n' = -A G, (n u)' = -A G h of an ideal gas with γ = 1.4 through an ideal nozzle, choked or not."""
    k, M, V, A = 1.4, 0.0280134, math.pi / 2, math.pi / 4 * orifice**2

    def ode(t, u):
        P, T = u
        r = max(ATM / P, (2 / 2.4) ** 3.5) if P > ATM else 1.0
        G = P * math.sqrt(M / (R * T) * 7 * max(r ** (2 / k) - r ** (2.4 / k), 0.0))
        rate = A * G * R * T / (M * P * V)
        return [-k * rate * P, -(k - 1) * rate * T]

    return solve_ivp(ode, (0, end), [P0, T0], rtol=1e-9, atol=1e-6).y[:, -1]


@pytest.mark.parametrize(("orifice", "end"), [(0.02, 30.0), (0.04, 30.0), (0.04, 60.0)])
def test_gas_vessel_against_scipy(orifice, end):
    r = ask("blowdown", document({"nitrogen": 1.0}, T=300.0, P=2e6, package="IDEAL"), orifice=orifice, target_pressure=1.9e6, duration=end, **TIGHT)
    P, T = ideal(orifice, end)
    assert r["columns"]["pressure"]["values"][-1] == pytest.approx(P, rel=5e-3) and r["columns"]["contents"]["values"][-1] == pytest.approx(T, rel=3e-3)


def test_four_times_the_area_takes_a_quarter_of_the_time():
    doc = document({"nitrogen": 1.0}, T=300.0, P=2e6, package="IDEAL")
    a, b = (value(ask("blowdown", doc, orifice=d, target_pressure=6e5, duration=80.0, **TIGHT), "aim_time") for d in (0.02, 0.04))
    assert a / b == pytest.approx(4, rel=5e-3)


def test_a_thick_wall_keeps_the_gas_warmer():
    doc = document({"nitrogen": 1.0}, T=300.0, P=1e7)
    lowest = [value(ask("blowdown", doc, diameter=0.5, length=2.0, wall_thickness=s, orifice=0.01, target_time=100.0, duration=100.0), "lowest_temperature") for s in (0.001, 0.03)]
    assert lowest[1] > lowest[0] + 5


def test_a_small_orifice_is_too_slow():
    doc = document({"nitrogen": 1.0}, T=300.0, P=5e6)
    r = ask("blowdown", doc, diameter=1.0, length=3.0, wall_thickness=0.03, orifice=0.005, target_time=300.0)
    assert "blowdown_slow" in codes(r) and r["columns"]["pressure"]["values"][-1] > ATM + 6.9e5


def test_the_same_letting_down_twice():
    doc = document({"methane": 0.9, "propane": 0.1}, T=300.0, P=5e6)
    a, b = (ask("blowdown", doc, diameter=1.0, length=3.0, wall_thickness=0.02, orifice=0.02, duration=100.0) for _ in range(2))
    assert a["columns"]["pressure"]["values"] == b["columns"]["pressure"]["values"]


def test_released_mass_is_what_is_missing():
    doc = document({"nitrogen": 1.0}, T=300.0, P=2e6, package="IDEAL")
    r = ask("blowdown", doc, orifice=0.02, target_pressure=6e5, duration=40.0, **TIGHT)
    P, T = (np.array(r["columns"][k]["values"]) for k in ("pressure", "contents"))
    n = P * math.pi / 2 / R / T
    assert value(r, "released_mass") == pytest.approx((n[0] - n[-1]) * 0.0280134, rel=1e-3)


def test_colder_start_ends_colder():
    ends_ = [value(ask("blowdown", document({"nitrogen": 1.0}, T=T, P=5e6), diameter=1.0, length=3.0, wall_thickness=0.02, orifice=0.02, duration=200.0), "lowest_temperature") for T in (260.0, 300.0)]
    assert 25 < ends_[1] - ends_[0] < 50


def test_more_liquid_takes_longer():
    """Letting propane boil off: the pressure is that of the liquid, and more liquid holds more heat."""
    low, high = (ask("blowdown", LPG, position="lying", diameter=1.7, length=4.64, wall_thickness=0.01185, level=level, orifice=0.03, duration=600.0) for level in (0.2, 0.6))
    assert high["columns"]["contents"]["values"][-1] > low["columns"]["contents"]["values"][-1] + 1


@pytest.mark.parametrize("change", [{"diameter": -1.0}, {"discharge_coefficient": 1.5}, {"level": 1.0}])
def test_blowdown_refuses_sizes_out_of_range(change):
    r = run("blowdown", GAS, {"stream": "S", "diameter": 1.0, "length": 2.0, "wall_thickness": 0.02, **change})
    assert not r["ok"] and r["issues"][0].code == "out_of_range"
