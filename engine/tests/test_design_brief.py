import json

import pytest

from opd_engine.design import brief
from opd_engine.runtime import design_brief_json
from opd_engine.templates import routes


@pytest.fixture
def hda():
    return {
        "version": "1", "product": "benzene", "capacity": 25, "purity": 0.99,
        "raw_materials": ["hda-toluene-feed", "hda-hydrogen-feed"],
        "objective": "meet_specifications", "investment_limit": None,
    }


def test_hda_handoff_uses_metadata_without_solving(hda, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Brief screening must not run a flowsheet")

    monkeypatch.setattr(routes, "simulate", forbidden)
    result = json.loads(design_brief_json(json.dumps(hda)))
    assert result["ok"]
    assert result["accepted"]["operating_hours"] == 8000
    assert result["annual_amount_from_capacity"] == {"value": 720_000_000, "unit": "mol/year"}
    assert result["next_step"] == {"action": "check_template_specifications", "routes": ["hda-benzene-plant-template"]}
    hda_row, direct, indirect = result["routes"]
    assert hda_row["capacity"]["range"] is None
    assert hda_row["capacity"]["mode"] == "bounded_feed_scaling"
    assert hda_row["capacity"]["fresh_feed_limits"]["hda-toluene-feed"] == {
        "unit": "mol/s", "lower": 0, "upper": 30.194444444444443, "source": "DECISIONS.md#D961",
    }
    assert hda_row["purity"]["status"] == "requires_template_check"
    assert hda_row["coverage"] == "template_without_cost"
    assert hda_row["validation"]["status"] == "unverified"
    assert result["validation"] == "not_validated"
    assert {unit["type"] for unit in hda_row["costs"]["uncosted_units"]} == {"conversion_reactor", "valve"}
    for row in (direct, indirect):
        assert row["missing_raw_materials"] == ["patil-system-1-aromatics"]
        assert row["capacity"]["mode"] == "saved_point_only"
        assert row["validation"]["status"] == "reference_cases"


@pytest.mark.parametrize(
    ("field", "value"),
    [("version", "2"), ("capacity", "25"), ("capacity", True), ("capacity", float("inf")),
     ("capacity", 0), ("purity", 1.01), ("purity", 0), ("operating_hours", 8785),
     ("operating_hours", None), ("annual_amount", -1), ("investment_limit", -1),
     ("objective", "make it cheap"), ("raw_materials", []), ("extra", False)],
)
def test_strict_inputs(hda, field, value):
    result = brief.design_brief(hda | {field: value})
    assert result["refusal"]["code"] == "contradictory_brief"
    assert result["contradictions"][0]["fields"] == [field]
    assert field not in result["accepted"]
    assert result["next_step"] is None


def test_hours_and_annual_amount_use_common_basis(hda):
    hda.update(operating_hours=8784, purity=1, annual_amount=790_560_000)
    assert brief.design_brief(hda)["ok"]
    mismatch = brief.design_brief(hda | {"annual_amount": 790_558_000})
    assert mismatch["contradictions"] == [
        {"code": "annual_amount_mismatch", "fields": ["annual_amount", "capacity", "operating_hours"]}
    ]
    overflow = json.loads(design_brief_json(json.dumps(hda | {"capacity": 1e308})))
    assert overflow["annual_amount_from_capacity"] is None
    assert overflow["contradictions"][0]["code"] == "annual_amount_out_of_range"


def test_missing_and_conflicting_raw_materials(hda):
    incomplete = brief.design_brief({"version": "1", "product": "benzene"})
    assert incomplete["missing"] == ["capacity", "purity", "raw_materials", "objective", "investment_limit"]
    assert brief.design_brief(hda | {"raw_materials": ["hda-toluene-feed"]})["routes"][0][
        "missing_raw_materials"
    ] == ["hda-hydrogen-feed"]
    wrong = brief.design_brief(hda | {"raw_materials": ["brine", "brine"]})
    assert [issue["code"] for issue in wrong["contradictions"]] == [
        "duplicate_raw_materials", "unused_raw_materials", "no_matching_raw_material_set"
    ]
    assert wrong["contradictions"][1]["ids"] == ["brine"]
    assert wrong["next_step"] is None


def test_investment_limit_requires_a_cost_basis_and_cost_coverage(hda):
    limited = hda | {"investment_limit": 1_000_000}
    unpriced = brief.design_brief(limited)
    assert unpriced["missing"] == ["cost_basis"]
    assert unpriced["contradictions"][0]["code"] == "investment_requires_cost_basis"
    basis = {"currency": "USD", "year": 2001}
    assert brief.design_brief(limited | {"cost_basis": basis})["missing"] == ["cost_basis.cost_index"]
    basis["cost_index"] = {"value": 397, "source": "opd_engine/costing.py base basis"}
    result = brief.design_brief(limited | {"cost_basis": basis})
    assert result["refusal"]["code"] == "capital_coverage_unavailable"
    assert result["next_step"] is None
    invalid = brief.design_brief(limited | {"cost_basis": basis | {"year": 2201, "currency": "EUR"}})
    assert [issue["fields"] for issue in invalid["contradictions"]] == [["cost_basis.currency"], ["cost_basis.year"]]


def test_operating_objective_needs_prices_per_eligible_route(hda):
    materials = hda["raw_materials"] + ["patil-system-1-aromatics"]
    economic = hda | {"raw_materials": materials, "objective": "minimize_operating_cost",
                      "cost_basis": {"currency": "USD", "year": 2001}}
    assert brief.design_brief(economic)["missing"] == [
        "utility_prices", "feed_prices.hda-hydrogen-feed", "feed_prices.hda-toluene-feed",
        "feed_prices.patil-system-1-aromatics",
    ]
    fixture_price = {"value": 0, "source": "synthetic test tariff"}
    result = brief.design_brief(economic | {
        "utility_prices": {"lp_steam": fixture_price},
        "feed_prices": {"patil-system-1-aromatics": fixture_price},
    })
    assert result["next_step"]["routes"] == ["patil-direct", "patil-indirect"]
    assert result["routes"][0]["missing_feed_prices"] == ["hda-hydrogen-feed", "hda-toluene-feed"]
    assert result["routes"][1]["costs"]["purchased_utility_price_keys"] is None


def test_unknown_chemistry_only_and_unavailable_are_refused(hda, tmp_path):
    for product, level in (("propylene-oxide", "not_covered"), ("ammonia", "chemistry_only")):
        result = brief.design_brief(hda | {"product": product, "raw_materials": ["test-feed"]})
        assert result["coverage"] == level
        assert result["refusal"]["code"] == level
        assert result["routes"] == []
        assert result["next_step"] is None
    result = brief.design_brief(hda, examples=tmp_path)
    assert not result["ok"]
    assert result["refusal"]["code"] == "template_unavailable"
    assert all(row["refusal"]["code"] == "template_unavailable" for row in result["routes"])


def test_cost_coverage_level_with_explicit_audit(hda, monkeypatch):
    # Exercise the positive catalog branch without implying coverage for real HDA.
    monkeypatch.setitem(brief._CAPITAL_GAPS, "hda-benzene-plant-template", set())
    result = brief.design_brief(hda | {
        "objective": "minimize_capital_cost",
        "cost_basis": {"currency": "USD", "year": 2001, "cost_index": {"value": 397, "source": "test"}},
    })
    assert result["coverage"] == "template_with_cost"
    assert result["ok"]
