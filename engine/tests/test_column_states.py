"""Several steady states of one column (T1230): found along the curve of a specification, named and chosen."""

from types import SimpleNamespace

import numpy as np
import pytest

from opd_engine import column_states
from opd_engine.runtime import diagram, simulate, validate
from opd_engine.stage_column import Specs, StageFeed, _between, _by_curve, _Stages, _walk, solve_stages
from test_stage_column import n
from test_unit_models import FULL, solved, stage_column
from test_units_t09 import q, st

HEAT = 4e4  # J/mol, of evaporation of both components


class _Binary:
    """Methanol and propanol as in Jacobsen and Skogestad: relative volatility 3.55, constant molar flows."""

    ids = ["methanol", "propanol"]
    constants = SimpleNamespace(Hfgs=[0.0, 0.0], Tcs=[512.6, 536.8], Pcs=[8.1e6, 5.2e6], omegas=[0.56, 0.62], MWs=[32.04, 60.10])

    def __init__(self):
        phase = lambda ln, h: SimpleNamespace(lnphis=lambda: ln, H=lambda: h)
        rise = lambda T: HEAT / 8.314 * (1 / 370 - 1 / T)
        self.flasher = SimpleNamespace(liquid=SimpleNamespace(to=lambda T, P, zs: phase([np.log(3.55) + rise(T), rise(T)], 0.0)),
                                       gas=SimpleNamespace(to=lambda T, P, zs: phase([0.0, 0.0], HEAT)))

    def flash_raw(self, z, P, VF):
        return SimpleNamespace(T=350.0)


def binary(specs, **more):
    """8 stages with the reboiler, feed on the fourth from the bottom, total condenser as stage 1; 1 mol/s of equal parts, liquid."""
    feed = StageFeed(6, 1.0, [0.5, 0.5], 0.0, [0.0, 0.0], 350.0)
    return _Binary(), [feed], [1e5] * 9, Specs(9, "total", True, specs, **more)


def ends(X):
    top, bottom = X[3:5], X[8 * 5 + 3:8 * 5 + 5]
    return top.sum() * X[-1], top.sum(), top[0] / top.sum(), bottom[0] / bottom.sum()


# Table 2 of Jacobsen and Skogestad, "Multiple steady states in ideal two-product distillation", AIChE J. 37 (1991) 499; open at
# https://skoge.folk.ntnu.no/publications/1991/Jacobsen91a/Jacobsen91a.pdf. Mass reflux (kg/min for 1 kmol/min of feed), then D, L, y_D, x_B of
# every state at a boil-up of 2 kmol/min; x_B is legible for two of them.
TABLE_2 = {48.0: [(0.936, 1.064, 0.534, None)],
           50.0: [(0.445, 1.555, 0.9969, 0.104), (0.537, 1.463, 0.9237, None), (0.857, 1.143, 0.584, None)],
           53.0: [(0.350, 1.650, 0.9984, 0.233)]}


@pytest.mark.parametrize("reflux", TABLE_2)
@pytest.mark.parametrize("turned", [False, True])
def test_published_states_of_a_binary_column(reflux, turned):
    given = {"reflux_mass_rate": reflux / 1000, "reboiler_duty": 2 * HEAT}
    problem = binary(dict(reversed(given.items())) if turned else given)
    profile, X = solve_stages(*problem, states="cold")
    states = column_states.steady_states(_Stages(*problem, None, None), X)
    assert len(profile.states) == len(states) == len(TABLE_2[reflux])
    for Z, (D, L, yD, xB) in zip(states, TABLE_2[reflux]):
        ours = ends(Z)
        assert ours[:2] == pytest.approx((D, L), abs=0.003) and ours[2] == pytest.approx(yD, abs=0.002)
        assert xB is None or ours[3] == pytest.approx(xB, abs=0.002)
    hot, Z = solve_stages(*problem, states="hot")
    assert Z == pytest.approx(states[-1], rel=1e-6, abs=1e-9)


def test_a_neighbouring_problem_stays_in_its_state():
    """Between the passes of a recycle the search is not repeated: the profile of the last pass is the start of the next."""
    problem = binary({"reflux_mass_rate": 0.050, "reboiler_duty": 2 * HEAT})
    _, hot = solve_stages(*problem, states="hot")
    near = binary({"reflux_mass_rate": 0.0499, "reboiler_duty": 2 * HEAT})
    profile, X = solve_stages(*near, states="cold", start=hot)
    assert not profile.states and ends(X)[0] == pytest.approx(ends(hot)[0], abs=0.02)


def test_the_specifications_are_met_at_the_solution():
    given = {"reflux_mass_rate": 0.048, "boilup_ratio": 3.0}
    problem = binary(given)
    _, X = solve_stages(*problem)
    column = _Stages(*problem, None, None)
    everything = column.values(X, ["reflux_mass_rate", "boilup_ratio", "reboiler_duty", "top_rate", "bottom_rate", "reflux_ratio"])
    D, L, y, _ = ends(X)
    assert everything == pytest.approx({**given, "reboiler_duty": 3 * (1 - D) * HEAT, "top_rate": D, "bottom_rate": 1 - D, "reflux_ratio": L / D}, rel=1e-6)
    assert L * (y * 32.04 + (1 - y) * 60.10) == pytest.approx(48.0, rel=1e-6)


# ---------------------------------------------------------------- an azeotropic mixture through the whole engine

ACETONE = [{"id": "ac", "name": "Acetone", "cas": "67-64-1"}, {"id": "hp", "name": "Heptane", "cas": "142-82-5"}, {"id": "bz", "name": "Benzene", "cas": "71-43-2"}]


def azeotropic(D, state="cold", **specs):
    """After Bekiaris et al., Ind. Eng. Chem. Res. 32 (1993) 2023: 90 % acetone and 10 % heptane, a little benzene as entrainer, reflux 1000 for a feed of
    100. Fewer trays than theirs, to save time."""
    size = {"number_of_stages": n(20), "feed_stage": n(17), "feed_stage_in2": n(8), "pressure": q(101325, "Pa")}
    return stage_column({**FULL, "steady_state": state}, ACETONE, {"in": st(330, 101325, 100, {"ac": 0.9, "hp": 0.1}), "in2": st(330, 101325, 1, {"bz": 1})}, "UNIFAC",
                        **size, **(specs or {"reflux_ratio": n(1000 / D), "top_rate": q(D, "mol/s")}))


def test_azeotropic_column_has_three_states_up_to_the_flow_that_the_azeotrope_allows(monkeypatch):
    """At high reflux the distillate of the first state is the azeotrope. That ends where it would carry away all the acetone, at D = 90/x_az, and
    there the curve turns back; the paper gives the range 90 to 96.6 for its azeotrope of 93 % acetone."""
    curves = []
    follow = column_states.follow
    monkeypatch.setattr(column_states, "follow", lambda *a, **k: curves.append(follow(*a, **k)) or curves[-1])
    values, states, result = solved(azeotropic(96.0))
    [warning] = [i for i in result["issues"] if i["code"] == "column_steady_states"]
    assert warning["params"]["count"] == 3 and warning["params"]["shown"] == 1
    listed = [[float(t.split()[0]) for t in part.split(":")[1].split(",")] for part in warning["params"]["states"].split(";")]
    assert values["top_temperature"] == pytest.approx(listed[0][0], abs=0.006) and values["bottom_temperature"] == pytest.approx(listed[0][1], abs=0.006)

    doc = {"components": ACETONE[:2], "thermo": {"package": "UNIFAC"}}
    [azeotrope] = diagram(doc, {"type": "txy", "i": "ac", "j": "hp", "pressure": 101325})["azeotropes"]
    x = azeotrope["x"]["value"]
    assert states["top"]["mole_fractions"]["ac"] == pytest.approx(x, abs=0.002)
    shares = [s for s, _ in curves[0][1]]
    turns = [96.0 * b for a, b, c in zip(shares, shares[1:], shares[2:]) if b > a and b > c]
    assert min(turns) == pytest.approx(90 / x, rel=0.005)  # exact for many trays: 0.4 % off with 20 stages, 0.02 % with 46

    hot, other, _ = solved(azeotropic(96.0, "hot"))
    assert hot["bottom_temperature"] == pytest.approx(listed[2][1], abs=0.006)
    assert other["bottom"]["mole_fractions"]["hp"] > 0.99  # the last state has pure heptane below


def test_no_warning_beyond_the_turn_and_none_without_the_search():
    assert not [i for i in solved(azeotropic(100.0))[2]["issues"] if i["code"] == "column_steady_states"]
    assert not [i for i in solved(azeotropic(96.0, "first"))[2]["issues"] if i["code"] == "column_steady_states"]


def test_checks_of_the_input():
    doc = stage_column({"reboiler": "kettle"}, number_of_stages=n(20), feed_stage=n(10), reflux_mass_rate=q(1, "kg/s"))
    assert [i["code"] for i in validate(doc)] == ["stage_column_specs"]  # no condenser makes a reflux
    assert [i["code"] for i in validate(stage_column({**FULL, "steady_state": "warm"}))] == ["invalid_option"]
    assert simulate(stage_column({**FULL, "steady_state": "hot"}))["converged"]


def test_the_mass_of_the_reflux_in_every_column():
    """The same column, given by the ratio and by the mass that it gave: equilibrium stages, transfer rates and reactions."""
    from test_unit_models import rate_based_column, reactive_column

    for build in (stage_column, rate_based_column, reactive_column):
        doc = build()
        specs = doc["units"][-1]["specs"] if "reflux_ratio" in doc["units"][-1].get("specs", {}) else next(u["specs"] for u in doc["units"] if "reflux_ratio" in u.get("specs", {}))
        values, states, result = solved(doc)
        from chemicals import MW

        mass = {c["id"]: MW(c["cas"]) / 1000 for c in doc["components"]}
        at = {c: result["document"]["results"]["profiles"]["U"]["series"][f"x_{c}"]["values"][0] for c in mass}
        kg = values["reflux_rate"] * sum(at[c] * mass[c] for c in mass)
        specs["reflux_mass_rate"] = q(kg, "kg/s")
        ratio = specs.pop("reflux_ratio")["value"]
        again, same, _ = solved(doc)
        assert again["reflux_ratio"] == pytest.approx(ratio, rel=1e-5)
        assert same["bottom"]["temperature"]["value"] == pytest.approx(states["bottom"]["temperature"]["value"], abs=1e-3)


def test_a_reactive_column_with_one_state_is_searched_without_a_warning():
    from test_unit_models import reactive_column

    doc = reactive_column()
    plain, _, _ = solved(doc)
    next(u for u in doc["units"] if u["id"] == "U")["options"]["steady_state"] = "hot"
    values, _, result = solved(doc)
    assert values["bottom_temperature"] == pytest.approx(plain["bottom_temperature"], abs=1e-4)
    assert not [i for i in result["issues"] if i["code"] == "column_steady_states"]


def test_a_column_in_a_recycle_keeps_the_chosen_state():
    """A tenth of the distillate goes back to the feed. Each choice converges to its own state, and the last pass names all of them."""
    link = lambda id_, a, out, b, port, **more: {"id": id_, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **more}
    seen = {}
    for state in ("cold", "hot"):
        doc = azeotropic(96.0, state, reflux_ratio=n(1000 / 96), bottom_rate=q(5.0, "mol/s"))
        column = next(u for u in doc["units"] if u["id"] == "U")
        feed = next(s for s in doc["streams"] if s["to"] == {"unit": "U", "port": "in"})
        top = next(s for s in doc["streams"] if s["from"] == {"unit": "U", "port": "top"})
        doc["units"] += [{"id": "M", "type": "mixer"}, {"id": "SP", "type": "splitter", "specs": {"split_back": q(0.1, "1")}}]
        end = dict(top["to"])
        feed["to"], top["to"] = {"unit": "M", "port": "in1"}, {"unit": "SP", "port": "in"}
        doc["streams"] += [link("MIX", "M", "out", "U", "in"), link("BACK", "SP", "back", "M", "in2"), link("END", "SP", "out", end["unit"], end["port"])]
        values, states, result = solved(doc)
        assert column["options"]["steady_state"] == state
        [warning] = [i for i in result["issues"] if i["code"] == "column_steady_states"]
        assert warning["params"]["count"] == 3
        seen[state] = states["bottom"]["mole_fractions"]["ac"]
    assert seen["cold"] > 0.1 > 1e-3 > seen["hot"]


@pytest.mark.parametrize("given", [{"top_rate": 0.45, "reboiler_duty": 2 * HEAT}, {"bottom_rate": 0.55, "boilup_ratio": 3.0}, {"reflux_ratio": 2.0, "reboiler_duty": HEAT}])
def test_the_start_along_a_curve_ends_in_the_same_column(given):
    """The last start (T1033) is only used where the others fail; here it is held against them."""
    problem = binary(given)
    column = _Stages(*problem, None, None)
    X, _ = _by_curve(column)
    assert column.specs.given == given
    assert X == pytest.approx(solve_stages(*problem)[1], rel=1e-6, abs=1e-9)


def test_the_start_along_a_curve_without_a_condenser():
    feed = StageFeed(1, 1.0, [0.5, 0.5], 0.0, [0.0, 0.0], 350.0)
    for given in ({"reboiler_duty": 0.7 * HEAT}, {"bottom_rate": 0.3}, {"top_rate": 0.7}):  # the vapour leaves without a reflux: 0.7 mol/s in all three
        column = _Stages(_Binary(), [feed], [1e5] * 9, Specs(9, "none", True, given), None, None)
        X, _ = _by_curve(column)
        assert X[:2].sum() == pytest.approx(0.7, rel=1e-6)
    with pytest.raises(ArithmeticError):  # nothing to follow
        _by_curve(_Stages(_Binary(), [feed, feed], [1e5] * 9, Specs(9, "none", False, {}), None, None))


def test_feeds_between_two_feeds_keep_material_and_heat():
    a, b = StageFeed(4, 1.0, [0.2, 0.8], 100.0, [0.1, 0.2], 340.0, 3e4), StageFeed(4, 3.0, [0.6, 0.4], 500.0, [0.0, 0.0], 360.0)
    (mid,) = _between([a], [b], 0.25)
    assert mid.flow == pytest.approx(1.5) and mid.stage == 4
    assert np.multiply(mid.flow, mid.z) == pytest.approx(0.75 * np.array([0.2, 0.8]) + 0.75 * np.array([0.6, 0.4]))
    assert mid.flow * mid.H == pytest.approx(0.75 * 100 + 0.75 * 500)
    assert mid.vapor == pytest.approx([0.075, 0.15])
    assert _between([a], [b], 1.0)[0].z == pytest.approx(b.z)


def test_a_walk_to_other_feeds_stays_in_its_state():
    """Three states at this reflux; the hot one is followed to another feed by a column that refuses long steps."""
    th, feeds, P, specs = binary({"reflux_mass_rate": 0.050, "reboiler_duty": 2 * HEAT})
    _, hot = solve_stages(th, feeds, P, specs, states="hot")
    after = [StageFeed(6, 1.0, [0.502, 0.498], 0.0, [0.0, 0.0], 350.0)]
    asked = []

    def build(f):
        asked.append(f[0].z[0])
        column = _Stages(th, f, P, specs, None, None)
        newton = column.newton
        column.newton = lambda X, limit: newton(X, limit) if abs(asked[-1] - 0.5) < 0.0006 + abs(reached[-1] - 0.5) and not reached.append(asked[-1]) else 1 / 0
        return column

    reached = [0.5]
    X, _ = _walk(build, hot, feeds, after)
    assert asked[-1] == 0.502 and len(reached) > 3
    states = column_states.steady_states(_Stages(th, after, P, specs, None, None), X)
    assert len(states) == 3 and X == pytest.approx(states[-1], rel=1e-6, abs=1e-9)
    with pytest.raises(ArithmeticError, match="stages"):
        _walk(build, hot, feeds, [StageFeed(5, 1.0, [0.5, 0.5], 0.0, [0.0, 0.0], 350.0)])
