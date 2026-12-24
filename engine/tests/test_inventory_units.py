"""Units with inventories against exact solutions and the steady solver (T471-T488, T534)."""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.kinetics import parse_rate_laws  # noqa: E402
from opd_engine.adapters.reference import _Thermo  # noqa: E402
from opd_engine.inventory import dae  # noqa: E402
from opd_engine.inventory.column import ColumnUnit  # noqa: E402
from opd_engine.inventory.fluid import G, Fluid, Phase, Shape, opening_share, valve_flow  # noqa: E402
from opd_engine.inventory.plant import PID, Outlet, Plant, Step  # noqa: E402
from opd_engine.inventory.units import Exchanger, Flow, Heating, Line, Reactions, Tank, TransferVessel, Vessel  # noqa: E402
from opd_engine.models import load  # noqa: E402

BT = (("b", "Benzene", "71-43-2"), ("t", "Toluene", "108-88-3"))
WATER = (("w", "Water", "7732-18-5"),)
SAME = (("a", "o-Xylene", "95-47-6"), ("b", "o-Xylene again", "95-47-6"))  # a reaction a -> b then has no heat and no change of volume


def fluid(components=BT, package="PR"):
    return Fluid(_Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "x", "components": [{"id": i, "name": n, "cas": c} for i, n, c in components],
                               "thermo": {"package": package}, "units": [], "streams": []})))


def run(plant, end, **options):
    result = plant.run(end, **options)
    assert abs(result.material_error) < 1e-6
    return result


# ---- the solver (T488, T489)
def test_radau_coefficients_and_order():
    from scipy.integrate._ivp import radau

    assert dae.REAL == pytest.approx(radau.MU_REAL, rel=1e-12)
    assert dae.ERROR == pytest.approx(radau.E, rel=1e-10)
    f = lambda t, y: np.array([-2 * y[0] + y[1], y[1] - math.cos(t)])  # y1 is algebraic: y0' = -2 y0 + cos t  # noqa: E731
    exact = lambda t: 0.4 * math.cos(t) + 0.2 * math.sin(t) + 0.6 * math.exp(-2 * t)  # noqa: E731
    for rtol in (1e-4, 1e-6, 1e-8):
        s = dae.solve(f, (0, 3), np.array([1.0, 1.0]), np.array([1, 0]), rtol, rtol)
        assert s.y[-1][0] == pytest.approx(exact(3), abs=5 * rtol)
        assert s(1.234)[0] == pytest.approx(exact(1.234), abs=50 * rtol)


def test_robertson_and_van_der_pol():
    """Reference of the Robertson problem at t = 40 (SciPy's Radau at 1e-12) and of Van der Pol at t = 2 from E. Hairer's test set."""
    from scipy.integrate import solve_ivp

    ode = lambda t, y: [-0.04 * y[0] + 1e4 * y[1] * y[2], 0.04 * y[0] - 1e4 * y[1] * y[2] - 3e7 * y[1] ** 2, 3e7 * y[1] ** 2]  # noqa: E731
    f = lambda t, y: np.array([*ode(t, y)[:2], y.sum() - 1])  # the third balance as an equation  # noqa: E731
    reference = solve_ivp(ode, (0, 40), [1, 0, 0], method="Radau", rtol=1e-11, atol=1e-14).y[:, -1]
    s = dae.solve(f, (0, 40), np.array([1.0, 0, 0]), np.array([1, 1, 0]), 1e-8, np.array([1e-10, 1e-14, 1e-10]))
    assert s.y[-1] == pytest.approx(reference, rel=1e-6)
    s = dae.solve(lambda t, y: np.array([y[1], ((1 - y[0] ** 2) * y[1] - y[0]) / 1e-6]), (0, 2), np.array([2.0, -0.66]), np.ones(2), 1e-6, 1e-8)
    assert s.y[-1] == pytest.approx([1.7061677321, -0.8928097010], rel=1e-4)


def test_events_and_failures():
    s = dae.solve(lambda t, y: np.array([y[1], -9.81]), (0, 10), np.array([10.0, 0]), np.ones(2), events=[lambda t, y: y[0]])
    assert s.event == 0 and s.t[-1] == pytest.approx(math.sqrt(20 / 9.81), rel=1e-10)
    with pytest.raises(dae.DAEError):  # y' = y² has no solution beyond t = 1
        dae.solve(lambda t, y: y**2, (0, 2), np.array([1.0]), np.ones(1))
    pattern = np.array([[1, 0, 0], [1, 1, 0], [0, 0, 1]], dtype=bool)
    assert sorted(len(g) for g in dae.groups(pattern)) == [1, 2]


# ---- vessels
def test_tank_empties_like_torricelli():
    w = fluid(WATER, "IDEAL")
    tank, A = Tank(w, Shape(1.0, 3.0), 101325.0), 1e-3
    p = Plant(w)
    p.add("T", tank, tank.start(300.0, np.ones(1), 2 * tank.shape.area))
    p.outlet("out", "T", "out", Outlet("valve", A * math.sqrt(2)))  # w = A √(2 ρ ΔP)
    p.products = ["out"]
    r = run(p, 400)
    for t, views, *_ in r.rows([100, 300, 400]):
        assert views["T"].values["level"] == pytest.approx((math.sqrt(2) - A / tank.shape.area * math.sqrt(2 * G) / 2 * t) ** 2, abs=1e-4)


def test_levels_of_shapes():
    lying = Shape(2.0, 5.0, horizontal=True)
    assert lying.level(0.5 * lying.volume) == pytest.approx(1.0, rel=1e-6)
    h = 0.6  # segment of a circle
    area = math.acos(1 - h) - (1 - h) * math.sqrt(2 * h - h * h)
    assert lying.level(area * 5) == pytest.approx(h, rel=1e-4)
    egg = Shape(2.0, 5.0, heads="ellipsoidal")
    assert egg.volume == pytest.approx(math.pi * 5 + 2 * math.pi * 2.0**3 / 24, rel=1e-9)


def test_jacket_heats_a_tank():
    """∫ m c dT / [UA (T_J - T)] = t, with the coolant at a constant temperature; and a wall and a jacket that store heat."""
    from scipy.integrate import quad

    w = fluid(WATER, "IDEAL")
    tank = Tank(w, Shape(1.0, 2.0), 101325.0, Heating(UA=2000.0, coolant=350.0))
    y = tank.start(300.0, np.ones(1), 1.0)
    N = y[0]
    p = Plant(w)
    p.add("T", tank, y)
    r = run(p, 3000)
    T = r.rows([3000])[0][1]["T"].values["temperature"]
    cp = lambda u: (w.liquid(u + 0.01, 101325.0, np.ones(1)).h - w.liquid(u - 0.01, 101325.0, np.ones(1)).h) / 0.02  # noqa: E731
    assert quad(lambda u: N * cp(u) / (2000 * (350 - u)), 300, T)[0] == pytest.approx(3000, rel=1e-5)
    held = Heating(UA=2000.0, coolant=350.0, flow_capacity=4000.0, held=1e6, wall=5e5)
    tank = Tank(w, Shape(1.0, 2.0), 101325.0, held)
    p = Plant(w)
    p.add("T", tank, tank.start(300.0, np.ones(1), 1.0))
    r = run(p, 20000)
    assert abs(r.energy_gap) < 1e-6 * abs(r.moved[1])
    assert r.rows([20000])[0][1]["T"].values["temperature"] == pytest.approx(350, abs=2)


def closed_drum(T=370.0, P=1.013e5, level=0.5):
    f = fluid()
    z = np.array([0.5, 0.5])
    v = Vessel(f, Shape(1.0, 2.0))
    return f, z, v, v.start(T, P, z, level)


def test_heated_closed_vessel_agrees_with_flashes():
    """At every moment T and P satisfy a separate flash of the contents, and U has risen by the heat."""
    f, z, v, y = closed_drum()
    p = Plant(f)
    p.add("V", v, y)
    p.steps = [Step("unit:V:duty", 2e5, at=0.0)]
    r = run(p, 600)
    assert abs(r.energy_gap) < 1e-6 * 1.2e8
    _, views, *_ = r.rows([600])[0]
    a = views["V"].values
    n, l, L, liquid, w, W, gas = views["V"].parts
    beta, x, yv = f.split(a["temperature"], a["pressure"], n / n.sum())
    assert beta == pytest.approx(W / n.sum(), rel=1e-3) and yv == pytest.approx(w / W, abs=1e-5)
    assert L * liquid.v + W * gas.v == pytest.approx(v.shape.volume, rel=1e-6)


def test_liquid_dries_up_and_comes_back():
    f = fluid()
    z = np.array([0.5, 0.5])
    v = Vessel(f, Shape(1.0, 2.0))
    p = Plant(f)
    p.add("V", v, v.start(372.0, 1.013e5, z, 0.002))
    p.steps = [Step("unit:V:duty", 3e4, at=0.0), Step("unit:V:duty", -3e4, at=300.0), Step("unit:V:duty", 0.0, at=600.0)]
    r = run(p, 700)
    start, middle, end = (row[1]["V"] for row in r.rows([0, 290, 700]))
    assert middle.values["level"] == 0 and end.values["level"] == pytest.approx(start.values["level"], rel=1e-3)
    assert end.values["temperature"] == pytest.approx(start.values["temperature"], abs=1e-3)
    assert end.values["pressure"] == pytest.approx(start.values["pressure"], rel=1e-4)


def test_gas_vessel_follows_the_ideal_gas():
    """Filling from a line at T0: an ideal gas ends at γ T0 from vacuum; here from a small start, by U = U0 + n h."""
    f = fluid((("n", "Nitrogen", "7727-37-9"),), "IDEAL")
    v = Vessel(f, Shape(1.0, 1.0))
    p = Plant(f)
    p.feed("in", 1.0, 300.0, 5e5, np.ones(1))
    p.add("V", v, v.start(300.0, 1e3, np.ones(1)), {"in": "in"})
    r = run(p, 100)
    s = r.rows([100])[0][1]["V"].values
    n = s["pressure"] * v.shape.volume / (8.31446261815324 * s["temperature"])
    n0 = 1e3 * v.shape.volume / (8.31446261815324 * 300)
    assert n == pytest.approx(n0 + 100, rel=1e-9)
    cp = lambda T: f.vapour(T, 1e5, np.ones(1)).h  # noqa: E731
    u = lambda T: cp(T) - 8.31446261815324 * T  # noqa: E731
    assert n * u(s["temperature"]) == pytest.approx(n0 * u(300.0) + 100 * cp(300.0), abs=1.0)  # of 870 kJ of flow work
    assert s["temperature"] == pytest.approx(1.4 * 300, rel=0.02)


def test_two_vessels_and_a_valve():
    """T481, T485: gas flows between two closed vessels until the pressures are equal; choking limits the flow at first."""
    f = fluid((("n", "Nitrogen", "7727-37-9"),), "IDEAL")
    p, C = Plant(f), 1e-5
    for name, P in (("A", 10e5), ("B", 1e5)):
        v = Vessel(f, Shape(1.0, 1.0))
        p.add(name, v, v.start(300.0, P, np.ones(1)), {"in": "s"} if name == "B" else None)
    p.outlet("s", "A", "vapor", Outlet("valve", C, to="B"))
    r = run(p, 4000)
    rows = r.rows([0, 1, 4000])
    assert rows[-1][1]["A"].values["pressure"] == pytest.approx(rows[-1][1]["B"].values["pressure"], rel=1e-3)
    assert rows[-1][1]["B"].values["pressure"] == pytest.approx(5.5e5, rel=1e-3)
    rho = 10e5 * 0.0280134 / (8.314462618 * 300)
    assert rows[0][2]["s"].n[0] * 0.0280134 == pytest.approx(C * (1 - 1 / 3) * math.sqrt(0.7 * 10e5 * rho), rel=1e-4)
    assert valve_flow(C, 1e5, 2e5, 1e-3, 0.02, True) == 0 and opening_share(1.0, "equal_percentage") == pytest.approx(1) and opening_share(0.0, "equal_percentage") == pytest.approx(0, abs=1e-12)


def test_finite_transfer_goes_to_equilibrium():
    """T483: with a large transfer the vessel behaves like the one in equilibrium; with a small one the phases drift apart."""
    f, z, v, y = closed_drum()
    ends = []
    for kA, hA in ((None, None), (3e3, 3e6), (3.0, 3e2)):
        unit = Vessel(f, Shape(1.0, 2.0)) if kA is None else TransferVessel(f, Shape(1.0, 2.0), kA, hA)
        p = Plant(f)
        p.add("V", unit, unit.start(370.0, 1.013e5, z, 0.5))
        p.steps = [Step("unit:V:duty", 1e5, at=0.0)]
        r = run(p, 300)
        assert abs(r.energy_gap) < 1e-5 * 3e7
        ends.append(r.rows([300])[0][1]["V"].values)
    assert ends[1]["temperature"] == pytest.approx(ends[0]["temperature"], abs=0.05)
    assert ends[1]["pressure"] == pytest.approx(ends[0]["pressure"], rel=2e-3)
    assert ends[2]["temperature"] - ends[2]["vapour_temperature"] > 0.2 and ends[2]["pressure"] < ends[0]["pressure"]


# ---- reactors and lines
def isomers():
    f = fluid(SAME, "IDEAL")
    k = 1e-3
    return f, k, Reactions(parse_rate_laws([{"stoichiometry": {"a": -1, "b": 1}, "k0": k, "Ea": 0.0, "orders": {"a": 1}}], f.ids, f.th))


def test_stirred_reactor_first_order():
    f, k, laws = isomers()
    z, tau, T = np.array([1.0, 0.0]), 1500.0, 320.0
    tank = Tank(f, Shape(1.0, 4.0), 2e5, reactions=laws)
    y = tank.start(T, z, 2.0)
    F = y[0] / tau
    p = Plant(f)
    p.feed("in", F, T, 2e5, z)
    p.add("R", tank, y, {"in": "in"})
    p.outlet("out", "R", "out", Outlet("flow", F))
    p.products = ["out"]
    for t, _, s, *_ in run(p, 6000).rows([500, 2000, 6000]):
        a = 1 / tau + k
        assert s["out"].n[0] / F == pytest.approx(1 / tau / a + (1 - 1 / tau / a) * math.exp(-a * t), rel=1e-5)


def test_tubular_reactor_and_line_are_cells_in_series():
    """The steady profile is (1 + kτ/N)^-N; a step at the inlet arrives as Erlang's distribution, damped by the reaction."""
    from scipy.special import gammainc

    f, k, laws = isomers()
    z, tau, T, n = np.array([1.0, 0.0]), 1500.0, 320.0, 10
    F = 2.0 / f.phase("liquid", T, 2e5, z).v / tau
    line = Line(f, 2.0, 2e5, 2e5, "liquid", n, laws)
    y = line.start(Flow(F * z, F * f.phase("liquid", T, 2e5, z).h), T)
    assert line.view(y).out["out"].z[0] == pytest.approx((1 + k * tau / n) ** -n, rel=1e-6)
    p = Plant(f)
    p.feed("in", F, T, 2e5, z)
    p.add("R", line, y, {"in": "in"})
    p.outlet("out", "R", "out")
    p.products = ["out"]
    p.steps = [Step("feed:in:x:b", 0.5, at=0.0)]
    for t, _, s, *_ in run(p, 4000).rows([500, 1500, 4000]):
        assert s["out"].n[0] / F == pytest.approx((1 + k * tau / n) ** -n * (1 - 0.5 * gammainc(n, (n / tau + k) * t)), abs=2e-4)


def test_dead_time_of_a_stream():
    """T486: a front leaves a line without mixing after exactly its holdup, also when the flow changes on the way."""
    f, _, _ = isomers()
    p = Plant(f)
    p.feed("in", 2.0, 320.0, 2e5, np.array([1.0, 0.0]))
    p.delay("late", "in", 100.0)
    tank = Tank(f, Shape(1.0, 2.0), 2e5)
    p.add("T", tank, tank.start(320.0, np.array([1.0, 0.0]), 0.2), {"in": "late"})
    p.outlet("out", "T", "out", Outlet("hold", 2.0, hold=20.0, reference=tank.view(tank.start(320.0, np.array([1.0, 0.0]), 0.2)).values["level"]))
    p.products = ["out"]
    p.steps = [Step("feed:in:x:b", 1.0, at=10.0), Step("feed:in:flow", 4.0, at=30.0)]
    r = p.run(100)  # 40 mol by 30 s, the other 60 mol take 15 s more
    rows = {t: s["late"].n[1] / s["late"].n.sum() for t, _, s, *_ in r.rows([44, 46])}
    assert rows[44] == pytest.approx(0, abs=1e-3) and rows[46] == pytest.approx(1, abs=1e-3)


# ---- exchanger
def test_exchanger_approaches_the_plug_flow_solution():
    f = fluid()
    UA = []
    for n in (6, 12):
        p = Plant(f)
        hot, cold = p.feed("h", 20.0, 360.0, 3e5, np.array([0.9, 0.1])), p.feed("c", 25.0, 300.0, 3e5, np.array([0.1, 0.9]))
        e = Exchanger(f, Line(f, 0.05, 3e5, 3e5, "liquid", n), Line(f, 0.08, 3e5, 3e5, "liquid", n), 3000.0, 5e4)
        y = e.start({"hot_in": hot, "cold_in": cold}, {"hot_in": 360.0, "cold_in": 300.0}, 330.0)
        v = e.view(y).values
        a, b = 360 - v["cold_temperature"], 30.0
        exact = v["duty"] / ((a - b) / math.log(a / b))
        UA.append(e.UA / exact - 1)
    assert UA[0] == pytest.approx(2 * UA[1], rel=0.25) and 0 < UA[1] < 0.12  # first order in the cell size
    p.add("E", e, y, {"hot_in": "h", "cold_in": "c"})
    p.outlet("ho", "E", "hot_out")
    p.outlet("co", "E", "cold_out")
    p.products = ["ho", "co"]
    p.steps = [Step("feed:h:temperature", 370.0, at=10.0)]
    r = run(p, 600)
    before, after = (row[1]["E"].values for row in r.rows([9, 600]))
    assert before["hot_temperature"] == pytest.approx(330, abs=1e-6)
    streams = r.rows([600])[0][2]
    assert streams["h"].H - streams["ho"].H == pytest.approx(after["duty"], rel=1e-6) and streams["co"].H - streams["c"].H == pytest.approx(after["duty"], rel=1e-6)


# ---- column: S. Skogestad's "column A"
class ConstantVolatility:
    """α = 1.5, equal heats of vaporisation, no sensible heat: constant molar flows."""

    Ps, error = [1e5], (0.0, 0.0)

    def __call__(self, x, P, guesses):
        y = x * np.array([1.5, 1.0])
        n = len(x)
        return np.full(n, 350.0), y / y.sum(axis=1, keepdims=True), np.zeros(n), np.ones(n), np.zeros((n, 2)), np.zeros(n)


class TwoLiquids:
    ids, nc, MW, Hf, th = ["l", "h"], 2, np.array([0.05, 0.05]), np.zeros(2), None

    def liquid(self, T, P, x, equilibrium=True):
        return Phase(np.zeros(2), 0.0, 1e-3)

    def split(self, T, P, z):
        return 0.0, z, z

    def molar_mass(self, z):
        return 0.05


def column_a(start=None):
    """41 stages with reboiler and condenser, feed on stage 21 from below; kmol and minutes instead of mol and s."""
    f, shape = TwoLiquids(), Shape(1.0, 1.0)
    c = ColumnUnit(f, 39, 1e5, {"in": 20}, 3.206, 2.706, {"tau": 0.063, "holdup": 0.5}, shape, shape, saturation=ConstantVolatility())
    x = np.linspace(0.99, 0.01, 41)
    level = 0.5e-3 / shape.volume
    y = c.start(np.column_stack([x, 1 - x]), np.array([2.706] * 19 + [3.706] * 20), level, level)
    p = Plant(f)
    p.feed("in", 1.0, 350.0, 1e5, np.array([0.5, 0.5]), h=0.0)
    p.add("C", c, y if start is None else start, {"in": "in"})
    p.outlet("d", "C", "distillate", Outlet("flow", 0.5))
    p.outlet("b", "C", "bottoms", Outlet("flow", 0.5))
    p.products = ["d", "b"]
    gain = -10 * shape.area / 1e-3  # 10 per kmol
    p.loops = [PID("unit:C:drum_level", "outlet:C:distillate", gain), PID("unit:C:level", "outlet:C:bottoms", gain)]
    return p


def test_column_a_steady_state_and_step_response():
    """https://skoge.folk.ntnu.no/book/matlab_m/cola/cola.html: x_D = 0.99, x_B = 0.01; slowest pole -5.1562e-3 1/min (193.9 min);
    after 1 % more feed y_D goes to 0.9925 and x_B to 0.0172."""
    p = column_a()
    r = run(p, 20000, rtol=1e-7)
    x = r.rows([20000])[0][1]["C"].parts[1][:, 0]
    assert x[0] == pytest.approx(0.99, abs=2e-5) and x[-1] == pytest.approx(0.01, abs=2e-5)
    rest = r.last[p.slices["C"]].copy()
    p = column_a(rest)
    y = p.begin()
    p.quick = 1.0
    part = p.slices["C"]
    J = dae.jacobian(p.f_, 0.0, y, p.f_(0.0, y), np.ones(len(y)))[part, part]
    assert max(np.linalg.eigvals(J).real) == pytest.approx(-5.1562e-3, rel=1e-3)
    p = column_a(rest)
    p.steps = [Step("feed:in:flow", 1.01, at=0.0)]
    x = run(p, 5000, rtol=1e-7).rows([5000])[0][1]["C"].parts[1][:, 0]
    assert x[0] == pytest.approx(0.9925, abs=5e-5) and x[-1] == pytest.approx(0.0172, abs=5e-5)


# ---- control (T484)
def tank_loop(**settings):
    w = fluid(WATER, "IDEAL")
    tank = Tank(w, Shape(1.0, 4.0), 101325.0)
    p = Plant(w)
    p.feed("in", 10.0, 300.0, 101325.0, np.ones(1))
    p.add("T", tank, tank.start(300.0, np.ones(1), 0.5 * tank.shape.volume), {"in": "in"})
    p.outlet("out", "T", "out", Outlet("flow", 10.0))
    p.products = ["out"]
    p.loops = [PID("unit:T:level", "outlet:T:out", **{"gain": -100.0, "integral_time": 400.0, "lower": 0.0, "upper": 200.0, **settings})]
    return p, tank


def test_pid_on_a_tank_matches_its_own_equations():
    """The level is a pure integrator; the loop with derivative filter and limits is solved separately with SciPy."""
    from scipy.integrate import solve_ivp

    p, tank = tank_loop(derivative_time=50.0, upper=14.0)
    p.steps = [Step("feed:in:flow", 13.0, at=0.0), Step("setpoint:0", 2.1, at=1000.0)]
    v, A = p.f.phase("liquid", 300.0, 101325.0, np.ones(1)).v, tank.shape.area
    K, Ti, Td, N, Tt = -100.0, 400.0, 50.0, 10.0, math.sqrt(400 * 50.0)

    def ode(t, y, r):
        h, I, s = y
        wish = 10 + K * (r - h) + I - K * N * (h - s)
        u = min(max(wish, 0.0), 14.0)
        return [(13 - u) * v / A, K * (r - h) / Ti + (u - wish) / Tt, (h - s) * N / Td]

    a = solve_ivp(ode, (0, 1000), [2.0, 0.0, 2.0], args=(2.0,), rtol=1e-9, atol=1e-11, max_step=5)
    b = solve_ivp(ode, (1000, 6000), a.y[:, -1], args=(2.1,), rtol=1e-9, atol=1e-11, max_step=5, dense_output=True)
    for t, views, *_ in run(p, 6000).rows([1200, 2000, 6000]):
        assert views["T"].values["level"] == pytest.approx(b.sol(t)[0], abs=2e-5)


def test_back_calculation_stops_windup():
    peaks = []
    for tracking in (None, 1e9):
        p, _ = tank_loop(gain=-30.0, integral_time=200.0, upper=14.0, tracking_time=tracking)
        p.steps = [Step("feed:in:flow", 20.0, at=0.0), Step("feed:in:flow", 10.0, at=3000.0)]
        low = min(row[1]["T"].values["level"] for row in run(p, 20000).rows(list(np.linspace(3000, 20000, 200))))
        peaks.append(low)
    assert peaks[1] < peaks[0]  # with windup the outlet stays open too long and the level falls further


def test_dead_time_makes_a_loop_unstable():
    """P control of an integrator oscillates for K' θ > π/2, K' = K v/A."""
    p, tank = tank_loop()
    slope = p.f.phase("liquid", 300.0, 101325.0, np.ones(1)).v / tank.shape.area
    for factor, grows in ((0.8, False), (1.2, True)):
        p, _ = tank_loop(integral_time=math.inf, gain=-0.01 / slope, dead_time=factor * math.pi / 2 / 0.01, upper=1e6, lower=-1e6)
        p.steps = [Step("feed:in:flow", 10.001, at=0.0)]
        rows = run(p, 6000).rows(list(np.linspace(0, 6000, 400)))
        level = np.array([row[1]["T"].values["level"] for row in rows])
        assert (np.ptp(level[300:]) > np.ptp(level[:100])) == grows


# ---- schedule (T487)
def test_conditions_and_ramps():
    p, tank = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", 20.0, ramp=100.0, at=100.0), Step("feed:in:flow", 10.0, measure="unit:T:level", value=2.05), Step(None, measure="stream:in:flow", value=10.5, above=False)]
    r = run(p, 1e5)
    assert [step.name for _, step in r.log] == ["", ""] and r.stop is None  # the flow never falls through 10.5: it jumps
    v = p.f.phase("liquid", 300.0, 101325.0, np.ones(1)).v
    assert r.log[1][0] == pytest.approx(150 + 0.05 * tank.shape.area / v / 10, rel=1e-6)  # the ramp counts for half its length


def test_a_condition_ends_the_run():
    p, tank = tank_loop()
    p.loops = []
    p.steps = [Step("feed:in:flow", 0.0, ramp=100.0, at=0.0), Step(None, measure="stream:in:flow", value=2.5, above=False)]
    r = run(p, 1e4)
    assert r.stop == "schedule" and r.end == pytest.approx(75, rel=1e-6)
