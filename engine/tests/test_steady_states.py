"""Several steady states of one flowsheet: found, named and chosen (T517).

The reactor is the classical case of van Heerden (Ind. Eng. Chem. 45 (1953) 1242): a stirred tank with a first-order
exothermic reaction and no cooling. Here ethylene, diluted in hydrogen, becomes ethane. The expected states are
found without the engine: the enthalpies are integrals of the ideal-gas heat capacities of `chemicals`, the mole
balance is X = k tau / (1 + k tau), and a fine grid on the temperature gives every crossing of the two.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.simultaneous import simultaneous  # noqa: E402
from test_kinetic_reactors import q, reactor_doc  # noqa: E402

R = 8.314462618
CAS = {"ethylene": "74-85-1", "hydrogen": "1333-74-0", "ethane": "74-84-0"}
COMPS = [{"id": k, "name": k.title(), "cas": v} for k, v in CAS.items()]
FEED, P, V = {"ethylene": 0.08, "hydrogen": 0.92, "ethane": 0.0}, 2e5, 0.05
EA = 90e3
LAW = {"stoichiometry": {"ethylene": -1, "hydrogen": -1, "ethane": 1}, "k0": 20.0 * math.exp(EA / (R * 600.0)), "Ea": EA,
       "orders": {"ethylene": 1}}


def tank(T_in, **options):
    doc = reactor_doc("cstr", {"volume": q(V, "m3"), "duty": q(0, "W")}, [LAW], COMPS, dict(FEED), T=T_in, P=P)
    doc["units"][1]["options"].update(options)
    return doc


def expected(T_in):
    """Outlet temperatures where the heat of reaction carries the feed to a temperature at which it reacts so far."""
    from chemicals import Hfg
    from chemicals.heat_capacity import Cp_data_Poling, Poling, Poling_integral

    def sensible(name, T):
        row = Cp_data_Poling.loc[CAS[name]]
        c = [float(row[f"a{k}"]) for k in range(5)]
        assert Poling(400.0, *c) > 20
        return Poling_integral(T, *c) - Poling_integral(T_in, *c)

    def excess(T):
        """Conversion that the energy balance wants less the one that the kinetics gives."""
        released = -(Hfg(CAS["ethane"]) - Hfg(CAS["ethylene"]) + sum(
            v * (sensible(c, T) - sensible(c, 298.15)) for c, v in LAW["stoichiometry"].items()))
        X = sum(z * sensible(c, T) for c, z in FEED.items()) / (FEED["ethylene"] * released)
        flow = (1 - FEED["ethylene"] * X) * R * T / P  # m3/s for 1 mol/s of feed, at the outlet
        ktau = LAW["k0"] * math.exp(-EA / (R * T)) * V / flow
        return X - ktau / (1 + ktau)

    from scipy.optimize import brentq
    grid = [T_in + 0.25 * k for k in range(2400)]
    values = [excess(T) for T in grid]
    return [brentq(excess, a, b) for a, b, u, w in zip(grid, grid[1:], values, values[1:]) if u * w < 0]


def run(doc, outlet="S2"):
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result.document["results"]["streams"][outlet]["temperature"]["value"], [i for i in result.issues if i.code == "reactor_steady_states"]


def test_three_steady_states_are_found_and_the_cold_one_is_shown():
    known = expected(380.0)
    assert len(known) == 3 and known[2] - known[0] > 200
    T, [warning] = run(tank(380.0))
    assert T == pytest.approx(known[0], abs=0.5)
    assert warning.target.id == "R-1" and warning.params["count"] == 3
    assert [float(t.split()[0]) for t in warning.params["temperatures"].split(", ")] == pytest.approx(known, abs=1.0)


def test_the_hot_state_can_be_chosen():
    known = expected(380.0)
    T, [warning] = run(tank(380.0, steady_state="hot"))
    assert T == pytest.approx(known[2], abs=0.5) and warning.params["shown"] == f"{T:.1f} K"


@pytest.mark.parametrize("T_in", [200.0, 560.0])
def test_a_single_state_gives_no_warning(T_in):
    """Too cold to light, or lit from any start."""
    known = expected(T_in)
    assert len(known) == 1
    for state in ("cold", "hot"):
        T, warnings = run(tank(T_in, steady_state=state))
        assert T == pytest.approx(known[0], abs=0.5) and not warnings


def test_a_tank_inside_a_recycle_warns_too():
    """A tenth of the outlet comes back. The warning changes nothing in the results: the balance of the tank stays closed."""
    doc = tank(380.0)
    feed, reactor, product = doc["units"]
    doc["units"] = [feed, {"id": "M", "type": "mixer"}, reactor, {"id": "SP", "type": "splitter", "specs": {"split_back": q(0.1, "1")}}, product]
    link = lambda id_, a, out, b, port, **more: {"id": id_, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **more}
    doc["streams"] = [link("S1", "FEED", "out", "M", "in1", state=doc["streams"][0]["state"]), link("S0", "M", "out", "R-1", "in"),
                      link("S2", "R-1", "out", "SP", "in"), link("BACK", "SP", "back", "M", "in2"), link("S4", "SP", "out", "P", "in")]
    T, [warning] = run(doc)
    assert warning.params["count"] == 3 and warning.params["shown"] == f"{T:.1f} K"


def test_a_fixed_temperature_and_a_wrong_choice():
    doc = tank(380.0)
    doc["units"][1]["specs"] = {"volume": q(V, "m3"), "temperature": q(600, "K")}
    assert not run(doc)[1]
    assert [i.code for i in ReferenceAdapter().validate(tank(380.0, steady_state="warm"))] == ["invalid_option"]


# ---------------------------------------------------------------- a loop that carries heat back

BACK = 0.6  # share of the outlet that returns to the inlet of an adiabatic tubular reactor
TUBE = 0.03  # m3


def heated_loop(T_in, guess=None):
    doc = reactor_doc("pfr", {"volume": q(TUBE, "m3"), "duty": q(0, "W")}, [LAW], COMPS, dict(FEED), T=T_in, P=P)
    feed = doc["streams"][0]["state"]
    doc["units"] = [doc["units"][0], {"id": "M", "type": "mixer"}, doc["units"][1],
                    {"id": "SP", "type": "splitter", "specs": {"split_back": q(BACK, "1")}}, doc["units"][2]]
    link = lambda id_, a, out, b, port, **more: {"id": id_, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **more}
    doc["streams"] = [link("S1", "FEED", "out", "M", "in1", state=feed), link("S2", "M", "out", "R-1", "in"),
                      link("S3", "R-1", "out", "SP", "in"),
                      link("BACK", "SP", "back", "M", "in2", **({"state": {**feed, "temperature": q(guess, "K"), "molar_flow": q(1.5, "mol/s")}} if guess else {})),
                      link("S4", "SP", "out", "P", "in")]
    return doc


def expected_loop(T_in):
    """Outlet temperatures. The outlet has the conversion X of the fresh feed, and its temperature follows from X by the
    energy balance of the whole loop; X is a steady state when the tube turns the mixture at its inlet into that outlet."""
    from chemicals import Hfg
    from chemicals.heat_capacity import Cp_data_Poling, Poling_integral
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    C = {c: [float(Cp_data_Poling.loc[cas][f"a{k}"]) for k in range(5)] for c, cas in CAS.items()}
    Hf = {"ethylene": Hfg(CAS["ethylene"]), "hydrogen": 0.0, "ethane": Hfg(CAS["ethane"])}
    H = lambda n, T: sum(v * (Hf[c] + Poling_integral(T, *C[c]) - Poling_integral(298.15, *C[c])) for c, v in n.items())
    temperature = lambda n, total: brentq(lambda T: H(n, T) - total, 150.0, 2500.0)
    after = lambda n, xi: {c: n[c] + LAW["stoichiometry"][c] * xi for c in n}
    fresh = H(FEED, T_in)
    more = BACK / (1 - BACK)

    def miss(X):
        out = after(FEED, FEED["ethylene"] * X)
        inlet = {c: FEED[c] + more * out[c] for c in FEED}
        total = fresh + more * H(out, temperature(out, fresh))

        def rate(_, xi):
            n = after(inlet, xi[0])
            T = temperature(n, total)
            return [LAW["k0"] * math.exp(-EA / (R * T)) * max(n["ethylene"], 0.0) / (sum(n.values()) * R * T / P)]

        xi = solve_ivp(rate, (0, TUBE), [0.0], method="LSODA", rtol=1e-9, atol=1e-13).y[0, -1]
        return xi / (FEED["ethylene"]) - X

    grid = sorted({0.0, 1.0, *(k / 40 for k in range(1, 40)), *(10.0**-k for k in range(2, 6)), *(1 - 10.0**-k for k in range(2, 7))})
    values = [miss(X) for X in grid]
    roots = [brentq(miss, a, b) for a, b, u, w in zip(grid, grid[1:], values, values[1:]) if u * w < 0]
    if values[-2] > 0:  # even with one part in a million left, more reacts: the state is complete conversion
        roots.append(1.0)
    return [temperature(after(FEED, FEED["ethylene"] * X), fresh) for X in roots]


def test_the_start_of_the_loop_decides_where_a_run_ends_and_the_search_finds_all_states():
    """A run from cold stays cold; from a hot stream in the loop it burns. The search lists both and the state between
    them, from which a pass-by-pass iteration runs away to one side."""
    known = expected_loop(350.0)
    assert len(known) == 3 and known[0] < 351 and known[2] > 690
    ends = [run(heated_loop(350.0, guess), "S3")[0] for guess in (None, 700.0)]
    assert ends == pytest.approx([known[0], known[2]], abs=0.5)
    r = simultaneous(heated_loop(350.0), {"search": True})
    assert r["ok"], r["issues"]
    found = r["simultaneous"]["states"]
    assert sorted(s["temperature"]["value"] for s in found) == pytest.approx(known, abs=0.5)
    assert {s["hottest"] for s in found} <= {"S3", "BACK"} and set(found[0]["streams"]) == {"BACK"}
