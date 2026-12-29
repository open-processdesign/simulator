"""Replay the D987 contract examples from the repository root."""

import json

from opd_engine.runtime import design_brief_json


HDA = {
    "version": "1",
    "product": "benzene",
    "capacity": 25,
    "purity": 0.99,
    "raw_materials": ["hda-toluene-feed", "hda-hydrogen-feed"],
    "operating_hours": 8000,
    "annual_amount": 720_000_000,
    "objective": "meet_specifications",
    "investment_limit": None,
}
ACETONE = HDA | {
    "product": "acetone",
    "capacity": 1,
    "purity": 0.95,
    "raw_materials": ["acetone-laden-air", "makeup-water"],
    "annual_amount": 28_800_000,
}
CASES = {
    "benzene_from_toluene": HDA,
    "acetone_without_cost": ACETONE,
    "contradictory": HDA | {"purity": 1.01, "annual_amount": 700_000_000, "raw_materials": ["brine"]},
    "incomplete": {"version": "1", "product": "benzene"},
    "outside_library": HDA | {"product": "propylene-oxide"},
}


def main() -> None:
    results = {name: json.loads(design_brief_json(json.dumps(request))) for name, request in CASES.items()}
    hda, acetone, contradictory, incomplete, outside = results.values()
    assert hda["next_step"]["routes"] == ["hda-benzene-plant-template"]
    assert hda["annual_amount_from_capacity"]["value"] == 720_000_000
    assert acetone["next_step"]["routes"] == ["acetone-absorber-stripper"]
    assert acetone["coverage"] == "template_without_cost"
    assert {issue["code"] for issue in contradictory["contradictions"]} == {
        "invalid_field", "annual_amount_mismatch", "unused_raw_materials", "no_matching_raw_material_set",
    }
    assert incomplete["missing"] == ["capacity", "purity", "raw_materials", "objective", "investment_limit"]
    assert outside["coverage"] == "not_covered" and outside["routes"] == []
    assert all(result["next_step"] is None for result in (contradictory, incomplete, outside))
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
