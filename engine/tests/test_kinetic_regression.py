import copy
import json
import math
import random

import pytest

from opd_engine.kinetic_regression import fit_kinetics


def request(experiments, fit):
    return {"reaction": {"stoichiometry": {"A": -1, "B": 1}, "k0": 2.0, "Ea": 5000,
                         "orders": {"A": 0.8}}, "experiments": experiments, "fit": fit}


def experiments(noise=0):
    rng = random.Random(42)
    result = []
    # For elementary A -> B, A=A0 exp(-kt) and B=A0-A. Doubling k from
    # 300 to 360 K gives Ea/R=1800 ln(2) K and k0=0.1*2**6=6.4 /s.
    for temperature, k, a0 in [(300, 0.1, 6), (360, 0.2, 8), (300, 0.1, 10), (360, 0.2, 4)]:
        points = []
        for time in range(1, 13):
            a = a0 * math.exp(-k * time)
            points.append({"time": time, "concentrations": {
                "A": a + rng.gauss(0, noise), "B": a0 - a + rng.gauss(0, noise)}})
        result.append({"temperature": temperature, "initial": {"A": a0, "B": 0}, "points": points})
    return result


def test_exact_multiple_temperature_fit_and_balance():
    data = request(experiments(), ["Ea", "orders.A", "k0"])
    fit = fit_kinetics(data)
    assert fit["ok"], fit
    assert fit["parameters"] == pytest.approx({"k0": 6.4, "Ea": 8.314462618 * 1800 * math.log(2),
                                              "orders.A": 1}, rel=2e-7)
    assert fit["rmse"] < 1e-7
    assert 300 < fit["reference_temperature"] < 360
    for experiment, fitted in zip(data["experiments"], fit["experiments"]):
        for point in fitted["points"]:
            assert sum(point["calculated"].values()) == pytest.approx(experiment["initial"]["A"])
    json.dumps(fit, allow_nan=False)


def test_noisy_data_t_intervals_and_correlation():
    names = ["k0", "Ea", "orders.A"]
    fit = fit_kinetics(request(experiments(0.04), names))
    assert fit["ok"], fit
    for name, true in zip(names, [6.4, 8.314462618 * 1800 * math.log(2), 1.0]):
        lo, hi = fit["intervals_95"][name]
        assert lo < true < hi
        assert fit["standard_errors"][name] > 0
        # 96 readings and 3 fitted parameters: t(0.975,93) is about 1.986.
        assert (hi - lo) / (2 * fit["standard_errors"][name]) == pytest.approx(1.986, abs=0.001)
    for i, row in enumerate(fit["correlation"]):
        assert row[i] == pytest.approx(1)
        assert row == pytest.approx([col[i] for col in fit["correlation"]])
    json.dumps(fit, allow_nan=False)


def test_first_order_matches_log_slope_in_pfr():
    # The four ln(A) values are 3 ln 2, 2 ln 2, ln 2 and 0 at 2 s
    # intervals. The least-squares slope is exactly -ln(2)/2.
    exp = {"temperature": 300, "initial": {"A": 8, "B": 0}, "points": [
        {"residence_time": t, "concentrations": {"A": a}} for t, a in zip([0, 2, 4, 6], [8, 4, 2, 1])]}
    data = request([exp], ["k0"])
    data.update(mode="pfr")
    data["reaction"].update(Ea=0, orders={"A": 1})
    fit = fit_kinetics(data)
    assert fit["ok"], fit
    assert fit["parameters"]["k0"] == pytest.approx(math.log(2) / 2, rel=1e-7)


def test_constant_component_order_cannot_be_separated_from_rate_constant():
    exp = experiments()[0]
    exp["initial"]["I"] = 2
    data = request([exp], ["k0", "orders.I"])
    data["reaction"]["orders"]["A"] = 1
    fit = fit_kinetics(data)
    assert fit["ok"], fit
    assert [i["code"] for i in fit["issues"]] == ["regression_undetermined"]
    assert fit["standard_errors"] == {"k0": None, "orders.I": None}
    assert fit["correlation"] is None
    json.dumps(fit, allow_nan=False)


def test_zero_order_depletion_closes_balance():
    # At 0.5 mol/m3/s, 2 mol/m3 of A is exhausted after four seconds.
    exp = {"temperature": 300, "initial": {"A": 2, "B": 0}, "points": [
        {"time": t, "concentrations": {"A": a, "B": 2-a}} for t, a in [(1, 1.5), (2, 1), (6, 0)]]}
    data = request([exp], ["k0"])
    data["reaction"].update(Ea=0, orders={})
    fit = fit_kinetics(data)
    assert fit["ok"], fit
    assert fit["parameters"]["k0"] == pytest.approx(0.5)
    assert fit["experiments"][0]["points"][-1]["calculated"] == {"A": 0, "B": 2}


def test_fixed_reverse_rate():
    # dA/dt = -0.5 A + 0.5 B = 1-A because A+B=2, so A-1=exp(-t).
    exp = {"temperature": 300, "initial": {"A": 2, "B": 0}, "points": [
        {"time": t, "concentrations": {"A": 1 + math.exp(-t)}} for t in range(1, 5)]}
    data = request([exp], ["k0"])
    data["reaction"].update(Ea=0, orders={"A": 1}, reverse={"k0": 0.5, "orders": {"B": 1}})
    fit = fit_kinetics(data)
    assert fit["ok"], fit
    assert fit["parameters"]["k0"] == pytest.approx(0.5, rel=1e-7)


def test_bad_input_few_points_and_single_temperature():
    one = experiments()[:1]
    tiny = copy.deepcopy(one)
    tiny[0]["points"] = tiny[0]["points"][:1]
    for data, code in [(None, "invalid_option"), (request(one, ["Ea"]), "invalid_option"),
                       (request(tiny, ["k0", "Ea"]), "regression_too_few")]:
        result = fit_kinetics(data)
        assert not result["ok"]
        assert result["issues"][0]["code"] == code
        json.dumps(result, allow_nan=False)
