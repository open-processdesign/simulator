"""Replay D994 designs and the existing comparison cases from the repo root."""

import argparse
import json
from pathlib import Path

from opd_engine.benchmark import benchmark
from opd_engine.runtime import azeotrope_split, simulate

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def extractive_case():
    doc = read("validation/extractive-ethanol-glycerol-25.case.json")["document"]
    feed = doc["streams"][0]["state"]
    return doc, {
        "mode": "extractive", "feed": feed, "key": "et", "solvent": "gl",
        "pressure": 101325, "solvent_temperature": 298.15,
        "recycle_rate": 0.44 * feed["molar_flow"]["value"], "makeup_rate": 0.001,
        "distillate_rate": 13.88888888888889, "purity": 0.98, "recovery": 0.98,
        "solvent_stage": 4, "columns": [
            {"stages": 25, "feed_stage": 22, "reflux_ratio": 1.6},
            {"stages": 8, "feed_stage": 4, "reflux_ratio": 0.5},
        ],
    }


def decanter_case():
    doc = read("examples/butanol-water-decanter.opd.json")
    return doc, {
        "mode": "decanter", "feed": doc["streams"][0]["state"], "key": "butanol",
        "pressure": 101325, "decanter_temperature": 313.15, "purity": 0.99, "recovery": 0.99,
        "columns": [{"stages": 8, "boilup_ratio": 4}, {"stages": 6, "boilup_ratio": 0.35}],
    }


def report(doc, request):
    result = azeotrope_split(doc, request)
    info = {k: v for k, v in result.items() if k not in ("document", "component_balances", "evidence")}
    info["screen"] = {k: v for k, v in result["evidence"].items()
                      if k not in ("curves", "pair_parameters", "residue_branches")}
    if "component_balances" in result:
        info["max_component_residual_mol_s"] = max(
            abs(c["residual"]["value"]) for unit in result["component_balances"].values() for c in unit.values()
        )
        info["duties_W"] = duties(result["document"]["results"])
    print(json.dumps(info, indent=2, allow_nan=False), flush=True)
    return result["status"]


def duties(results):
    return {uid: {k: v["value"] for k, v in unit.items() if k.endswith("duty")}
            for uid, unit in results["units"].items() if any(k.endswith("duty") for k in unit)}


def references():
    converged = True
    for filename, outlets in (
        ("ethanol-extractive-distillation", ("S3", "S4")),
        ("butanol-water-decanter", ("S9", "S10")),
    ):
        run = simulate(read(f"examples/{filename}.opd.json"))
        converged &= run["converged"]
        info = {"case": filename, "status": run["converged"], "issues": run["issues"]}
        if run["converged"]:
            results = run["document"]["results"]
            info["duties_W"] = duties(results)
            info["outlets"] = {sid: {k: results["streams"][sid][k] for k in ("molar_flow", "mole_fractions")}
                               for sid in outlets}
        print(json.dumps(info, indent=2, allow_nan=False), flush=True)
    case = read("validation/extractive-ethanol-glycerol-25.case.json")
    comparison = benchmark(None, case)
    print(json.dumps(comparison, indent=2, allow_nan=False), flush=True)
    return converged and comparison["status"] == "pass"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("extractive", "decanter", "refusal", "references"))
    parser.add_argument("--screen", action="store_true", help="Run the design screen without a column solve.")
    args = parser.parse_args()
    if args.case == "references":
        return 0 if references() else 1
    doc, request = extractive_case() if args.case == "extractive" else decanter_case()
    request["solve"] = not args.screen
    if args.case == "refusal":
        request["decanter_temperature"] = 380.0
    expected = "refused" if args.case == "refusal" else "candidate" if args.screen else "solved"
    return 0 if report(doc, request) == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())

