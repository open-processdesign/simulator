"""Replay the D988 engineering example from the repository root."""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from time import monotonic

from opd_engine.runtime import distillation_sequences, evaluate_sequences, screen_sequences, sequence_robustness
from opd_engine.utilities import GJ, utilities
from validation.t1513.replay import FEEDS, quantity


def comparison():
    pressure, components = FEEDS["alkanes"]
    source = {"name": "D988 alkanes", "thermo": {"package": "PR"},
              "components": [{"id": name, "name": name, "cas": cas} for name, cas in components]}
    request = {"feed": {"pressure": quantity(pressure, "Pa"), "molar_flow": quantity(100, "mol/s"),
                        "vapor_fraction": quantity(0, "1"),
                        "mole_fractions": {name: 1 / 3 for name, _ in components}},
               "targets": [{"component": name, "purity": 0.98, "recovery": 0.98} for name, _ in components]}
    generated = distillation_sequences(source, request)
    assert generated["ok"], generated
    screened = screen_sequences(generated["comparison"])
    assert screened["ok"], screened
    for candidate in screened["comparison"]["candidates"]:
        if candidate["screening"]["status"] == "eliminated":
            # Try both topologies even when the shortcut bill rules one out.
            candidate["screening"].update(status="kept", reasons=[
                {"code": "screening_not_possible", "params": {"issue": "not_validated"}},
            ])
    solved = evaluate_sequences(screened["comparison"])
    assert solved["ok"], solved
    result = solved["comparison"]
    assert all(c["rigorous"]["status"] == "solved" for c in result["candidates"]), result
    return result


def run(solved, request):
    before = deepcopy(solved)
    result = sequence_robustness(solved, request)
    assert result["ok"], result["issues"]
    assert solved == before
    print(json.dumps(result, indent=2, allow_nan=False), flush=True)
    for utility, sweep in result["price_sweeps"].items():
        for pair in sweep["pairs"]:
            crossing = pair["equality"]
            if crossing is None:
                continue
            prices = result["basis"]["prices_USD_per_J"] | {utility: crossing["value"]}
            bills = []
            for candidate in solved["candidates"]:
                doc = candidate["rigorous"]["document"]
                assigned = utilities(doc, {})
                plan = utilities(doc, {
                    "operating_time": result["basis"]["operating_hours"] * 3600,
                    "assignments": {row["id"]: row["utility"] for row in assigned["loads"]},
                    "utilities": {name: {"price": price} for name, price in prices.items()},
                })
                assert plan["ok"] and plan["complete"], plan["issues"]
                bills.append(plan["totals"]["annual_cost"]["value"])
                assert abs(bills[-1] - crossing["annual_costs"][candidate["id"]]) <= 1
            assert abs(bills[0] - bills[1]) <= 1
            assert crossing["lower_cost"] is None
            print(f"{utility}: equality {crossing['value'] * GJ:.9f} USD/GJ; "
                  f"independently substituted difference {bills[0] - bills[1]:+.9g} USD/year", flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices-only", action="store_true")
    args = parser.parse_args()
    start = monotonic()
    solved = comparison()
    print(f"Base solve completed in {monotonic() - start:.2f} s", flush=True)
    prices = {"lp_steam": [0, 100 / GJ], "cooling_water": [0, 100 / GJ]}
    request = {"price_ranges": prices, "hours_range": [0, 8784]}
    if not args.prices_only:
        request.update(feed_range=[90, 110], methods=[{"package": "PR"}, {"package": "SRK"}])
    base = run(solved, request)
    stress = run(solved, {"price_ranges": prices, "prices": {"cooling_water": 20 / GJ}})
    assert base["price_sweeps"]["cooling_water"]["pairs"][0]["status"] == "turning_point"
    assert base["price_sweeps"]["lp_steam"]["pairs"][0]["status"] == "none_in_range"
    assert stress["price_sweeps"]["lp_steam"]["pairs"][0]["status"] == "turning_point"
    assert base["base"]["frontier"] == ["SEQ-1"]
    assert stress["base"]["frontier"] == ["SEQ-1", "SEQ-2"]
    if not args.prices_only:
        assert base["feed"]["status"] == "none_bracketed"
        assert len(base["methods"]) == 2
        assert all(row["status"] == "solved" for scenario in base["methods"] for row in scenario["points"])
    print(f"Replay completed in {monotonic() - start:.2f} s", flush=True)

