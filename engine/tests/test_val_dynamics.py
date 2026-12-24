"""Validation cases of the dynamic plant (T864-T884): fifteen small plants through the same four checks, and responses that are known exactly
or follow from a separate integration of the written-out equations with SciPy."""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.integrate import quad, solve_ivp  # noqa: E402
from scipy.special import gammainc  # noqa: E402

from opd_engine.adapters.kinetics import parse_rate_laws  # noqa: E402
from opd_engine.inventory import dae  # noqa: E402
from opd_engine.inventory.fluid import Shape, drive  # noqa: E402
from opd_engine.inventory.plant import PID, History, Outlet, Plant, Step  # noqa: E402
from opd_engine.inventory.units import Exchanger, Flow, Heating, Line, Reactions, Tank, TransferVessel, Vessel  # noqa: E402
from test_dynamic_plant import ask, ends, example  # noqa: E402
from test_inventory_units import WATER, column_a, fluid, isomers, run, tank_loop  # noqa: E402

R = 8.31446261815324
N2 = (("n", "Nitrogen", "7727-37-9"),)
ONE = np.ones(1)
P0 = 101325.0


# ---- small plants at rest, each with a disturbance
def tank(heating=None):
    w = fluid(WATER, "IDEAL")
    t, p = Tank(w, Shape(1.0, 4.0), P0, heating), Plant(w)
    p.feed("in", 50.0, 300.0, P0, ONE)
    p.add("T", t, t.start(300.0, ONE, 1.0), {"in": "in"})
    p.outlet("out", "T", "out", Outlet("flow", 50.0))
    p.products = ["out"]
    return p, 1000.0, [Step("feed:in:temperature", 340.0, at=0.0), Step("feed:in:flow", 60.0, at=0.0)]


def jacketed_tank():
    p, end, _ = tank(Heating(UA=3000.0, coolant=300.0, flow_capacity=4000.0, held=1e5, wall=2e5))
    return p, 3000.0, [Step("unit:T:coolant_temperature", 350.0, at=0.0)]


def stirred_reactor():
    f, k, laws = isomers()
    t, p, tau = Tank(f, Shape(1.0, 4.0), 2e5, reactions=laws), Plant(f), 1500.0
    y = t.start(320.0, np.array([1, k * tau]) / (1 + k * tau), 2.0)
    F = y[:2].sum() / tau
    p.feed("in", F, 320.0, 2e5, np.array([1.0, 0.0]))
    p.add("R", t, y, {"in": "in"})
    p.outlet("out", "R", "out", Outlet("flow", F))
    p.products = ["out"]
    return p, 3000.0, [Step("feed:in:x:b", 0.4, at=0.0)]


def tubular_reactor(cells=8, tau=1500.0):
    f, k, laws = isomers()
    z, p = np.array([1.0, 0.0]), Plant(f)
    line = Line(f, 2.0, 2e5, 2e5, "liquid", cells, laws)
    a = f.phase("liquid", 320.0, 2e5, z)
    F = 2.0 / a.v / tau
    p.feed("in", F, 320.0, 2e5, z)
    p.add("R", line, line.start(Flow(F * z, F * a.h), 320.0), {"in": "in"})
    p.outlet("out", "R", "out")
    p.products = ["out"]
    return p, 2000.0, [Step("feed:in:flow", 1.3 * F, at=0.0)]


def exchanger(counter=True, wall=5e4):
    f, p = fluid(), Plant(fluid())
    hot, cold = p.feed("h", 20.0, 360.0, 3e5, np.array([0.9, 0.1])), p.feed("c", 25.0, 300.0, 3e5, np.array([0.1, 0.9]))
    e = Exchanger(f, Line(f, 0.05, 3e5, 3e5, "liquid", 4), Line(f, 0.08, 3e5, 3e5, "liquid", 4), 3000.0, wall, counter)
    p.add("E", e, e.start({"hot_in": hot, "cold_in": cold}, {"hot_in": 360.0, "cold_in": 300.0}, 335.0), {"hot_in": "h", "cold_in": "c"})
    p.outlet("ho", "E", "hot_out")
    p.outlet("co", "E", "cold_out")
    p.products = ["ho", "co"]
    return p, 200.0, [Step("feed:h:temperature", 370.0, at=0.0)]


def drum(opening=1.0):
    """Two-phase feed at 370 K; both outlets at the flows of the flash."""
    f, z, p = fluid(), np.array([0.5, 0.5]), Plant(fluid())
    v = Vessel(f, Shape(1.0, 2.0))
    beta, _, _ = f.split(370.0, P0, z)
    p.feed("in", 20.0, 370.0, P0, z)
    p.add("V", v, v.start(370.0, P0, z, 0.5), {"in": "in"})
    p.outlet("gas", "V", "vapor", Outlet("valve", _coefficient(f, 20 * beta, f.split(370.0, P0, z)[2]) / opening, opening, P_down=8e4))
    p.outlet("liq", "V", "liquid", Outlet("flow", 20 * (1 - beta)))
    p.products = ["gas", "liq"]
    return p, 200.0, [Step("unit:V:duty", 5e4, at=0.0)]


def _coefficient(f, F, y):
    from opd_engine.inventory.fluid import valve_flow

    return F / valve_flow(1.0, P0, 8e4, f.vapour(370.0, P0, y).v, f.molar_mass(y), True)


def drum_with_transfer():
    f = fluid()
    u, p = TransferVessel(f, Shape(1.0, 2.0), 50.0, 5e4), Plant(f)
    p.add("V", u, u.start(370.0, P0, np.array([0.5, 0.5]), 0.5))
    return p, 200.0, [Step("unit:V:duty", 5e4, at=0.0)]


def closed_vessel():
    f = fluid()
    v, p = Vessel(f, Shape(1.0, 2.0), Heating(UA=1000.0, coolant=370.0)), Plant(f)
    p.add("V", v, v.start(370.0, P0, np.array([0.5, 0.5]), 0.3))
    return p, 2000.0, [Step("unit:V:coolant_temperature", 390.0, at=0.0)]


def water_kettle():
    """Boiling water: the vapour leaves through a valve, liquid at its boiling point replaces it."""
    f = fluid(WATER, "IDEAL")
    v, p = Vessel(f, Shape(1.0, 2.0)), Plant(f)
    T = float(f.th.props.VaporPressures[0].solve_property(2e5))
    y = v.start(T, 2e5, ONE, 0.5, (ONE, ONE))
    P = float(y[v.k + 1])
    l, g = f.liquid(T, P, ONE), f.vapour(T, P, ONE)
    F = 5.0
    p.feed("in", F, T, P, ONE, h=l.h)
    v.heat.duty = F * (g.h - l.h)
    p.add("V", v, y, {"in": "in"})
    from opd_engine.inventory.fluid import valve_flow

    p.outlet("gas", "V", "vapor", Outlet("valve", F / valve_flow(1.0, P, P0, g.v, f.molar_mass(ONE), True)))
    p.products = ["gas"]
    return p, 400.0, [Step("unit:V:duty", 1.2 * v.heat.duty, at=0.0)]


def condenser():
    """Steam condenses in a cooled drum; the coolant's temperature sets the pressure."""
    f, F, Tc = fluid(WATER, "IDEAL"), 4.0, 350.0
    P = float(f.th.props.VaporPressures[0](390.0))
    v, p = Vessel(f, Shape(1.0, 2.0)), Plant(f)
    y = v.start(390.0, P, ONE, 0.3, (ONE, ONE))
    T, h = float(y[v.k]), f.vapour(400.0, 1.5e5, ONE).h
    v.heat = Heating(UA=F * (h - v.view(y).out["liquid"].h) / (T - Tc), coolant=Tc)
    p.feed("in", F, 400.0, 1.5e5, ONE, h=h)
    p.add("V", v, y, {"in": "in"})
    p.outlet("liq", "V", "liquid", Outlet("flow", F))
    p.products = ["liq"]
    return p, 600.0, [Step("unit:V:coolant_temperature", 345.0, at=0.0)]


def gas_vessels(pressures=(5e5, 5e5, 5e5), end=300.0):
    f = fluid(N2, "IDEAL")
    p = Plant(f)
    for k, P in enumerate(pressures):
        v = Vessel(f, Shape(1.0, 1.0 + k))
        p.add(f"V{k}", v, v.start(300.0, P, ONE), {"in": f"s{k - 1}"} if k else None)
    for k in range(len(pressures) - 1):
        p.outlet(f"s{k}", f"V{k}", "vapor", Outlet("valve", 2e-5, to=f"V{k + 1}"))
    return p, end, [Step("unit:V0:duty", 5e3, at=0.0)]


def level_loop():
    p, _ = tank_loop()
    return p, 3000.0, [Step("feed:in:flow", 12.0, at=0.0)]


def pressure_loop():
    p, _, _ = drum(0.5)
    p.loops = [PID("unit:V:pressure", "outlet:V:vapor", -2e-5, 20.0, lower=0.0, upper=1.0)]
    return p, 200.0, [Step("unit:V:duty", 5e4, at=0.0)]


def small_column():
    p = column_a()
    return p, 300.0, [Step("feed:in:x:l", 0.55, at=0.0)]


def tanks_in_series(n=3):
    f, _, _ = isomers()
    p, z = Plant(f), np.array([1.0, 0.0])
    p.feed("s0", 5.0, 320.0, 2e5, z)
    for k in range(n):
        t = Tank(f, Shape(1.0, 2.0), 2e5)
        p.add(f"T{k}", t, t.start(320.0, z, 0.5), {"in": f"s{k}"})
        p.outlet(f"s{k + 1}", f"T{k}", "out", Outlet("flow", 5.0))
    p.products = [f"s{n}"]
    return p, 3000.0, [Step("feed:s0:x:b", 1.0, at=0.0)]


PLANTS = {"tank": tank, "jacketed_tank": jacketed_tank, "stirred_reactor": stirred_reactor, "tubular_reactor": tubular_reactor, "exchanger": exchanger, "drum": drum,
          "transfer": drum_with_transfer, "closed_vessel": closed_vessel, "kettle": water_kettle, "condenser": condenser, "gas_vessels": gas_vessels, "level_loop": level_loop, "pressure_loop": pressure_loop,
          "column": small_column, "tanks_in_series": tanks_in_series}


def state(r, t):
    return np.array([v for _, view in sorted(r.rows([t])[0][1].items()) for _, v in sorted(view.values.items())])


def far(a, b):
    return float(np.max(abs(a - b) / np.maximum(abs(b), 1e-6)))


@pytest.mark.parametrize("name", PLANTS)
def test_rests_at_steady_state(name):
    p, end, _ = PLANTS[name]()
    r = run(p, end)
    assert far(state(r, end), state(r, 0)) < (2e-3 if name == "column" else 1e-5)  # column A starts from a straight profile


@pytest.mark.parametrize("name", PLANTS)
def test_smaller_tolerance_comes_closer(name):
    values = []
    for rtol in (1e-4, 1e-6, 1e-8):
        p, end, p.steps = PLANTS[name]()
        values.append(state(p.run(end, rtol=rtol), end / 3))
    errors = [far(v, values[-1]) for v in values[:2]]
    assert errors[1] < 1e-4 and errors[1] <= max(errors[0], 1e-7)


@pytest.mark.parametrize("name", PLANTS)
def test_balances_close(name):
    p, end, p.steps = PLANTS[name]()
    r = run(p, end)
    assert np.max(abs(r.component_errors)) < 1e-6
    held = sum(np.sum(u.content(r.first[p.slices[k]])[0]) for k, u in p.units.items())
    assert abs(r.energy_gap) < 1e-5 * (held + abs(r.moved[:p.f.nc]).sum()) * 10 * R * 300


@pytest.mark.parametrize("name", [n for n in PLANTS if "loop" not in n and n != "column"])
def test_two_halves_are_the_whole(name):
    p, end, p.steps = PLANTS[name]()
    r = run(p, end, rtol=1e-7)
    whole = state(r, end)
    q, _, q.steps = PLANTS[name]()
    half = run(q, end / 2, rtol=1e-7)
    rest, _, rest.steps = PLANTS[name]()
    rest.starts = {k: half.last[q.slices[k]].copy() for k in q.units}
    assert far(state(run(rest, end / 2, rtol=1e-7), end / 2), whole) < 1e-5


@pytest.mark.parametrize("name", ["drum", "exchanger", "level_loop"])
def test_the_same_run_twice(name):
    a, b = (PLANTS[name]() for _ in range(2))
    a[0].steps, b[0].steps = a[2], b[2]
    assert np.array_equal(run(a[0], a[1]).last, run(b[0], b[1]).last)


# ---- tanks
@pytest.mark.parametrize("n", [1, 2, 4])
def test_wash_out_of_tanks_in_series(n):
    """Erlang's distribution of the residence time."""
    p, _, p.steps = tanks_in_series(n)
    tau = p.starts["T0"][:2].sum() / 5.0
    for t, _, s, *_ in run(p, 3000).rows([200, 1000, 3000]):
        assert s[f"s{n}"].n[1] / 5 == pytest.approx(gammainc(n, t / tau), abs=1e-5)


@pytest.mark.parametrize("flow", [80.0, 20.0])
def test_level_is_a_straight_line(flow):
    p, _, _ = tank()
    p.steps = [Step("feed:in:flow", flow, at=100.0)]
    A, v = p.units["T"].shape.area, p.f.phase("liquid", 300.0, P0, ONE).v
    for t, views, *_ in run(p, 600).rows([100, 350, 600]):
        assert views["T"].values["level"] == pytest.approx((1.0 + (flow - 50) * v * (t - 100)) / A, rel=1e-6)


@pytest.mark.parametrize(("T_in", "flow"), [(340.0, 50.0), (280.0, 50.0), (340.0, 90.0)])
def test_temperature_of_a_blend(T_in, flow):
    p, _, _ = tank()
    p.steps = [Step("feed:in:temperature", T_in, at=0.0), Step("feed:in:flow", flow, at=0.0)]
    h = lambda T: p.f.phase("liquid", T, P0, ONE).h  # noqa: E731
    N0 = p.starts["T"][0]
    ode = lambda t, y: [flow * (h(T_in) - h(y[0])) / (N0 + (flow - 50) * t) / ((h(y[0] + 0.05) - h(y[0] - 0.05)) / 0.1)]  # noqa: E731
    exact = solve_ivp(ode, (0, 900), [300.0], rtol=1e-9, atol=1e-9).y[0, -1]
    assert state(run(p, 900), 900)[3] == pytest.approx(exact, abs=1e-4)


def test_heat_lost_to_the_surroundings():
    w = fluid(WATER, "IDEAL")
    t, p = Tank(w, Shape(1.0, 2.0), P0, Heating(loss=500.0, surroundings=290.0)), Plant(w)
    y = t.start(360.0, ONE, 1.0)
    p.add("T", t, y)
    T = run(p, 20000).rows([20000])[0][1]["T"].values["temperature"]
    cp = lambda u: (w.liquid(u + 0.01, P0, ONE).h - w.liquid(u - 0.01, P0, ONE).h) / 0.02  # noqa: E731
    assert quad(lambda u: y[0] * cp(u) / (500 * (u - 290)), T, 360)[0] == pytest.approx(20000, rel=1e-5)


@pytest.mark.parametrize("flow_capacity", [1000.0, 8000.0])
def test_once_through_coolant(flow_capacity):
    """The coolant leaves at T + (T_in - T) exp(-UA/wc)."""
    w = fluid(WATER, "IDEAL")
    t, p = Tank(w, Shape(1.0, 2.0), P0, Heating(UA=2000.0, coolant=350.0, flow_capacity=flow_capacity)), Plant(w)
    y = t.start(300.0, ONE, 1.0)
    p.add("T", t, y)
    T = run(p, 3000).rows([3000])[0][1]["T"].values["temperature"]
    passed = flow_capacity * (1 - math.exp(-2000 / flow_capacity))
    h = lambda u: w.liquid(u, P0, ONE).h  # noqa: E731
    cp = lambda u: (h(u + 0.01) - h(u - 0.01)) / 0.02  # noqa: E731
    assert quad(lambda u: y[0] * cp(u) / (passed * (350 - u)), 300, T)[0] == pytest.approx(3000, rel=1e-5)


def test_lying_cylinder_runs_empty():
    """dV/dt = -A₀ √(2 g h) with the area of the surface of a lying cylinder, 2 L √(h (D - h))."""
    w = fluid(WATER, "IDEAL")
    shape, hole = Shape(2.0, 5.0, horizontal=True), 2e-3
    t, p = Tank(w, shape, P0), Plant(w)
    p.add("T", t, t.start(300.0, ONE, shape.volume / 2))
    p.outlet("out", "T", "out", Outlet("valve", hole * math.sqrt(2)))
    p.products = ["out"]
    level = run(p, 900).rows([900])[0][1]["T"].values["level"]
    assert quad(lambda h: 10 * math.sqrt(h * (2 - h)) / (hole * math.sqrt(2 * 9.80665 * h)), level, 1)[0] == pytest.approx(900, rel=2e-3)


def test_an_empty_tank_stops_giving():
    p, _, _ = tank()
    p.steps = [Step("feed:in:flow", 0.0, at=0.0)]
    r = run(p, 3000)  # 1 m³ lasts for 1100 s
    _, views, streams, *_ = r.rows([r.end])[0]
    assert views["T"].values["volume"] < 1e-3 and streams["out"].n[0] < 1.0


# ---- shapes
@pytest.mark.parametrize(("shape", "area"), [
    (dict(diameter=2.0, length=5.0), lambda h: math.pi),
    (dict(diameter=2.0, length=5.0, horizontal=True), lambda h: 10 * math.sqrt(h * (2 - h))),
    (dict(diameter=2.0, length=5.0, horizontal=True, heads="ellipsoidal"), lambda h: 10 * math.sqrt(h * (2 - h)) + math.pi / 2 * h * (2 - h)),
    (dict(diameter=2.0, length=5.0, heads="ellipsoidal"), lambda h: math.pi * (1 - (1 - 2 * h) ** 2 if h < 0.5 else 1 - (2 * h - 11) ** 2 if h > 5.5 else 1.0)),
], ids=["standing", "lying", "lying-ellipsoidal", "standing-ellipsoidal"])
def test_level_and_area_of_the_surface(shape, area):
    s = Shape(**shape)
    assert quad(area, 0, s.height, points=[0.5, s.height - 0.5], limit=200)[0] == pytest.approx(s.volume, rel=1e-6)
    for share in (0.1, 0.4, 0.9):
        volume = quad(area, 0, share * s.height, points=[p for p in (0.5, 5.5) if p < share * s.height] or None, limit=200)[0]
        assert s.level(volume) == pytest.approx(share * s.height, abs=2e-4)
    assert s.level(0.0) == 0 and s.level(s.volume) == pytest.approx(s.height)


def test_a_shape_without_size_is_refused():
    with pytest.raises(ValueError):
        Shape(0.0, 1.0)


def test_level_rises_when_the_liquid_warms():
    p, _, _ = jacketed_tank()
    p.steps = [Step("feed:in:flow", 0.0, at=0.0), Step("outlet:T:out", 0.0, at=0.0), Step("unit:T:coolant_temperature", 360.0, at=0.0)]
    a, b = (row[1]["T"].values for row in run(p, 4000).rows([0, 4000]))
    v = lambda T: p.f.phase("liquid", T, P0, ONE).v  # noqa: E731
    assert b["level"] / a["level"] == pytest.approx(v(b["temperature"]) / v(300.0), rel=1e-7) and b["level"] > a["level"]


# ---- reactors
def laws_of(f, *laws):
    return Reactions(parse_rate_laws(list(laws), f.ids, f.th))


def reactor(f, laws, z0, z_in, T, F, end, volume=1.0, heating=None):
    t, p = Tank(f, Shape(1.0, 4.0), 2e5, heating, laws), Plant(f)
    p.feed("in", F, T, 2e5, np.array(z_in))
    p.add("R", t, t.start(T, np.array(z0), volume), {"in": "in"})
    p.outlet("out", "R", "out", Outlet("flow", F))
    p.products = ["out"]
    return p, run(p, end).rows([end])[0][1]["R"]


def test_second_order_reaction():
    f, _, _ = isomers()
    k, T, F, end = 2e-7, 320.0, 5.0, 2000.0
    laws = laws_of(f, {"stoichiometry": {"a": -1, "b": 1}, "k0": k, "Ea": 0.0, "orders": {"a": 2}})
    _, view = reactor(f, laws, [1, 0], [1, 0], T, F, end)
    C = 1 / f.phase("liquid", T, 2e5, np.array([1.0, 0.0])).v
    exact = solve_ivp(lambda t, c: F * (C - c) / C - k * c**2, (0, end), [C], rtol=1e-10, atol=1e-8).y[0, -1] / C
    assert exact < 0.7 and view.out["out"].z[0] == pytest.approx(exact, rel=1e-5)


def test_forward_and_back_reach_equilibrium():
    f, _, _ = isomers()
    laws = laws_of(f, {"stoichiometry": {"a": -1, "b": 1}, "k0": 3e-3, "Ea": 0.0, "orders": {"a": 1}}, {"stoichiometry": {"a": 1, "b": -1}, "k0": 1e-3, "Ea": 0.0, "orders": {"b": 1}})
    _, view = reactor(f, laws, [1, 0], [1, 0], 320.0, 1e-6, 1000.0)
    assert view.out["out"].z[1] == pytest.approx(0.75 * (1 - math.exp(-4e-3 * 1000)), abs=1e-6)


def test_reactions_in_series():
    f = fluid((("a", "o-Xylene", "95-47-6"), ("b", "o-Xylene b", "95-47-6"), ("c", "o-Xylene c", "95-47-6")), "IDEAL")
    k1, k2 = 2e-3, 1e-3
    laws = laws_of(f, *({"stoichiometry": {x: -1, y: 1}, "k0": k, "Ea": 0.0, "orders": {x: 1}} for x, y, k in (("a", "b", k1), ("b", "c", k2))))
    _, view = reactor(f, laws, [1, 0, 0], [1, 0, 0], 320.0, 1e-6, 700.0)
    assert view.out["out"].z[1] == pytest.approx(k1 / (k2 - k1) * (math.exp(-k1 * 700) - math.exp(-k2 * 700)), abs=1e-6)


def test_heat_of_reaction_warms_an_adiabatic_reactor():
    """n h(T, x) stays the same in a closed adiabatic tank at constant pressure."""
    f = fluid((("a", "o-Xylene", "95-47-6"), ("b", "p-Xylene", "106-42-3")), "IDEAL")
    laws = laws_of(f, {"stoichiometry": {"a": 1, "b": -1}, "k0": 1e-3, "Ea": 0.0, "orders": {"b": 1}})
    t, p = Tank(f, Shape(1.0, 4.0), 2e5, reactions=laws), Plant(f)
    p.add("R", t, t.start(320.0, np.array([0.0, 1.0]), 1.0))
    s = run(p, 5000).rows([5000])[0][1]["R"].out["out"]
    assert s.z[0] == pytest.approx(1 - math.exp(-5), rel=1e-6)
    assert f.phase("liquid", s.T, 2e5, s.z).h == pytest.approx(f.phase("liquid", 320.0, 2e5, np.array([0.0, 1.0])).h, abs=0.01)


@pytest.mark.parametrize("end", [300.0, 3000.0])
def test_activation_energy_against_scipy(end):
    f, _, _ = isomers()
    Ea, k0 = 6e4, 5e6
    laws = laws_of(f, {"stoichiometry": {"a": -1, "b": 1}, "k0": k0, "Ea": Ea, "orders": {"a": 1}})
    t, p = Tank(f, Shape(1.0, 4.0), 2e5, Heating(duty=2e4), laws), Plant(f)
    y = t.start(300.0, np.array([1.0, 0.0]), 1.0)
    p.add("R", t, y)
    N, h = y[:2].sum(), lambda T: f.phase("liquid", T, 2e5, np.array([1.0, 0.0])).h
    s = solve_ivp(lambda t, u: [2e4 / N / ((h(u[0] + 0.05) - h(u[0] - 0.05)) / 0.1), -k0 * math.exp(-Ea / R / u[0]) * u[1]], (0, end), [300.0, 1.0], rtol=1e-9, atol=1e-10).y[:, -1]
    out = run(p, end).rows([end])[0][1]["R"].out["out"]
    assert (out.T, out.z[0]) == pytest.approx((s[0], s[1]), rel=1e-5)


def test_cells_approach_plug_flow():
    """The error against exp(-kτ) halves when the number of cells doubles."""
    errors = []
    for cells in (5, 10, 20, 40):
        p, _, _ = tubular_reactor(cells)
        errors.append(p.units["R"].view(p.starts["R"]).out["out"].z[0] - math.exp(-1.5))
    assert all(a / b == pytest.approx(2, abs=0.2) for a, b in zip(errors, errors[1:]))


@pytest.mark.parametrize("factor", [0.5, 2.0])
def test_tubular_reactor_at_another_flow(factor):
    p, _, _ = tubular_reactor(8)
    F = p.feeds["in"].F
    p.steps = [Step("feed:in:flow", factor * F, at=0.0)]
    s = run(p, 12000).rows([12000])[0][2]["out"]
    assert s.n[0] / s.n.sum() == pytest.approx((1 + 1.5 / factor / 8) ** -8, rel=2e-3)  # the cells hold up to 0.5 % more to pass twice the flow


def test_a_temperature_front_travels_through_a_line():
    """Without a wall the front moves with the fluid: Erlang's distribution of eight cells."""
    f = fluid(WATER, "IDEAL")
    line, p = Line(f, 1.0, 2e5, 2e5, "liquid", 8), Plant(f)
    F = 100.0
    p.feed("in", F, 300.0, 2e5, ONE)
    y = line.start(Flow(F * ONE, F * f.phase("liquid", 300.0, 2e5, ONE).h), 300.0)
    p.add("L", line, y, {"in": "in"})
    p.outlet("out", "L", "out")
    p.products = ["out"]
    p.steps = [Step("feed:in:temperature", 301.0, at=0.0)]
    N = y.reshape(8, -1)[:, 0].sum()
    for t, views, *_ in run(p, 900).rows([300, 600, 900]):
        assert views["L"].values["temperature"] - 300 == pytest.approx(gammainc(8, 8 * t * F / N), abs=2e-3)


# ---- column A of Skogestad: the same stages written out for SciPy
def stages(x, M, F, zF, LT, VB, D, B):
    """dx/dt and dM/dt with α = 1.5; stage 0 is the reboiler, 40 the condenser, the feed enters stage 20 (S. Skogestad, colamod.m)."""
    y = 1.5 * x / (1 + 0.5 * x)
    L = np.where(np.arange(41) <= 20, 3.706, 2.706) + (M - 0.5) / 0.063
    L[40], V = LT, np.full(41, VB)
    dM, dMx = np.zeros(41), np.zeros(41)
    dM[1:40] = L[2:41] - L[1:40]
    dMx[1:40] = L[2:41] * x[2:41] - L[1:40] * x[1:40] + V[0:39] * y[0:39] - V[1:40] * y[1:40]
    dM[20] += F
    dMx[20] += F * zF
    dM[0], dMx[0] = L[1] - VB - B, L[1] * x[1] - VB * y[0] - B * x[0]
    dM[40], dMx[40] = VB - LT - D, VB * y[39] - (LT + D) * x[40]
    return (dMx - x * dM) / M, dM


@pytest.mark.parametrize(("target", "to"), [("feed:in:flow", 1.1), ("feed:in:x:l", 0.55), ("unit:C:reflux", 2.8), ("unit:C:duty", None)])
def test_column_a_against_its_own_equations(target, to):
    p = column_a()
    r = run(p, 20000, rtol=1e-7)
    rest = r.last[p.slices["C"]].copy()
    p = column_a(rest)
    unit = p.units["C"]
    now = {"F": 1.0, "zF": 0.5, "LT": 2.706, "VB": 3.206}
    if to is None:
        to = unit.inputs()["duty"] * 1.02
        now["VB"] *= 1.02
    else:
        now[{"feed:in:flow": "F", "feed:in:x:l": "zF", "unit:C:reflux": "LT"}[target]] = to
    p.steps = [Step(target, to, at=0.0)]
    x = run(p, 100, rtol=1e-7).rows([100])[0][1]["C"].parts[1][:, 0][::-1]
    x0 = column_a(rest).units["C"].view(rest).parts[1][:, 0][::-1]

    def ode(t, u):
        a, M = u[:41], u[41:]
        dx, dM = stages(a, M, **now, D=0.5 + 10 * (M[40] - 0.5), B=0.5 + 10 * (M[0] - 0.5))
        return np.concatenate([dx, dM])

    s = solve_ivp(ode, (0, 100), np.concatenate([x0, np.full(41, 0.5)]), method="LSODA", rtol=1e-9, atol=1e-11).y[:41, -1]
    assert np.max(abs(s - x0)) > 1e-3 and x == pytest.approx(s, abs=2e-5)


# ---- exchanger
@pytest.mark.parametrize("counter", [True, False])
@pytest.mark.parametrize(("target", "to"), [("feed:h:temperature", 370.0), ("feed:c:flow", 35.0)])
def test_exchanger_goes_to_the_new_steady_state(counter, target, to):
    """Cell by cell: heat = UA/N (T_hot - T_cold), solved separately."""
    from scipy.optimize import root

    p, _, _ = exchanger(counter)
    p.steps = [Step(target, to, at=0.0)]
    r = run(p, 1000)
    v, f, e = r.rows([1000])[0][1]["E"].values, p.f, p.units["E"]
    hot, cold = np.array([0.9, 0.1]), np.array([0.1, 0.9])
    Th, Fc = (to if target.startswith("feed:h") else 360.0), (to if target.startswith("feed:c") else 25.0)
    h = lambda z, T: f.phase("liquid", T, 3e5, z).h  # noqa: E731

    def rest(u):
        a, b = u[:4], u[4:]  # hot along its way; cold by place
        heat = e.UA / 4 * (a - b)
        out = [20 * (h(hot, Th if k == 0 else a[k - 1]) - h(hot, a[k])) - heat[k] for k in range(4)]
        for k in range(4):
            before = k + 1 if counter else k - 1
            out.append(Fc * (h(cold, b[k]) - h(cold, b[before] if 0 <= before < 4 else 300.0)) - heat[k])
        return np.array(out) / 1e4

    s = root(rest, np.concatenate([np.linspace(355, 340, 4), np.linspace(325, 305, 4)]), tol=1e-11).x
    assert (v["hot_temperature"], v["cold_temperature"]) == pytest.approx((s[3], s[4] if counter else s[7]), abs=1e-4)


def test_a_heavy_wall_answers_later():
    seen = []
    for wall in (1e4, 1e6):
        p, _, p.steps = exchanger(wall=wall)
        rows = run(p, 5000).rows([0, 30, 5000])
        a, b, c = (row[1]["E"].values["cold_temperature"] for row in rows)
        seen.append(((b - a) / (c - a), c))
    assert seen[0][0] > 2 * seen[1][0] and seen[0][1] == pytest.approx(seen[1][1], abs=1e-4)


# ---- boiling, condensing and pressure
@pytest.mark.parametrize("factor", [0.8, 1.2, 1.5])
def test_boil_up_follows_the_duty(factor):
    """At the new steady pressure the vapour carries the duty away: F_v h_v = F_l h_l + Q while the liquid level moves."""
    p, _, _ = water_kettle()
    v = p.units["V"]
    Q = v.heat.duty * factor
    p.steps = [Step("unit:V:duty", Q, at=0.0)]
    p.steps.append(Step("outlet:V:vapor", 1.0, at=0.0))
    r = run(p, 6000 / factor)
    a, b = (r.rows([share * r.end])[0] for share in (0.98, 1.0))
    s, view = b[2]["gas"], b[1]["V"]
    h_l = view.out["liquid"].h
    spare = 5.0 * p.feeds["in"].h + Q - 5.0 * h_l  # W left after the feed has reached the boiling point
    stored = (b[1]["V"].values["temperature"] - a[1]["V"].values["temperature"]) / (b[0] - a[0])
    assert abs(stored) < 1e-4
    assert s.n[0] * (view.out["vapor"].h - h_l) == pytest.approx(spare, rel=3e-3)


def test_condenser_takes_what_its_area_passes():
    """Vapour of a pure component condenses in a cooled vessel: at rest F λ = UA (T - T_c)."""
    f = fluid(WATER, "IDEAL")
    v, p = Vessel(f, Shape(1.0, 2.0), Heating(UA=5000.0, coolant=350.0)), Plant(f)
    y = v.start(390.0, float(f.th.props.VaporPressures[0](390.0)), ONE, 0.2, (ONE, ONE))
    p.feed("in", 4.0, 400.0, 1.5e5, ONE, h=f.vapour(400.0, 1.5e5, ONE).h)
    p.add("V", v, y, {"in": "in"})
    p.outlet("liq", "V", "liquid", Outlet("flow", 4.0))
    p.products = ["liq"]
    row = run(p, 40000).rows([40000])[0][1]["V"]
    T = row.values["temperature"]
    assert 4.0 * (p.feeds["in"].h - row.out["liquid"].h) == pytest.approx(5000 * (T - 350), rel=1e-4)
    assert row.values["pressure"] == pytest.approx(float(f.th.props.VaporPressures[0](T)), rel=2e-3)


@pytest.mark.parametrize(("coolant", "share"), [(345.0, 1.0), (360.0, 1.0), (350.0, 0.5)])
def test_condenser_with_other_coolant_and_load(coolant, share):
    """The temperature difference carries the load: T - T_c grows with it, and the pressure is the vapour pressure."""
    p, _, _ = condenser()
    v = p.units["V"]
    UA = v.heat.UA
    p.steps = [Step("unit:V:coolant_temperature", coolant, at=0.0), Step("feed:in:flow", 4 * share, at=0.0), Step("outlet:V:liquid", 4 * share, at=0.0)]
    row = run(p, 30000).rows([30000])[0][1]["V"]
    T = row.values["temperature"]
    assert UA * (T - coolant) == pytest.approx(4 * share * (p.feeds["in"].h - row.out["liquid"].h), rel=1e-4)
    assert row.values["pressure"] == pytest.approx(float(p.f.th.props.VaporPressures[0](T)), rel=2e-3)


@pytest.mark.parametrize(("start", "end"), [(10e5, 20.0), (10e5, 60.0), (1.2e5, 30.0)])
def test_gas_vessel_blows_down(start, end):
    """Adiabatic vessel of nitrogen against n' = -F(P), (n u)' = -F h with the valve equation written out (choked, choked, not choked)."""
    f, C = fluid(N2, "IDEAL"), 1e-4
    v, p = Vessel(f, Shape(1.0, 1.0)), Plant(f)
    y = v.start(300.0, start, ONE)
    p.add("V", v, y)
    p.outlet("gas", "V", "vapor", Outlet("valve", C))
    p.products = ["gas"]
    V, M = v.shape.volume, float(f.MW[0])
    h = lambda T: f.vapour(T, 1e5, ONE).h  # noqa: E731

    def ode(t, u):
        n, T = u
        P = n * R * T / V
        x = min(1 - P0 / P, 0.7)
        F = C * (1 - x / 2.1) * drive(x * P) / math.sqrt(R * T / P * M) if P > P0 else 0.0
        return [-F, -F * R * T / n / ((h(T + 0.05) - h(T - 0.05)) / 0.1 - R)]

    s = solve_ivp(ode, (0, end), [y[0], 300.0], rtol=1e-9, atol=1e-9, method="LSODA").y[:, -1]
    a = run(p, end).rows([end])[0][1]["V"].values
    assert (a["temperature"], a["pressure"]) == pytest.approx((s[1], s[0] * R * s[1] / V), rel=1e-5)
    if start / P0 > 5:  # the state follows an isentrope with γ = 1.4
        assert a["pressure"] / start == pytest.approx((a["temperature"] / 300) ** 3.5, rel=2e-2)


def test_three_vessels_end_at_one_pressure():
    p, _, _ = gas_vessels((9e5, 3e5, 1e5), 1)
    r = run(p, 60000)
    n0 = sum(p.starts[k][0] for k in p.units)
    views = r.rows([60000])[0][1]
    pressures = [v.values["pressure"] for v in views.values()]
    assert pressures == pytest.approx([pressures[0]] * 3, rel=1e-3)
    assert sum(v.parts[0].sum() for v in views.values()) == pytest.approx(n0, rel=1e-9)
    volumes = [u.shape.volume for u in p.units.values()]
    assert pressures[0] == pytest.approx((9e5 * volumes[0] + 3e5 * volumes[1] + 1e5 * volumes[2]) / sum(volumes), rel=2e-3)  # U, hence PV/(γ-1), is kept


def test_nothing_flows_backwards():
    p, _, _ = gas_vessels((1e5, 5e5), 1)
    r = run(p, 100)
    assert r.rows([100])[0][2]["s0"].n[0] == 0 and far(state(r, 100), state(r, 0)) < 1e-9


def test_pressure_of_a_drum_is_held():
    p, _, _ = pressure_loop()
    p.steps = [Step("unit:V:duty", 1e5, at=0.0), Step("setpoint:0", 1.1e5, at=400.0)]
    r = run(p, 1000)
    a, b = (row[1]["V"].values["pressure"] for row in r.rows([399, 1000]))
    assert a == pytest.approx(P0, rel=1e-3) and b == pytest.approx(1.1e5, rel=1e-3)


def test_drum_at_another_feed_is_the_flash():
    """With the level held and the pressure controlled the drum ends at the flash at given pressure and enthalpy."""
    p, _, _ = pressure_loop()
    p.loops.append(PID("unit:V:level", "outlet:V:liquid", -200.0, 100.0, lower=0.0))
    p.steps = [Step("feed:in:x:b", 0.52, at=0.0), Step("feed:in:flow", 24.0, at=0.0)]
    r = run(p, 4000)
    _, views, s, *_ = r.rows([4000])[0]
    z, f = np.array([0.52, 0.48]), p.f
    from scipy.optimize import brentq

    h = s["in"].H / 24
    T = brentq(lambda T: p.enthalpy(T, P0, z) - h, 355, 380, xtol=1e-8)
    beta, x, y = f.split(T, P0, z)
    v = views["V"]
    assert v.values["temperature"] == pytest.approx(T, abs=0.02) and s["gas"].n.sum() / 24 == pytest.approx(beta, abs=1e-3)
    assert v.out["vapor"].z == pytest.approx(y, abs=2e-4) and v.out["liquid"].z == pytest.approx(x, abs=2e-4)


# ---- vapour and liquid with finite exchange
def transfer(kA, hA, end, Q=1e5):
    f = fluid()
    u, p = TransferVessel(f, Shape(1.0, 2.0), kA, hA), Plant(f)
    p.add("V", u, u.start(370.0, P0, np.array([0.5, 0.5]), 0.5))
    p.steps = [Step("unit:V:duty", Q, at=0.0)]
    return run(p, end).rows([end])[0][1]["V"].values


def test_faster_exchange_comes_closer_to_equilibrium():
    gaps = [transfer(kA, 1e3 * kA, 200)["temperature"] - transfer(kA, 1e3 * kA, 200)["vapour_temperature"] for kA in (3.0, 30.0, 300.0)]
    assert gaps[0] > gaps[1] > gaps[2] > 0 and gaps[1] / gaps[2] == pytest.approx(10, rel=0.3)


def test_no_exchange_leaves_the_vapour_alone():
    """Without exchange the vapour is only squeezed by the expanding liquid: P v^γ stays, and its temperature hardly moves."""
    v = transfer(1e-9, 1e-9, 100)
    assert v["vapour_temperature"] - 370 < 2 and v["temperature"] - 370 > 5


def test_phases_drift_together_again():
    f = fluid()
    u, p = TransferVessel(f, Shape(1.0, 2.0), 30.0, 3e4), Plant(f)
    p.add("V", u, u.start(370.0, P0, np.array([0.5, 0.5]), 0.5))
    p.steps = [Step("unit:V:duty", 1e5, at=0.0), Step("unit:V:duty", 0.0, at=100.0)]
    v = run(p, 3000).rows([3000])[0][1]["V"].values
    e, q = Vessel(f, Shape(1.0, 2.0)), Plant(f)
    q.add("V", e, e.start(370.0, P0, np.array([0.5, 0.5]), 0.5))
    q.steps = [Step("unit:V:duty", 1e5, at=0.0), Step("unit:V:duty", 0.0, at=100.0)]
    w = run(q, 3000).rows([3000])[0][1]["V"].values
    assert v["vapour_temperature"] == pytest.approx(v["temperature"], abs=1e-3)
    assert v["temperature"] == pytest.approx(w["temperature"], abs=0.02) and v["pressure"] == pytest.approx(w["pressure"], rel=1e-3)


# ---- control
def test_proportional_control_leaves_an_offset():
    p, _ = tank_loop(integral_time=math.inf)
    p.steps = [Step("feed:in:flow", 13.0, at=0.0)]
    level = run(p, 60000).rows([60000])[0][1]["T"].values["level"]
    assert level == pytest.approx(2.0 + 3 / 100, rel=1e-6)


def test_integral_action_removes_it():
    p, _ = tank_loop()
    p.steps = [Step("feed:in:flow", 13.0, at=0.0)]
    row = run(p, 30000).rows([30000])[0]
    assert row[1]["T"].values["level"] == pytest.approx(2.0, abs=1e-6) and row[2]["out"].n[0] == pytest.approx(13, rel=1e-6)


@pytest.mark.parametrize(("name", "lag"), [("sensor_time", 60.0), ("actuator_time", 60.0)])
def test_lag_of_sensor_and_actuator(name, lag):
    p, tank_ = tank_loop(**{name: lag})
    p.steps = [Step("feed:in:flow", 13.0, at=0.0)]
    a = p.f.phase("liquid", 300.0, P0, ONE).v / tank_.shape.area

    def ode(t, y):
        h, I, z = y
        seen = z if name == "sensor_time" else h
        wish = 10 - 100 * (2.0 - seen) + I
        u = wish if name == "sensor_time" else z
        return [(13 - u) * a, -100 * (2.0 - seen) / 400 + 0.0, ((h if name == "sensor_time" else wish) - z) / lag]

    s = solve_ivp(ode, (0, 2000), [2.0, 0.0, 2.0 if name == "sensor_time" else 10.0], rtol=1e-10, atol=1e-12, dense_output=True)
    for t, views, *_ in run(p, 2000).rows([300, 2000]):
        assert views["T"].values["level"] == pytest.approx(s.sol(t)[0], abs=2e-5)


@pytest.mark.parametrize("weight", [0.0, 0.5])
def test_setpoint_weight_takes_the_kick_away(weight):
    """Right after a step of the setpoint the output moves by K b Δr."""
    p, _ = tank_loop(weight=weight, lower=-1e3, upper=1e3)
    p.steps = [Step("setpoint:0", 2.05, at=10.0)]
    r = run(p, 20000)
    assert r.rows([10.001])[0][2]["out"].n[0] == pytest.approx(10 - 100 * weight * 0.05, abs=1e-3)
    assert r.rows([20000])[0][1]["T"].values["level"] == pytest.approx(2.05, abs=1e-5)


@pytest.mark.parametrize(("low", "high", "flow", "limit"), [(0.0, 11.0, 13.0, 11.0), (9.0, 200.0, 5.0, 9.0)])
def test_output_stays_within_its_limits(low, high, flow, limit):
    p, _ = tank_loop(lower=low, upper=high)
    p.steps = [Step("feed:in:flow", flow, at=0.0)]
    rows = run(p, 3000).rows(list(np.linspace(0, 3000, 40)))
    out = np.array([row[2]["out"].n[0] for row in rows])
    assert out.min() >= low - 1e-9 and out.max() <= high + 1e-9 and out[-1] == pytest.approx(limit)


# ---- delays
def test_delays_in_series_add_up():
    f, _, _ = isomers()
    p = Plant(f)
    p.feed("in", 2.0, 320.0, 2e5, np.array([1.0, 0.0]))
    p.delay("a", "in", 40.0)
    p.delay("b", "a", 60.0)
    t = Tank(f, Shape(1.0, 2.0), 2e5)
    p.add("T", t, t.start(320.0, np.array([1.0, 0.0]), 0.2), {"in": "b"})
    p.outlet("out", "T", "out", Outlet("flow", 2.0))
    p.products = ["out"]
    p.steps = [Step("feed:in:x:b", 1.0, at=10.0)]
    s = {t: (row["a"].n[1] / 2, row["b"].n[1] / 2) for t, _, row, *_ in run(p, 100).rows([29, 31, 59, 61.5])}
    assert (s[29][0], s[31][0]) == pytest.approx((0, 1), abs=2e-3) and (s[59][1], s[61.5][1]) == pytest.approx((0, 1), abs=2e-3)


def test_heat_arrives_with_the_material():
    f = fluid(WATER, "IDEAL")
    p = Plant(f)
    p.feed("in", 4.0, 300.0, 2e5, ONE)
    p.delay("late", "in", 100.0)
    t = Tank(f, Shape(1.0, 2.0), 2e5)
    p.add("T", t, t.start(300.0, ONE, 0.2), {"in": "late"})
    p.outlet("out", "T", "out", Outlet("flow", 4.0))
    p.products = ["out"]
    p.steps = [Step("feed:in:temperature", 320.0, at=5.0)]
    rows = {t: s for t, _, s, *_ in run(p, 60).rows([29, 31, 60])}
    old, new = (f.phase("liquid", T, 2e5, ONE).h * 4 for T in (300.0, 320.0))
    assert rows[29]["late"].H == pytest.approx(old, abs=20) and rows[31]["late"].H == pytest.approx(new, abs=20)


def test_nothing_arrives_while_the_line_stands_still():
    f, _, _ = isomers()
    p, z = Plant(f), np.array([1.0, 0.0])
    p.feed("in", 2.0, 320.0, 2e5, z)
    p.delay("late", "in", 100.0)
    t = Tank(f, Shape(1.0, 2.0), 2e5)
    p.add("T", t, t.start(320.0, z, 0.2), {"in": "late"})
    p.outlet("out", "T", "out", Outlet("flow", 2.0))
    p.products = ["out"]
    p.steps = [Step("feed:in:x:b", 1.0, at=10.0), Step("feed:in:flow", 0.0, at=20.0), Step("feed:in:flow", 2.0, at=220.0)]
    s = {t: row["late"].n for t, _, row, *_ in run(p, 270).rows([100, 258, 262])}
    assert s[100].sum() == 0 and s[258][1] == pytest.approx(0, abs=2e-3) and s[262][1] == pytest.approx(2, abs=2e-3)  # 200 s later than without the stop


def test_history_reads_between_its_points():
    h = History()
    with pytest.raises(ValueError):
        h(0.0)
    for t, v in ((0.0, 1.0), (2.0, 5.0), (2.0, 3.0), (4.0, 3.0)):
        h.add(t, v)
    assert (h(-1), h(1.0), h(2.0), h(9.0)) == (1.0, 2.0, 3.0, 3.0)


def test_controller_sees_the_past():
    """A dead time in the loop: nothing moves until it has passed."""
    p, _ = tank_loop(dead_time=100.0)
    p.steps = [Step("feed:in:flow", 13.0, at=50.0)]
    rows = run(p, 400).rows([149, 200])
    slope = 3 * p.f.phase("liquid", 300.0, P0, ONE).v / p.units["T"].shape.area
    assert rows[0][2]["out"].n[0] == pytest.approx(10, abs=1e-6)
    assert rows[1][2]["out"].n[0] == pytest.approx(10 + 100 * slope * 50 + 100 * slope * 50**2 / 800, rel=1e-4)


# ---- schedule
def test_steps_come_in_the_order_of_time():
    p, tank_ = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", 10.0, at=300.0), Step("feed:in:flow", 20.0, at=100.0), Step("feed:in:flow", 0.0, at=200.0)]
    r = run(p, 400)
    assert [t for t, _ in r.log] == [100, 200, 300]
    assert r.rows([400])[0][1]["T"].values["level"] == pytest.approx(2.0, rel=1e-9)  # +10 and -10 mol/s for 100 s each


@pytest.mark.parametrize(("above", "flow", "value"), [(True, 15.0, 2.1), (False, 5.0, 1.9)])
def test_a_crossing_is_met_exactly(above, flow, value):
    p, tank_ = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", flow, at=0.0), Step(None, measure="unit:T:level", above=above, value=value)]
    r = run(p, 1e5)
    v = p.f.phase("liquid", 300.0, P0, ONE).v
    assert r.stop == "schedule" and r.end == pytest.approx(0.1 * tank_.shape.area / v / 5, rel=1e-6)


def test_a_condition_on_the_wrong_side_never_acts():
    p, _ = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", 15.0, at=0.0), Step("feed:in:flow", 0.0, measure="unit:T:level", above=False, value=1.9)]
    r = run(p, 1000)
    assert len(r.log) == 1 and r.stop is None


def test_a_new_order_replaces_a_ramp():
    p, tank_ = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", 20.0, ramp=100.0, at=0.0), Step("feed:in:flow", 10.0, at=50.0)]
    r = run(p, 200)
    v = p.f.phase("liquid", 300.0, P0, ONE).v
    assert r.rows([200])[0][1]["T"].values["level"] - 2.0 == pytest.approx(0.5 * 5 * 50 * v / tank_.shape.area, rel=1e-5)


# ---- the solver
def test_prothero_and_robinson():
    """y' = λ (y - cos t) - sin t has the solution cos t for every λ."""
    for lam in (-1.0, -1e3, -1e6):
        s = dae.solve(lambda t, y, a=lam: a * (y - math.cos(t)) - math.sin(t), (0, 5), np.array([1.0]), np.ones(1), 1e-7, 1e-9)
        assert s.y[-1][0] == pytest.approx(math.cos(5), abs=1e-6)


def test_oregonator_against_scipy():
    ode = lambda t, y: np.array([77.27 * (y[1] + y[0] * (1 - 8.375e-6 * y[0] - y[1])), (y[2] - (1 + y[0]) * y[1]) / 77.27, 0.161 * (y[0] - y[2])])  # noqa: E731
    a = solve_ivp(ode, (0, 100), [1, 2, 3], method="Radau", rtol=1e-10, atol=1e-10).y[:, -1]
    assert dae.solve(ode, (0, 100), np.array([1.0, 2, 3]), np.ones(3), 1e-8, 1e-9).y[-1] == pytest.approx(a, rel=1e-5)


@pytest.mark.parametrize("damping", [0.0, 0.3])
def test_oscillator_crosses_zero_on_time(damping):
    w = math.sqrt(1 - damping**2)
    s = dae.solve(lambda t, y: np.array([y[1], -y[0] - 2 * damping * y[1]]), (0, 10), np.array([1.0, -damping]), np.ones(2), 1e-8, 1e-10, events=[lambda t, y: y[0]])
    assert s.event == 0 and s.t[-1] == pytest.approx(math.pi / 2 / w, rel=1e-6)


def test_circuit_with_an_algebraic_current():
    """RC with a diode: i = I_s (exp((U - u)/V_T) - 1), u' = i/C; the diode's voltage has an exact course."""
    I, V, U = 1e-3, 0.05, 0.3
    s = dae.solve(lambda t, y: np.array([y[1], I * math.expm1((U - y[0]) / V) - y[1]]), (0, 20), dae.consistent(lambda t, y: np.array([y[1], I * math.expm1((U - y[0]) / V) - y[1]]), 0.0, np.array([0.0, 0.1]), np.array([1, 0]), np.ones(2)),
                  np.array([1, 0]), 1e-8, 1e-10)
    # w = exp(-(U-u)/V): w' = I/V (1 - w)
    exact = U + V * math.log(1 - (1 - math.exp(-U / V)) * math.exp(-I / V * 20))
    assert s.y[-1][0] == pytest.approx(exact, rel=1e-6)


def test_start_values_that_do_not_exist():
    with pytest.raises(dae.DAEError):  # z² = -1
        dae.consistent(lambda t, y: np.array([y[0], y[1] ** 2 + 1]), 0.0, np.array([1.0, 1.0]), np.array([1, 0]), np.ones(2))
    with pytest.raises(dae.DAEError):  # the algebraic equation does not hold z: an index of 2
        dae.consistent(lambda t, y: np.array([y[1], y[0] - math.sin(t)]), 0.0, np.array([0.5, 1.0]), np.array([1, 0]), np.ones(2))


def test_too_many_steps_are_reported():
    with pytest.raises(dae.DAEError) as told:
        dae.solve(lambda t, y: np.array([y[1], -1e6 * y[0]]), (0, 100), np.array([1.0, 0.0]), np.ones(2), max_steps=50)
    assert told.value.reason == "steps"


def test_largest_step_is_kept():
    s = dae.solve(lambda t, y: -y, (0, 10), np.array([1.0]), np.ones(1), max_step=0.25)
    assert max(np.diff(s.t)) <= 0.25 + 1e-12 and s.y[-1][0] == pytest.approx(math.exp(-10), rel=1e-4)


def test_trace_components_do_not_slow_it_down():
    """Found on the live site: a component that is absent swings around zero, and cutting it off there made the steps collapse."""
    r = ask(example("toluene-cooler-shell-and-tube.opd.json"), units={"E-101": {"hot_volume": 0.1, "cold_volume": 0.1, "wall_heat_capacity": 2e5, "cells": 10}}, duration=3600,
            changes=[{"target": "feed:S1:temperature", "value": 375, "time": 60}])
    assert r["values"]["steps"]["value"] < 100
    # The steady solver, with the hot feed at 375 K, gives 903,790 W; ten cells in a row come 0.1 % lower.
    assert ends(r, "unit:E-101:duty")[1] == pytest.approx(902757, rel=1e-4) and ends(r, "stream:S4:x:toluene")[1] < 1e-9


# ---- from a solved flowsheet
@pytest.mark.parametrize(("name", "units"), [
    ("benzene-toluene-rigorous-column.opd.json", {"T-1": {"stage_holdup": 200, "stage_time": 5, "drum_diameter": 1.5, "drum_length": 3, "sump_diameter": 1.5, "sump_length": 3}}),
    ("flash-drum.opd.json", {"F-101": {"diameter": 1.0, "length": 2.5}}),
    ("toluene-cooler-shell-and-tube.opd.json", {"E-101": {"hot_volume": 0.1, "cold_volume": 0.1, "wall_heat_capacity": 2e5, "cells": 5}}),
])
def test_examples_start_at_rest(name, units):
    from test_distillation_column import ENGINE

    doc = example(name)
    steady = ENGINE.simulate(doc).document["results"]["streams"]
    r = ask(doc, units=units, duration=300)
    for sid, s in steady.items():
        if f"stream:{sid}:flow" in r["columns"]:
            assert ends(r, f"stream:{sid}:flow") == pytest.approx([s["molar_flow"]["value"]] * 2, rel=2e-4)
