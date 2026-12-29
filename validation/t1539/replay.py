"""Replay D992 with the supplied CHEMCAD table, a small budget, and a stop."""

import argparse
import json
from pathlib import Path

from opd_engine.models import load
from opd_engine.runtime import design_study_json

ROOT = Path(__file__).resolve().parents[2]
BRIEF = {
    "version": "1", "product": "benzene", "capacity": 7.85, "purity": 0.994,
    "raw_materials": ["hda-toluene-feed", "hda-hydrogen-feed"],
    "objective": "meet_specifications", "investment_limit": None, "operating_hours": 8000,
}


def run(stop=None, **budget):
    result = json.loads(design_study_json(json.dumps({"brief": BRIEF, **budget}), stop))
    for candidate in result["candidates"]:
        load(candidate["document"])
        for trial in candidate["trials"]:
            load(trial["document"])
    assert result["solves"] == sum(c["solves"] for c in result["candidates"])
    return result


def chemcad_comparison(candidate):
    path = ROOT / "engine/tests/data/hda_chemcad_case.json"
    reference = json.loads(path.read_text(encoding="utf-8"))["streams"]
    doc = candidate["document"]
    states = doc["results"]["streams"]

    def state(direction, uid, port=None):
        sid = next(s["id"] for s in doc["streams"] if s[direction]["unit"] == uid
                   and (port is None or s[direction]["port"] == port))
        return states[sid]

    fresh = state("from", "LiquidFeed")["molar_flow"]["value"]
    scale = reference["3"]["molar_flow_kmol_h"] / fresh
    streams = {
        "6": state("to", "Reactor"), "11": state("from", "PhaseSplit", "liquid"),
        "14": state("to", "Purge"), "15": state("to", "GasReturn"),
        "20": state("to", "PrimaryProduct"), "22": state("to", "Byproduct"),
        "24": state("to", "LiquidReturn"),
    }
    rows = {}
    for sid, stream in streams.items():
        expected = reference[sid]["molar_flow_kmol_h"]
        calculated = stream["molar_flow"]["value"] * scale
        rows[sid] = {"calculated": calculated, "reference": expected,
                     "relative_difference": calculated / expected - 1,
                     "limit": 0.005, "within_limit": abs(calculated / expected - 1) <= 0.005}
    # Table 20 purity is printed to four decimals in docs/VALIDATION.md.
    observed = streams["20"]["mole_fractions"]["benzene"]
    return {"source": "CHEMCAD 8.1 supplied HDA stream table",
            "basis": "CHEMCAD fresh-toluene flow, kmol/h",
            "fresh_toluene_kmol_h": reference["3"]["molar_flow_kmol_h"],
            "flows": rows, "purity": {"calculated": observed, "reference": 0.9942,
                                      "difference": observed - 0.9942, "limit": 0.0005,
                                      "within_limit": abs(observed - 0.9942) <= 0.0005}}


def summary(result):
    return {key: value for key, value in result.items() if key not in {"brief", "candidates"}} | {
        "candidates": [
            {key: value for key, value in candidate.items() if key not in {"document", "trials", "cost"}} | {
                "cost": None if candidate["cost"] is None else {
                    key: value for key, value in candidate["cost"].items() if key != "equipment"},
                "trials": [{key: value for key, value in trial.items() if key not in {"document", "cost"}}
                           for trial in candidate["trials"]],
            } for candidate in result["candidates"]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="directory for full reports and ordinary OPD files")
    parser.add_argument("--seconds", type=float, default=100, help="time budget of the normal run")
    parser.add_argument("--solves", type=int, default=24, help="solve budget of the normal run")
    options = parser.parse_args()
    normal = run(max_solves=options.solves, max_seconds=options.seconds)
    small = run(max_solves=1)
    checkpoints = 0

    def stop():
        nonlocal checkpoints
        checkpoints += 1
        return checkpoints >= 5

    stopped = run(stop=stop)
    assert normal["ok"], normal["issues"]
    assert small["solves"] == 1 and small["termination"] == "solve_budget"
    assert stopped["termination"] == "user" and stopped["best_so_far"] is not None
    best = next(c for c in normal["candidates"] if c["id"] == normal["best_so_far"])
    comparison = chemcad_comparison(best)
    runs = {"normal": normal, "small": small, "stopped": stopped}
    if options.output:
        options.output.mkdir(parents=True, exist_ok=True)
        for name, result in runs.items():
            for c in result["candidates"]:
                (options.output / f"{name}-{c['id']}.opd.json").write_text(
                    json.dumps(c["document"], indent=2, allow_nan=False) + "\n", encoding="utf-8")
            (options.output / f"{name}.json").write_text(
                json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({**{name: summary(result) for name, result in runs.items()},
                      "chemcad": comparison}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
