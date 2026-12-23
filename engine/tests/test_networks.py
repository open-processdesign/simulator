"""Liquid pipe networks and the economic pipe diameter (T205, T207)."""

from __future__ import annotations

import math

import pytest

pytest.importorskip("fluids")

from scipy.optimize import fsolve  # noqa: E402

from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.networks import _Pipe, solve_network  # noqa: E402
from opd_engine.runtime import networks  # noqa: E402

RHO, MU, G = 997.0, 0.00089, 9.80665


def q(v, u):
    return {"value": v, "unit": u}


LOOP_NODES = [{"id": "A", "pressure": 4e5, "elevation": 0.0}, {"id": "B", "demand": 0.004, "elevation": 5.0},
              {"id": "C", "demand": 0.006, "elevation": 2.0}, {"id": "D", "demand": 0.003, "elevation": 8.0},
              {"id": "E", "pressure": 1.5e5, "elevation": 10.0}]
LOOP_PIPES = [{"id": "1", "from": "A", "to": "B", "length": 120, "diameter": 0.1, "roughness": 4.6e-5},
              {"id": "2", "from": "A", "to": "C", "length": 90, "diameter": 0.08, "roughness": 4.6e-5},
              {"id": "3", "from": "B", "to": "C", "length": 60, "diameter": 0.05, "roughness": 4.6e-5},
              {"id": "4", "from": "B", "to": "D", "length": 150, "diameter": 0.065, "roughness": 4.6e-5,
               "fittings": [{"method": "2K", "name": "Valve, Globe, Standard", "count": 1}]},
              {"id": "5", "from": "C", "to": "D", "length": 110, "diameter": 0.05, "roughness": 4.6e-5},
              {"id": "6", "from": "D", "to": "E", "length": 200, "diameter": 0.08, "roughness": 4.6e-5}]


def test_series_and_parallel_by_hand():
    nodes = [{"id": "A", "pressure": 3e5}, {"id": "B"}, {"id": "C", "pressure": 1e5}]
    pipes = [{"id": "1", "from": "A", "to": "B", "length": 50, "diameter": 0.05},
             {"id": "2", "from": "B", "to": "C", "length": 50, "diameter": 0.05},
             {"id": "3", "from": "B", "to": "C", "length": 50, "diameter": 0.05}]
    s = solve_network(nodes, pipes, RHO, MU)
    Q1, Q2, Q3 = s["flows"]
    assert Q2 == pytest.approx(Q3, rel=1e-9) and Q1 == pytest.approx(Q2 + Q3, rel=1e-9)
    total = 2e5 / (RHO * G)
    p1, p2 = _Pipe(pipes[0], RHO, MU), _Pipe(pipes[1], RHO, MU)
    assert p1.head_loss(Q1) + p2.head_loss(Q2) == pytest.approx(total, rel=1e-8)


def test_loop_network_against_an_independent_solver():
    s = solve_network(LOOP_NODES, LOOP_PIPES, RHO, MU)
    # Independent check: the free heads solve continuity with flows from inverting each pipe's loss.
    lines = [_Pipe(p, RHO, MU) for p in LOOP_PIPES]
    index = {n["id"]: k for k, n in enumerate(LOOP_NODES)}
    fixed = {0: 4e5 / (RHO * G), 4: 1.5e5 / (RHO * G) + 10.0}
    free = [1, 2, 3]

    def flow(pipe, dh):  # Q with head_loss(Q) = dh, by bisection on the monotone loss
        lo, hi = -1.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if pipe.head_loss(mid) < dh else (lo, mid)
        return (lo + hi) / 2

    def residual(h):
        heads = {**fixed, **dict(zip(free, h))}
        out = []
        for k, node in zip(free, (LOOP_NODES[1], LOOP_NODES[2], LOOP_NODES[3])):
            net = 0.0
            for p, spec in zip(lines, LOOP_PIPES):
                a, b = index[spec["from"]], index[spec["to"]]
                if k in (a, b):
                    Q = flow(p, heads[a] - heads[b])
                    net += Q if k == b else -Q
            out.append(net - node["demand"])
        return out

    heads = fsolve(residual, [30.0, 30.0, 30.0], xtol=1e-12)
    assert [s["heads"][k] for k in free] == pytest.approx(list(heads), abs=1e-6)
    # Continuity at every free node.
    for k in free:
        net = sum(Q if b == k else -Q if a == k else 0.0 for Q, (a, b) in zip(s["flows"], s["ends"]))
        assert net == pytest.approx(LOOP_NODES[k]["demand"], abs=1e-12)


def test_errors():
    with pytest.raises(Exception) as found:
        solve_network([{"id": "A"}, {"id": "B"}], [{"id": "1", "from": "A", "to": "B", "length": 1, "diameter": 0.1}], RHO, MU)
    assert found.value.code == "network_no_pressure"
    with pytest.raises(Exception) as found:
        solve_network([{"id": "A", "pressure": 1e5}, {"id": "B"}, {"id": "C", "demand": 0.1}],
                      [{"id": "1", "from": "A", "to": "B", "length": 1, "diameter": 0.1}], RHO, MU)
    assert found.value.code == "network_disconnected"


@pytest.fixture(scope="module")
def water():
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "net", "thermo": {"package": "IDEAL"},
           "components": [{"id": "water", "name": "Water", "cas": "7732-18-5"}],
           "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
           "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                        "state": {"temperature": q(298.15, "K"), "pressure": q(2e5, "Pa"),
                                  "molar_flow": q(500.0, "mol/s"), "mole_fractions": {"water": 1.0}}}]}
    return ReferenceAdapter().simulate(doc).document


def test_tool_network(water):
    r = networks(water, {"type": "network", "stream": "S1", "nodes": LOOP_NODES, "pipes": LOOP_PIPES})
    assert r["ok"], r["issues"]
    rho = r["values"]["density"]["value"]
    nodes = {n["id"]: n for n in r["nodes"]}
    assert nodes["A"]["pressure"]["value"] == pytest.approx(4e5, rel=1e-9)
    assert nodes["B"]["pressure"]["value"] == pytest.approx(rho * G * (nodes["B"]["head"]["value"] - 5.0))
    assert sum(n["inflow"]["value"] for n in r["nodes"]) == pytest.approx(0.0, abs=1e-12)
    pipe = r["pipes"][0]
    assert pipe["pressure_drop"]["value"] == pytest.approx(rho * G * pipe["head_loss"]["value"])


def test_economic_diameter_balances_energy_and_capital(water):
    request = {"type": "economic_diameter", "stream": "S1", "length": 500.0, "schedule": "40", "hours": 8000,
               "power_price": 0.1, "pump_efficiency": 0.7, "cost_reference": 100.0, "reference_diameter": 0.1,
               "cost_exponent": 1.2, "rate": 0.1, "years": 10}
    r = networks(water, request)
    assert r["ok"], r["issues"]
    rows = r["diameters"]
    best = min(rows, key=lambda x: x["total_cost"]["value"])
    assert r["best"] == best["nps"] and 0 < rows.index(best) < len(rows) - 1
    crf = 0.1 * 1.1**10 / (1.1**10 - 1)
    row = rows[3]
    D, flow = row["diameter"]["value"], r["values"]["flow"]["value"]
    assert flow == pytest.approx(500.0 * 0.01801528 / r_density(water), rel=2e-3)
    assert row["capital_cost"]["value"] == pytest.approx(100.0 * (D / 0.1) ** 1.2 * 500.0 * crf, rel=1e-12)
    assert row["energy_cost"]["value"] == pytest.approx(row["pressure_drop"]["value"] * flow / 0.7 * 8000 / 1000 * 0.1, rel=1e-12)
    assert networks(water, {**request, "pump_efficiency": 1.5})["issues"][0]["code"] == "out_of_range"


def r_density(doc):
    return networks(doc, {"type": "network", "stream": "S1", "nodes": [{"id": "A", "pressure": 2e5}, {"id": "B", "pressure": 1e5}],
                          "pipes": [{"id": "1", "from": "A", "to": "B", "length": 10, "diameter": 0.05}]})["values"]["density"]["value"]
