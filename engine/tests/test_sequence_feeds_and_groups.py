"""D984 request compatibility, group cuts and rigorous acceptance checks."""
from copy import deepcopy
import hashlib
import json

import pytest

from opd_engine import runtime
from opd_engine.synthesis.evaluate import _assess, evaluate
from opd_engine.synthesis.screening import screen
from opd_engine.synthesis.sequences import generate
from test_sequences import SCHEMA, case, q


def d984_case():
    document, request = case(3, purity=0.98, recovery=0.98)
    ids = ["pentane", "hexane", "heptane"]
    document["components"] = [{"id": c, "name": c, "cas": cas}
                              for c, cas in zip(ids, ("109-66-0", "110-54-3", "142-82-5"))]
    request["feed"]["mole_fractions"] = dict.fromkeys(ids, 1 / 3)
    request["feed"]["pressure"] = q(101325, "Pa")
    request["targets"] = [{"component": c, "purity": 0.98, "recovery": 0.98} for c in ids]
    return document, request


def as_groups(request):
    targets = request.pop("targets")
    request["product_groups"] = [dict(components=[t["component"]], purity=t["purity"], recovery=t["recovery"])
                                 for t in targets]
    return request["product_groups"]


def test_single_feed_and_singletons_preserve_legacy():
    document, request = d984_case()
    document["name"] = "D984 alkanes"
    equivalent = deepcopy(request)
    equivalent["feeds"] = [equivalent.pop("feed")]
    as_groups(equivalent)
    baseline = runtime.distillation_sequences(document, request)
    assert baseline["ok"]
    # Generation snapshot from the parent implementation, including ids and OPD documents.
    payload = json.dumps(baseline, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(payload).hexdigest() == "ac87630e4feaa3e28686db8da2efb9961788d8b65e93d236931ca5b960ca2ff4"
    assert runtime.distillation_sequences(document, equivalent) == baseline
    screened = runtime.screen_sequences(baseline["comparison"])
    assert screened["ok"]
    rigorous = runtime.evaluate_sequences(screened["comparison"], {"candidate": "SEQ-1"})
    assert rigorous["ok"]
    result = rigorous["comparison"]["candidates"][0]["rigorous"]
    assert result["status"] == "solved", result["reasons"]
    assert [p["purity"]["value"] for p in result["products"]] == pytest.approx(
        [0.99001, 0.98002, 0.99001], abs=5e-6)


def test_mixer_accepts_disjoint_feeds_and_defaults_to_lowest_pressure():
    document, request = d984_case()
    feed = request.pop("feed")
    request["feeds"] = [dict(feed, molar_flow=q(40, "mol/s"), mole_fractions={"pentane": 1}),
                        dict(feed, pressure=q(200000, "Pa"), molar_flow=q(60, "mol/s"),
                             mole_fractions={"hexane": 0.5, "heptane": 0.5})]
    comparison = generate(document, request)
    assert comparison.problem.feed.mole_fractions == {"pentane": 0.4, "hexane": 0.3, "heptane": 0.3}
    assert comparison.problem.pressure == 101325
    assert comparison.problem.feed.temperature is comparison.problem.feed.vapor_fraction is None
    for candidate in comparison.candidates:
        SCHEMA.validate(candidate.document)
        assert not runtime.validate(candidate.document)
        inlets = [s for s in candidate.document["streams"] if s["to"]["unit"] == "MIX-1"]
        assert [s["state"]["molar_flow"]["value"] for s in inlets] == [40, 60]
        assert candidate.validation == "not_validated"


def test_trees_use_group_boundaries_and_explain_unsupported_rigorous_scope():
    document, request = case(5)
    groups = as_groups(request)
    groups[0]["components"] += groups.pop(1)["components"]
    groups[1]["components"] += groups.pop(2)["components"]
    comparison = generate(document, request)
    assert [c.structure for c in comparison.candidates] == ["AB/CDE, CD/E", "ABCD/E, AB/CD"]
    for candidate in comparison.candidates:
        assert set(candidate.products) == {g["components"][0] for g in groups}
        for col in candidate.columns:
            assert all(set(g["components"]).isdisjoint(col.distillate) or
                       set(g["components"]).isdisjoint(col.bottoms) for g in groups)
    assert all(c.rigorous.reasons[0].code == "outside_rigorous_scope"
               for c in evaluate(comparison).candidates)


@pytest.mark.parametrize("problem", ("both_feeds", "absent", "noncontiguous", "duplicate",
                                     "invalid_range", "foreign_range", "pressure_mode"))
def test_invalid_extended_requests(problem):
    document, request = d984_case()
    if problem == "both_feeds":
        request["feeds"] = [request["feed"]]
    elif problem == "absent":
        feed = request.pop("feed")
        request["feeds"] = [dict(feed, mole_fractions={"pentane": 1})] * 2
    else:
        groups = as_groups(request)
        if problem == "noncontiguous":
            groups[0]["components"] += groups.pop(2)["components"]
        elif problem == "duplicate":
            groups[0]["components"] += groups[1]["components"]
        else:
            groups[0]["components"] += groups.pop(1)["components"]
            if problem == "invalid_range":
                groups[0]["composition_ranges"] = {"pentane": [0.8, 0.2]}
            elif problem == "foreign_range":
                groups[0]["composition_ranges"] = {"heptane": [0.2, 0.8]}
            else:
                request["pressure_selection"] = {}
    assert not runtime.distillation_sequences(document, request)["ok"]


def test_rigorous_mixed_product_checks_composition_and_component_balance():
    document, request = d984_case()
    groups = as_groups(request)
    groups[1]["components"] += groups.pop(2)["components"]
    groups[1]["composition_ranges"] = {"hexane": [0.45, 0.55], "heptane": [0.45, 0.55]}
    comparison = evaluate(screen(generate(document, request)))
    candidate, = comparison.candidates
    result = candidate.rigorous
    assert result.status == "solved", result.reasons
    blend = result.products[1]
    assert blend.components == ["hexane", "heptane"]
    assert blend.purity.value == pytest.approx(sum(x.value for x in blend.composition.values()))
    assert blend.recovery.value >= 0.98
    assert len([f for f in result.figures if f.quantity == "component_balance_error"]) == 6
    opinion = runtime.sequence_report(comparison.to_dict())
    assert opinion["ok"]
    assert opinion["report"]["product_groups"] == [["pentane"], ["hexane", "heptane"]]

    groups[1]["composition_ranges"]["hexane"] = [0.7, 0.8]
    narrow = generate(document, request).problem
    missed = _assess(candidate, narrow, deepcopy(result.document))
    assert missed.status == "not_converged"
    assert [f.quantity for f in missed.reasons[0].figures] == [
        "mole_fraction_hexane", "composition_lower", "composition_upper"]

    perturbed = deepcopy(result.document)
    perturbed["results"]["streams"][blend.stream]["mole_fractions"]["hexane"] -= 0.01
    unbalanced = _assess(candidate, comparison.problem, perturbed)
    assert any(r.code == "balance_not_closed" and r.params == {"balance": "hexane"}
               for r in unbalanced.reasons)
