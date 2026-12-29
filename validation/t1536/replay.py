"""Replay the direct T1535 HDA candidate with the solved D989 heat network."""

import argparse
import json
import runpy
from pathlib import Path

from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.runtime import candidate_heat_recovery, recycle_candidates

BASIS = {"operating_hours": 8000, "capital_charge": 0.2, "relative_uncertainty": 0.10}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="save the solved network as an OPD JSON document")
    args = parser.parse_args()
    t1535 = runpy.run_path(str(Path(__file__).resolve().parents[1] / "t1535" / "replay.py"))
    generated = recycle_candidates(t1535["hda_request"]())
    direct = next(c for c in generated["candidates"] if c["id"] == "direct")
    baseline = ReferenceAdapter().simulate(direct["document"])
    assert baseline.converged, baseline.issues
    result = candidate_heat_recovery(baseline.document, BASIS)
    assert result["ok"], result
    solved = result.pop("document")
    result["recycle_before"] = [i.params for i in baseline.issues if i.code == "recycle_converged"]
    products = {unit["id"] for unit in solved["units"] if unit["type"] == "product"}
    result["product_flows"] = {
        stream["to"]["unit"]: {
            side: doc["results"]["streams"][stream["id"]]["molar_flow"]["value"]
            for side, doc in (("before", baseline.document), ("after", solved))
        }
        for stream in solved["streams"] if stream["to"]["unit"] in products
    }
    assert result["matches"] and result["matches"][0]["minimum_approach"] >= 9.99
    assert result["after"]["screened_utility_duty"]["heating"] < result["before"]["screened_utility_duty"]["heating"]
    assert result["after"]["screened_utility_duty"]["cooling"] < result["before"]["screened_utility_duty"]["cooling"]
    for side in ("before", "after"):
        equipment = result[side].pop("equipment")
        result[side]["thermal_equipment"] = [
            {key: row[key] for key in ("unit", "equipment", "size", "bare_module_cost")}
            for row in equipment if row["equipment"] in {"fired_heater", "fixed_tube_sheet"}
        ]
    if args.output:
        args.output.write_text(json.dumps(solved, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
