"""Polymerization and molecular-weight distribution (T412, T413)."""

import math

import pytest

from opd_engine.calc import run
from opd_engine.calc.polymerization import moments_of_growth

# styrene in bulk at 60 °C; k_d of an azo initiator and k_t are orders of magnitude typical in textbooks, not data
STYRENE = {"service": "radical", "monomer": "styrene", "temperature": 333.15, "time": 3600.0, "monomer_concentration": 8350.0, "initiator_concentration": 20.0,
           "decomposition_rate": 1e-5, "efficiency": 0.6, "termination_rate": 3e4}


def solved(**change):
    out = run("polymerization", None, {**STYRENE, **change})
    assert out["ok"], out["issues"]
    return {k: v["value"] for k, v in out["values"].items()}, out


def area(out, moment=0):
    x, y = (out["columns"][k]["values"] for k in ("chain_log_mass", "distribution"))
    return sum((b - a) * (p * 10 ** (moment * a) + r * 10 ** (moment * b)) / 2 for a, b, p, r in zip(x, x[1:], y, y[1:]))


def test_published_propagation_constant():
    v, _ = solved(temperature=323.15)
    assert v["propagation_rate"] * 1000 == pytest.approx(237, rel=0.01)  # L/(mol s) at 50 °C, table 1 of the source
    assert run("polymerization", None, {**STYRENE, "monomer": "methyl_methacrylate", "temperature": 323.15})["values"]["propagation_rate"]["value"] * 1000 == pytest.approx(642, rel=0.01)


def test_rate_with_constant_initiator():
    """ln(1/(1 − X)) = k_p √(f k_d I/k_t) t while the initiator hardly changes, and Tobolsky's equation when it does."""
    v, _ = solved()
    kp, kd = v["propagation_rate"], 1e-5
    exact = kp * math.sqrt(0.6 * kd * 20 / 3e4) * 2 / kd * (1 - math.exp(-kd * 3600 / 2))
    assert -math.log(1 - v["conversion"]) == pytest.approx(exact, rel=1e-6)
    long, out = solved(time=2e6)
    assert -math.log(1 - long["conversion"]) == pytest.approx(kp * math.sqrt(0.6 * kd * 20 / 3e4) * 2 / kd * (1 - math.exp(-kd * 2e6 / 2)), rel=1e-5)
    assert "polymer_gel_effect" in {i.code for i in out["issues"]}


@pytest.mark.parametrize(("share", "dispersity"), [(0.0, 1.5), (1.0, 2.0)])
def test_dispersity_of_combination_and_disproportionation(share, dispersity):
    v, _ = solved(time=60.0, disproportionation=share)
    assert v["dispersity"] == pytest.approx(dispersity, rel=2e-3)
    kinetic = v["propagation_rate"] * 8350 / (2 * math.sqrt(0.6 * 1e-5 * 20 * 3e4))
    assert v["number_length"] == pytest.approx(kinetic * (2 if share == 0 else 1), rel=2e-3)


def test_transfer_follows_mayo():
    """1/X_n = 1/X_n0 + C_S S/M (Mayo), for propagation steps per chain (one less than its length)."""
    base, _ = solved(time=60.0, disproportionation=1.0)
    moved, _ = solved(time=60.0, disproportionation=1.0, transfer_agent=0.05, agent_concentration=100.0, transfer_monomer=6e-5)
    assert 1 / (moved["number_length"] - 1) - 1 / (base["number_length"] - 1) == pytest.approx(0.05 * 100 / 8350 + 6e-5, rel=2e-3)


def test_distribution_agrees_with_its_moments():
    for change in ({}, {"disproportionation": 1.0, "time": 2e5}, {"transfer_monomer": 1e-3}):
        v, out = solved(**change)
        assert area(out) == pytest.approx(1, abs=0.005)
        assert area(out, 1) / 1000 == pytest.approx(v["weight_average_mass"], rel=0.02)
        assert 1 / (area(out, -1) * 1000) == pytest.approx(v["number_average_mass"], rel=0.02)
    v, _ = solved()
    assert v["polymer_mass"] == pytest.approx(8350 * v["conversion"] * 0.10415)


def test_moments_sum_the_instantaneous_chains():
    alpha, radicals, transfer, stop, share = 0.95, 2.0, 0.3, 0.8, 0.4
    kt = stop / 2 / radicals
    dead = [(transfer + stop * share) * radicals * (1 - alpha) * alpha ** (n - 1) + kt * (1 - share) * radicals**2 * (n - 1) * (1 - alpha) ** 2 * alpha ** (n - 2) if n > 1
            else (transfer + stop * share) * radicals * (1 - alpha) for n in range(1, 2000)]
    rates = moments_of_growth(alpha, radicals, transfer, stop, share)
    for power, rate in enumerate(rates):
        assert rate == pytest.approx(sum(n**power * d for n, d in enumerate(dead, start=1)), rel=1e-9)


def test_step_growth_of_flory():
    out = run("polymerization", None, {"service": "step", "time": 1000.0, "rate": 9.9e-5, "group_concentration": 1000.0, "molar_mass": 0.1})
    v = {k: x["value"] for k, x in out["values"].items()}
    assert v["conversion"] == pytest.approx(0.99) and v["number_length"] == pytest.approx(100) and v["weight_length"] == pytest.approx(199) and v["dispersity"] == pytest.approx(1.99)
    assert area(out) == pytest.approx(1, abs=0.005)


def test_input_problems():
    for change, code in (({"monomer": "own"}, "missing_spec"), ({"efficiency": 1.5}, "out_of_range"), ({"rate": 1.0}, "invalid_option"), ({"service": "ring"}, "invalid_option")):
        assert run("polymerization", None, {**STYRENE, **change})["issues"][0].code == code
    assert "polymer_temperature_range" in {i.code for i in solved(temperature=400.0)[1]["issues"]}
