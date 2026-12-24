import json

import pytest

from opd_engine.reactive_distillation import reactive_distillation


COLUMN = dict(feed={"A": 1, "B": 1}, relative_volatilities={"A": 2, "B": 1},
              stages=2, feed_stage=2, distillate_rate=1, reflux_ratio=1)
REACTION = {"stoichiometry": {"A": -1, "B": 1}}


def test_ordinary_distillation_by_hand():
    # Choose x_A=1/3 in the reboiler. Relative volatility 2 gives y_A=1/2.
    # D=B=1, so the required feed of A is 1/2+1/3=5/6 mol/s.
    result = reactive_distillation({**COLUMN, "feed": {"A": 5/6, "B": 7/6}})
    assert result["ok"], result
    assert result["model"] == "constant_molar_overflow"
    assert result["distillate"] == pytest.approx({"A": 1/2, "B": 1/2})
    assert result["bottoms"] == pytest.approx({"A": 1/3, "B": 2/3})
    assert result["conversion"] == {"A": 0, "B": 0}
    assert all(stage["extent"] == 0 for stage in result["profile"])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("stage_spec", [
    {"stage": 2, "equilibrium_constant": 2},
    {"stage": 2, "liquid_holdup": 1, "molar_volume": 0.001, "temperature": 300, "pressure": 1e5},
    {"stage": 2, "catalyst_mass": 1, "molar_volume": 0.001, "temperature": 300, "pressure": 1e5},
])
def test_reactive_reboiler_by_hand(stage_spec):
    # At K=2, x_B/x_A=2 and the outlets carry 5/6 mol/s A in total.
    # For 1 mol/s A feed the extent is 1/6 mol/s. A linear liquid rate with
    # k0=0.0005, C_A=(1/3)/0.001 and unit holdup or mass gives the same extent.
    law = {**REACTION, "k0": 0.0005, "orders": {"A": 1},
           "per": "catalyst_mass" if "catalyst_mass" in stage_spec else "volume"}
    result = reactive_distillation({**COLUMN, "reaction": law, "reactive_stages": [stage_spec]})
    assert result["ok"], result
    assert result["profile"][1]["extent"] == pytest.approx(1/6)
    assert result["conversion"]["A"] == pytest.approx(1/6)
    assert result["bottoms"] == pytest.approx({"A": 1/3, "B": 2/3})
    assert result["distillate"] == pytest.approx({"A": 1/2, "B": 1/2})
    assert result["component_residuals"] == pytest.approx({"A": 0, "B": 0}, abs=1e-9)


def test_every_equilibrium_stage_balances():
    result = reactive_distillation({**COLUMN, "stages": 4, "feed_stage": 3, "reaction": REACTION,
                                   "reactive_stages": [{"stage": 2, "equilibrium_constant": 1},
                                                       {"stage": 4, "equilibrium_constant": 2}]})
    assert result["ok"], result
    profile = result["profile"]
    for j, row in enumerate(profile):
        assert sum(row["x"].values()) == pytest.approx(1)
        for cid, nu in REACTION["stoichiometry"].items():
            # Rebuild from the reported streams and add the stoichiometric source.
            incoming = COLUMN["feed"][cid] if j == 2 else 0
            if j:
                incoming += profile[j-1]["liquid_flow"] * profile[j-1]["x"][cid]
            if j + 1 < len(profile):
                incoming += profile[j+1]["vapour_flow"] * profile[j+1]["y"][cid]
            outgoing = row["liquid_flow"] * row["x"][cid]
            outgoing += row["vapour_flow"] * row["y"][cid] if j else result["distillate"][cid]
            assert incoming + nu * row["extent"] == pytest.approx(outgoing, abs=1e-9)
            assert row["component_residuals"][cid] == pytest.approx(0, abs=1e-9)
        if j:
            assert sum(row["y"].values()) == pytest.approx(1)
            assert row["y"]["A"] / row["y"]["B"] == pytest.approx(2 * row["x"]["A"] / row["x"]["B"])
    for j, k in [(1, 1), (3, 2)]:
        assert profile[j]["x"]["B"] / profile[j]["x"]["A"] == pytest.approx(k)


def test_infeasible_equilibrium_returns_no_profile():
    result = reactive_distillation({**COLUMN, "feed": {"C": 2},
                                   "relative_volatilities": {"A": 2, "B": 1, "C": 1},
                                   "reaction": REACTION,
                                   "reactive_stages": [{"stage": 2, "equilibrium_constant": 2}]})
    assert not result["ok"] and result["issues"][0]["code"] == "column_not_converged"
    assert "profile" not in result and "distillate" not in result
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("change", [{"distillate_rate": 2}, {"feed_stage": 1}, {"stages": True},
                                    {"relative_volatilities": {"A": float("nan"), "B": 1}},
                                    {"reaction": {"stoichiometry": {"A": -1, "B": 2}},
                                     "reactive_stages": [{"stage": 2, "equilibrium_constant": 2}]}])
def test_bad_inputs(change):
    result = reactive_distillation({**COLUMN, **change})
    assert not result["ok"] and result["issues"]
    json.dumps(result, allow_nan=False)
