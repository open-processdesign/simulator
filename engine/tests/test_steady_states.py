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


# ---------------------------------------------------------------- tanks with several reactions (T1230)

def test_five_steady_states_of_reactions_in_series():
    """Fogler, Elements of Chemical Reaction Engineering, 5th ed., example 12-6 (A -> B -> C in a cooled tank): the data and "5 steady states"
    are in the open tutorial https://public.websites.umich.edu/~elements/5e/tutorials/Polymath_fooling_tutorial_Example-12-6.pdf.
    The expected temperatures are the crossings of the curves G(T) and R(T) printed there."""
    from types import SimpleNamespace

    from scipy.optimize import brentq
    from opd_engine.adapters.kinetics import RateLaw, solve_cstr

    tau, cp, C0, H1, H2, kappa = 0.01, 200.0, 0.3, 55000.0, 71500.0, 40000 / (1000 * 0.3) / 200  # min, J/(mol K), mol/dm3, J/mol, J/mol, UA/(F Cp)
    E1, E2 = 9900 / 1.987, 27000 / 1.987  # K

    def expected(T0):
        Tc = (T0 + kappa * 330.0) / (1 + kappa)

        def gap(T):
            a, b = tau * 3.3 * math.exp(E1 * (1 / 300 - 1 / T)), tau * 4.58 * math.exp(E2 * (1 / 500 - 1 / T))
            return H1 * a / (1 + a) + H2 * a * b / (1 + a) / (1 + b) - cp * (1 + kappa) * (T - Tc)

        grid = [Tc - 5 + 0.1 * k for k in range(8000)]
        return Tc, [brentq(gap, a, b) for a, b in zip(grid, grid[1:]) if gap(a) * gap(b) < 0]

    laws = [RateLaw([-1, 1, 0], 3.3 / 60 * math.exp(E1 / 300), E1 * R, [1, 0, 0]), RateLaw([0, -1, 1], 4.58 / 60 * math.exp(E2 / 500), E2 * R, [0, 1, 0])]
    liquid = SimpleNamespace(to=lambda T, P, zs: SimpleNamespace(V=lambda: 1e-3 / C0))
    th = SimpleNamespace(flasher=SimpleNamespace(liquid=liquid))
    F = 1000 * C0 / 60  # mol/s
    for T0, count in ((283.0, 5), (350.0, 1)):
        Tc, known = expected(T0)
        assert len(known) == count
        warmed = lambda n: Tc + (H1 * (F - n[0]) + H2 * n[2]) / F / cp / (1 + kappa)
        for hot in (False, True):
            found = solve_cstr(th, laws, [F, 0.0, 0.0], 1e5, 0.01, "liquid", warmed, seek=True, hot=hot)  # 10 dm3
            assert found.states == pytest.approx(known, abs=1e-3)
            assert found.T == pytest.approx(known[-1 if hot else 0], abs=1e-3)


ACETYLENE = {"id": "acetylene", "name": "Acetylene", "cas": "74-86-2"}
SERIES = [{"stoichiometry": {"acetylene": -1, "hydrogen": -1, "ethylene": 1}, "k0": 20.0 * math.exp(EA / (R * 480.0)), "Ea": EA, "orders": {"acetylene": 1}},
          {"stoichiometry": {"ethylene": -1, "hydrogen": -1, "ethane": 1}, "k0": 20.0 * math.exp(1.6 * EA / (R * 850.0)), "Ea": 1.6 * EA, "orders": {"ethylene": 1}}]


def series_tank(T_in, **options):
    doc = reactor_doc("cstr", {"volume": q(V, "m3"), "duty": q(0, "W")}, SERIES, [ACETYLENE, *COMPS], {"acetylene": 0.06, "hydrogen": 0.94, "ethylene": 0.0, "ethane": 0.0}, T=T_in, P=P)
    doc["units"][1]["options"].update(options)
    return doc


def expected_series(T_in):
    """At every temperature the two first-order balances give the composition, and the heat of formation that is left gives a temperature."""
    from chemicals import Hfg
    from chemicals.heat_capacity import Cp_data_Poling, Poling_integral
    from scipy.optimize import brentq

    cas = {**CAS, "acetylene": ACETYLENE["cas"]}
    C = {c: [float(Cp_data_Poling.loc[n][f"a{k}"]) for k in range(5)] for c, n in cas.items()}
    H = lambda n, T: sum(v * ((0.0 if c == "hydrogen" else Hfg(cas[c])) + Poling_integral(T, *C[c]) - Poling_integral(298.15, *C[c])) for c, v in n.items())
    k = lambda law, T: law["k0"] * math.exp(-law["Ea"] / (R * T))
    fed = H({"acetylene": 0.06, "hydrogen": 0.94}, T_in)

    def excess(T):
        total = 1.0
        for _ in range(60):  # the volume flow follows from the moles that are left
            tau = V * P / (total * R * T)
            a = 0.06 / (1 + k(SERIES[0], T) * tau)
            e = (0.06 - a) / (1 + k(SERIES[1], T) * tau)
            full = 0.06 - a - e
            total = 1 - (0.06 - a) - full
        return fed - H({"acetylene": a, "ethylene": e, "ethane": full, "hydrogen": total - 0.06}, T)

    grid = [T_in - 1 + 0.5 * j for j in range(1600)]
    values = [excess(T) for T in grid]
    return [brentq(excess, a, b) for a, b, u, w in zip(grid, grid[1:], values, values[1:]) if u * w < 0]


@pytest.mark.parametrize(("T_in", "count"), [(250.0, 5), (330.0, 3), (400.0, 1)])
def test_two_hydrogenations_in_one_tank(T_in, count):
    known = expected_series(T_in)
    assert len(known) == count
    for state, wanted in (("cold", known[0]), ("hot", known[-1])):
        T, warnings = run(series_tank(T_in, steady_state=state))
        assert T == pytest.approx(wanted, abs=0.5)
        assert [w.params["count"] for w in warnings] == ([count] if count > 1 else [])
        if warnings:
            assert [float(t.split()[0]) for t in warnings[0].params["temperatures"].split(", ")] == pytest.approx(known, abs=1.0)


def test_reversible_reactions_and_feeds_that_cannot_react():
    """The search bounds the temperature with a linear programme; a reaction that runs both ways and one without its reactant must not upset it."""
    doc = series_tank(330.0, steady_state="hot")
    doc["units"][1]["options"]["reactions"] = [SERIES[0], {**SERIES[1], "reverse": {"k0": SERIES[1]["k0"] * 1e-3, "Ea": 1.2 * SERIES[1]["Ea"], "orders": {"ethane": 1}}}]
    T, _ = run(doc)
    assert 330 < T < expected_series(330.0)[-1] + 0.5
    doc = series_tank(330.0)
    doc["streams"][0]["state"]["mole_fractions"] = {"acetylene": 0.0, "hydrogen": 1.0, "ethylene": 0.0, "ethane": 0.0}
    T, warnings = run(doc)
    assert T == pytest.approx(330.0, abs=1e-6) and not warnings
