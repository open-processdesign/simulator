"""Networks of pipes and pumps for liquid, gas and both (T456 to T458, T463, T464)."""

import math

import pytest

from opd_engine.calc import run
from opd_engine.networks import solve_network

WATER = [{"id": "w", "name": "Water", "cas": "7732-18-5"}]
METHANE = [{"id": "c1", "name": "Methane", "cas": "74-82-8"}]
MIXTURE = [{"id": "c3", "name": "Propane", "cas": "74-98-6"}, {"id": "c5", "name": "n-Pentane", "cas": "109-66-0"}]


def document(components, T, fractions, package="PR"):
    return {"components": components, "thermo": {"package": package}, "results": {"converged": True, "streams": {"S": {
        "temperature": {"value": T, "unit": "K"}, "pressure": {"value": 1e5, "unit": "Pa"}, "mole_fractions": fractions}}}}


LIQUID = document(WATER, 298.15, {"w": 1.0})
GAS = document(METHANE, 288.15, {"c1": 1.0})
BOTH = document(MIXTURE, 300.0, {"c3": 0.5, "c5": 0.5})


def node(name, P=None, z=0.0, out=0.0):
    return {"name": name, "pressure": P, "elevation": z, "outflow": out}


def pipe(name, a, b, L=100.0, D=0.1, eps=4.6e-5, K=0.0, way="both"):
    return {"name": name, "from": a, "to": b, "length": L, "diameter": D, "roughness": eps, "loss_coefficient": K, "flow_direction": way}


def solved(doc, nodes, pipes, **more):
    out = run("pressure_network", doc, {"stream": "S", "nodes": nodes, "pipes": pipes, **more})
    assert out["ok"], out["issues"]
    rows = {row[0]: row[3:] for row in out["tables"]["pipe_flows"]["rows"]}
    pumps = {row[0]: row[3:] for row in out["tables"].get("pump_points", {"rows": []})["rows"]}
    return rows, {row[0]: row[1] for row in out["tables"]["node_pressures"]["rows"]}, pumps, out


def test_liquid_loop_agrees_with_the_older_solver():
    """The five-node network of T205, which was itself checked against bisection and `fsolve`; one pipe is drawn against its flow (T458)."""
    nodes = [node("A", 6e5, 10.0), node("B", z=5.0, out=8.0), node("C", z=2.0, out=12.0), node("D", z=4.0, out=6.0), node("E", 4e5, 12.0)]
    pipes = [pipe("1", "A", "B", 300, 0.15), pipe("2", "C", "B", 250, 0.1), pipe("3", "B", "D", 200, 0.1), pipe("4", "C", "D", 150, 0.08, K=3.0), pipe("5", "E", "D", 400, 0.12)]
    flows, P, _, out = solved(LIQUID, nodes, pipes)
    rho = next(r[4] for r in out["tables"]["node_pressures"]["rows"] if r[0] == "C")
    from opd_engine.calc.pressure_network import Fluid
    from opd_engine.calc.solved import thermo_of

    mu = Fluid(thermo_of(LIQUID), [1.0], 298.15, 1e5, 6e5).value("mu_l", 5e5)
    old = solve_network([{"id": n["name"], "elevation": n["elevation"], **({"pressure": n["pressure"]} if n["pressure"] else {"demand": n["outflow"] / rho})} for n in nodes],
                        [{"id": p["name"], **{k: p[k] for k in ("from", "to", "length", "diameter", "roughness")}} for p in pipes if p["name"] != "4"], rho, mu)
    flows4, *_ = solved(LIQUID, nodes, [p for p in pipes if p["name"] != "4"])
    for line, Q in zip((p["name"] for p in pipes if p["name"] != "4"), old["flows"]):
        assert flows4[line][0] == pytest.approx(Q * rho, rel=1e-3)
    assert flows["2"][0] < 0 and flows["2"][2] < 0  # against the arrow: negative flow, negative drop
    assert out["values"]["mass_imbalance"]["value"] < 1e-8
    turned = [{**p, "from": p["to"], "to": p["from"]} if p["name"] == "2" else p for p in pipes]
    again, P2, _, _ = solved(LIQUID, nodes, turned)
    assert again["2"][0] == pytest.approx(-flows["2"][0], rel=1e-7) and P2["C"] == pytest.approx(P["C"], rel=1e-9)


def test_reservoir_of_cengel():
    """Cengel and Cimbala, Fluid Mechanics, example 8-8: 31.8 m of water above the pump line give 6 L/s through 89 m of 5 cm cast iron, 4 m up,
    with loss coefficients of 2.36 (entrance, two elbows, valve, exit with 1.06)."""
    cold = document(WATER, 283.15, {"w": 1.0})
    flows, _, _, out = solved(cold, [node("A", 1e5, 31.8), node("B", 1e5, 4.0)], [pipe("1", "A", "B", 89.0, 0.05, 0.00026, 2.36)])
    rho = out["tables"]["node_pressures"]["rows"][0][4]  # as the stream table has it, also with Peng–Robinson (D830)
    assert rho == pytest.approx(999.7, rel=0.002)
    assert flows["1"][0] / rho == pytest.approx(0.006, rel=0.01)


def test_gas_line_is_the_isothermal_equation():
    """One line between two pressures against `fluids.isothermal_gas`, whose equation takes the density at the inlet pressure of an ideal gas."""
    from fluids import friction_factor, isothermal_gas

    doc = document(METHANE, 300.0, {"c1": 1.0}, "IDEAL")
    flows, P, _, out = solved(doc, [node("A", 5e5), node("B", 1e5)], [pipe("1", "A", "B", 1000.0, 0.1)])
    m = flows["1"][0]
    rho1 = 5e5 * 0.0160425 / 8.314462618 / 300
    from opd_engine.calc.pressure_network import Fluid
    from opd_engine.calc.solved import thermo_of

    mu = Fluid(thermo_of(doc), [1.0], 300.0, 1e5, 5e5).value("mu_g", 3e5)
    f = friction_factor(Re=4 * m / math.pi / 0.1 / mu, eD=4.6e-4)
    assert m == pytest.approx(isothermal_gas(rho=rho1, fd=f, P1=5e5, P2=1e5, L=1000.0, D=0.1), rel=2e-3)
    assert any(i.code == "network_fast_gas" for i in out["issues"])


def test_gas_line_with_real_density_and_height():
    """Marching along the line in 4000 small steps, a different way to the same answer."""
    from fluids.friction import friction_factor

    from opd_engine.calc.pressure_network import Fluid
    from opd_engine.calc.solved import thermo_of

    flows, P, _, _ = solved(GAS, [node("A", 7e6), node("B", z=300.0, out=25.0)], [pipe("1", "A", "B", 30000.0, 0.4)])
    fluid = Fluid(thermo_of(GAS), [1.0], 288.15, 3e6, 8e6)
    p, area, n = 7e6, math.pi * 0.04, 4000
    flux = 25.0 / area
    for _ in range(n):
        rho = fluid.density(p)
        f = friction_factor(Re=flux * 0.4 / fluid.value("mu_g", p), eD=4.6e-5 / 0.4)
        p -= (f * flux**2 / (2 * rho * 0.4) * 30000 + rho * 9.80665 * 300) / n / (1 - flux**2 / rho**2 * float(fluid.slope(p)))
    assert P["B"] == pytest.approx(p, rel=5e-4)


def test_two_equal_gas_lines_share_the_flow():
    nodes = [node("A", 4e6), node("B", out=14.0), node("C", out=6.0)]
    flows, P, _, _ = solved(GAS, nodes, [pipe("1", "A", "B", 5000, 0.2), pipe("2", "A", "B", 5000, 0.2), pipe("3", "B", "C", 1000, 0.15)])
    assert flows["1"][0] == pytest.approx(10.0) and flows["2"][0] == pytest.approx(10.0) and flows["3"][0] == pytest.approx(6.0)
    single, P1, _, _ = solved(GAS, [node("A", 4e6), node("B", out=10.0)], [pipe("1", "A", "B", 5000, 0.2)])
    assert P["B"] == pytest.approx(P1["B"], rel=1e-9)


def test_two_phase_line_against_flashes_along_the_line():
    """T457: `fluids.two_phase_dP` with a flash of the property package in each of 50 steps, at the temperature of the stream."""
    from fluids.two_phase import two_phase_dP

    from opd_engine.calc.solved import thermo_of
    from opd_engine.piping import _phases

    th = thermo_of(BOTH)
    for rise in (0.0, 15.0, -15.0):
        _, P, _, out = solved(BOTH, [node("A", 3e5), node("B", z=rise, out=2.0)], [pipe("1", "A", "B", 100.0, 0.1)])
        assert out["phase"] == "two_phase"
        p = 3e5
        for _ in range(50):
            s = _phases(th, [0.5, 0.5], 300.0, p, None)
            p -= two_phase_dP(m=2.0, x=s["x"], rhol=s["rho_l"], rhog=s["rho_g"], mul=s["mu_l"], mug=s["mu_g"], sigma=s["sigma"], D=0.1, L=2.0, roughness=4.6e-5, P=p,
                              angle=math.degrees(math.asin(rise / 100)), Method="Beggs-Brill")
        assert 3e5 - P["B"] == pytest.approx(3e5 - p, rel=0.02)


def test_two_phase_network_balances_and_can_be_drawn_backwards():
    nodes = [node("A", 3.2e5), node("B", z=2.0, out=1.0), node("C", z=5.0, out=1.5)]
    pipes = [pipe("1", "A", "B", 80, 0.1), pipe("2", "A", "C", 120, 0.1), pipe("3", "B", "C", 60, 0.08)]
    flows, P, _, out = solved(BOTH, nodes, pipes)
    assert flows["1"][0] - flows["3"][0] == pytest.approx(1.0) and flows["2"][0] + flows["3"][0] == pytest.approx(1.5)
    back, P2, _, _ = solved(BOTH, nodes, [{**p, "from": p["to"], "to": p["from"]} for p in pipes])
    assert P2["C"] == pytest.approx(P["C"], rel=1e-6) and back["2"][0] == pytest.approx(-flows["2"][0], rel=1e-5)


def pump(name, a, b, H0=40.0, Q=0.02, H=30.0):
    return {"name": name, "from": a, "to": b, "shutoff_head": H0, "rated_flow": Q, "rated_head": H}


@pytest.mark.parametrize("arrangement", ["one", "parallel", "series"])
def test_pumps_side_by_side_and_behind_each_other(arrangement):
    """T463, T464: H₀ − aQ² per pump against a lift of 15 m and a loss that is almost all K v²/2g has a closed solution."""
    pumps = {"one": [pump("P1", "S", "D")], "parallel": [pump("P1", "S", "D"), pump("P2", "S", "D")], "series": [pump("P1", "S", "M"), pump("P2", "M", "D")]}[arrangement]
    nodes = [node("S", 1e5), node("D"), node("T", 1e5, 15.0)] + ([node("M")] if arrangement == "series" else [])
    K, D = 200.0, 0.1
    flows, P, points, out = solved(LIQUID, nodes, [pipe("L", "D", "T", 15.0, D, 0.0, K)], pumps=pumps)
    rho = out["tables"]["node_pressures"]["rows"][0][4]
    from fluids.friction import friction_factor

    from opd_engine.calc.pressure_network import Fluid
    from opd_engine.calc.solved import thermo_of

    mu = Fluid(thermo_of(LIQUID), [1.0], 298.15, 1e5, 6e5).value("mu_l", 2e5)
    area, Q = math.pi * D**2 / 4, flows["L"][0] / rho
    k = (K + friction_factor(Re=rho * Q / area * D / mu) * 15 / D) / (2 * 9.80665 * area**2)
    a = 10 / 0.02**2
    H0, slope = {"one": (40, a), "parallel": (40, a / 4), "series": (80, 2 * a)}[arrangement]
    assert Q == pytest.approx(math.sqrt((H0 - 15) / (slope + k)), rel=1e-4)
    share = 0.5 if arrangement == "parallel" else 1.0
    assert all(p[1] == pytest.approx(share * Q, rel=1e-4) for p in points.values())


def test_weak_pump_beside_a_strong_one_is_shut_by_its_check_valve():
    flows, _, points, out = solved(LIQUID, [node("S", 1e5), node("D"), node("T", 3e5)], [pipe("L", "D", "T", 10.0, 0.1)], pumps=[pump("big", "S", "D", 60, 0.02, 50), pump("small", "S", "D", 18, 0.01, 12)])
    assert points["small"][0] == pytest.approx(0, abs=0.02) and points["big"][0] == pytest.approx(flows["L"][0], rel=1e-3)
    assert [i.params["line"] for i in out["issues"] if i.code == "network_line_shut"] == ["small"]


def test_one_way_line_stays_shut():
    flows, _, _, out = solved(LIQUID, [node("A", 2e5), node("B", 3e5), node("C", out=1.0)], [pipe("1", "A", "C", way="one_way"), pipe("2", "B", "C")])
    assert flows["1"][0] == pytest.approx(0, abs=0.01) and any(i.code == "network_line_shut" for i in out["issues"])


@pytest.mark.parametrize(("doc", "change", "code"), [
    (GAS, {"nodes": [node("A", 2e5), node("B", 1.2e4)], "pipes": [pipe("1", "A", "B", 5.0, 0.1)]}, "network_choked"),
    (GAS, {"nodes": [node("A", 2e5), node("B", out=20.0)]}, "network_pressure_low"), (GAS, {"pumps": [pump("P", "A", "B")]}, "network_pump_liquid"),
    (LIQUID, {"nodes": [node("A"), node("B")]}, "network_no_pressure"), (LIQUID, {"nodes": [node("A", 1e5), node("B"), node("C")]}, "network_disconnected"),
    (LIQUID, {"pipes": [pipe("1", "A", "X")]}, "network_pipes"), (LIQUID, {"nodes": [node("A", 1e5), node("A")]}, "network_nodes"), ({}, {}, "solve_first"),
    (LIQUID, {"pumps": [pump("P", "A", "B", 20, 0.1, 30)]}, "network_pump_curve"), (LIQUID, {"pipes": [pipe("1", "A", "B", -1)]}, "out_of_range"),
])
def test_input_problems(doc, change, code):
    out = run("pressure_network", doc, {"stream": "S", "nodes": [node("A", 2e5), node("B", out=0.1)], "pipes": [pipe("1", "A", "B")], **change})
    assert not out["ok"] and out["issues"][0].code == code
