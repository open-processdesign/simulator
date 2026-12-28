from copy import deepcopy
from time import perf_counter

import pytest

from opd_engine.design.changes import (
    MAX_CANDIDATES, StructureComparisonLimit, apply_change, generate_changes, same_structure,
)
from opd_engine.models import load
from opd_engine.runtime import simulate, validate
from opd_engine.synthesis.sequences import generate
from test_pressure_equipment import pressure_case
from test_recycle import mixer_splitter_loop, q, s
from test_sequences import case as sequence_case


HEATER = {"type": "heater", "specs": {"temperature": q(330, "K")}}
VALVE = {"type": "valve", "specs": {"pressure": q(150000, "Pa")}}
EXPANDER = {"specs": {"pressure": q(100000, "Pa"), "efficiency": q(0.8, "1")}}


def change(document, rule, target, arguments=None, parent="base"):
    return apply_change(document, rule, target, parent=parent, arguments=arguments)


def test_insert_then_remove_restores_structure_and_feed_state():
    original = pressure_case("valve", VALVE["specs"], pressure=300000)
    original["units"][1]["id"] = original["streams"][0]["to"]["unit"] = "ChangeUnit1"
    original["streams"][1]["from"]["unit"] = "ChangeUnit1"
    original["streams"][1]["id"] = "ChangeStream1"
    snapshot = deepcopy(original)
    edited = change(original, "insert", "in", HEATER)
    assert edited == change(original, "insert", "in", HEATER)
    assert edited["change"] == {"parent": "base", "rule": "insert", "target": "in", "arguments": HEATER}
    inserted = edited["document"]
    assert not validate(inserted)
    assert load(inserted).stream("ChangeStream2").from_.unit == "ChangeUnit2"
    assert not same_structure(original, inserted)
    removed = change(inserted, "remove", "ChangeUnit2", parent="inserted")
    assert removed["change"]["parent"] == "inserted"
    assert not validate(removed["document"])
    assert same_structure(original, removed["document"])
    assert original == snapshot == removed["document"]


def test_chained_pressure_replacement_solves_and_drops_old_results():
    original = pressure_case("valve", VALVE["specs"], pressure=300000)
    solved = simulate(original)
    assert solved["converged"]
    replaced = change(solved["document"], "replace", "E", EXPANDER)["document"]
    assert "results" not in replaced and "results" in solved["document"]
    assert load(replaced).unit("E").type == "expander"
    assert replaced["streams"] == original["streams"]
    chain = change(replaced, "insert", "out", HEATER, parent="replaced")["document"]
    result = simulate(chain)
    assert result["converged"], result["issues"]
    assert result["document"]["results"]["streams"]["ChangeStream1"]["temperature"] == q(330, "K")


def test_reconnect_sequence_changes_port_roles_without_leaving_open_ends():
    original = generate(*sequence_case(3)).candidates[0].document
    outlets = [s for s in original["streams"] if s["from"]["unit"] == "T-1"]
    left, right = outlets
    edited = change(original, "reconnect", left["id"], {"other": right["id"]})["document"]
    assert not validate(edited)
    fs = load(edited)
    assert fs.stream(left["id"]).to.model_dump() == right["to"]
    assert fs.stream(right["id"]).to.model_dump() == left["to"]
    assert not same_structure(original, edited)


def test_batch_skips_a_reconnection_with_the_parents_structure():
    original = generate(*sequence_case(3)).candidates[0].document
    left, right = [s["id"] for s in original["streams"] if s["from"]["unit"] == "T-2"]
    result = generate_changes(original, [
        {"rule": "reconnect", "target": left, "arguments": {"other": right}},
    ], parent="base")
    assert result["candidates"] == []
    assert result["skipped"] == [{"index": 0, "error": "duplicate_structure"}]


def test_insert_and_remove_on_existing_recycle():
    original = mixer_splitter_loop(0.2)
    original["streams"][2]["state"] = {"temperature": q(300, "K")}
    inserted = change(original, "insert", "S3", HEATER)["document"]
    assert not validate(inserted)
    assert load(inserted).stream("S3").state.temperature.value == 300
    recovered = change(inserted, "remove", "ChangeUnit1")["document"]
    assert same_structure(original, recovered)


@pytest.mark.parametrize("rule,target,arguments,error", [
    ("bad", "M", None, "unknown_rule"),
    ("insert", "M", HEATER, "unknown_target"),
    ("insert", "S1", {"type": "heater", "specs": {}}, "invalid_candidate"),
    ("remove", "SP", None, "rule_not_applicable"),
    ("replace", "M", EXPANDER, "rule_not_applicable"),
    ("reconnect", "S3", {"other": "missing"}, "unknown_target"),
    ("reconnect", "S3", {"other": "S1"}, "rule_not_applicable"),
])
def test_rejected_changes_report_codes(rule, target, arguments, error):
    original = mixer_splitter_loop(0.2)
    snapshot = deepcopy(original)
    assert change(original, rule, target, arguments)["error"] == error
    assert original == snapshot


def test_remove_rejects_saved_outlet_state():
    original = pressure_case("valve", VALVE["specs"])
    original["streams"][1]["state"] = {"temperature": q(300, "K")}
    assert change(original, "remove", "E") == {"error": "stream_has_state"}


def test_renamed_reordered_and_respecified_copy_matches():
    original = mixer_splitter_loop(0.2)
    renamed = deepcopy(original)
    renamed["name"] = "Renamed"
    renamed["layout"] = {"OtherM": {"x": 4, "y": 5}}
    for unit in renamed["units"]:
        unit.update(id="Other" + unit["id"], label="New label")
    for stream in renamed["streams"]:
        stream["id"] = "Other" + stream["id"]
        for end in ("from", "to"):
            stream[end]["unit"] = "Other" + stream[end]["unit"]
    renamed["units"][2]["specs"]["split_back"]["value"] = 0.4
    renamed["units"].reverse()
    renamed["streams"].reverse()
    assert same_structure(original, renamed)


def test_mixer_inlets_can_swap_or_have_gaps_but_occupancy_counts():
    original = mixer_splitter_loop(0.2)
    swapped = deepcopy(original)
    swapped["streams"][0]["to"]["port"] = "in3"
    swapped["streams"][2]["to"]["port"] = "in1"
    assert not validate(swapped)
    assert same_structure(original, swapped)

    swapped["units"].append({"id": "Extra", "type": "feed"})
    swapped["streams"].append(s("ExtraFeed", "Extra", "out", "M", "in2",
                                original["streams"][0]["state"]))
    assert not validate(swapped)
    assert not same_structure(original, swapped)
    swapped["streams"][-1]["to"]["port"] = "in1"
    assert "port_used_twice" in {issue["code"] for issue in validate(swapped)}
    with pytest.raises(ValueError, match="invalid_document"):
        same_structure(original, swapped)


def test_splitter_outlet_exchange_is_a_batch_duplicate():
    original = mixer_splitter_loop(0.2)
    proposal = {"rule": "reconnect", "target": "S3", "arguments": {"other": "S4"}}
    report = generate_changes(original, [proposal], parent="base")
    assert report["candidates"] == []
    assert report["skipped"] == [{"index": 0, "error": "duplicate_structure"}]


def test_symmetric_mixers_match_inlet_swaps_but_not_different_routing():
    original = mixer_splitter_loop(0.2)
    second = deepcopy(original)
    for unit in second["units"]:
        unit["id"] += "B"
    for stream in second["streams"]:
        stream["id"] += "B"
        stream["from"]["unit"] += "B"
        stream["to"]["unit"] += "B"
    original["units"].extend(second["units"])
    original["streams"].extend(second["streams"])
    crossed = deepcopy(original)
    crossed["streams"][2]["to"]["unit"] = "MB"
    crossed["streams"][6]["to"]["unit"] = "M"
    swapped = deepcopy(crossed)
    for stream in swapped["streams"]:
        if stream["to"]["unit"] in ("M", "MB"):
            stream["to"]["port"] = "in2" if stream["to"]["port"] == "in1" else "in1"
    swapped["streams"].reverse()
    assert not validate(crossed)
    assert not validate(swapped)
    assert same_structure(crossed, swapped)
    # Crossing the source branches between mixers changes what reaches each
    # downstream splitter and makes one recycle loop instead of two.
    assert not same_structure(original, crossed)


def test_ten_equivalent_mixer_inlets_are_fast():
    original = mixer_splitter_loop(0.2)
    for i in range(3, 11):
        original["units"].append({"id": f"Feed{i}", "type": "feed"})
        original["streams"].append(s(f"Extra{i}", f"Feed{i}", "out", "M", f"in{i}",
                                     original["streams"][0]["state"]))
    swapped = deepcopy(original)
    swapped["streams"][2]["to"]["port"] = "in10"
    swapped["streams"][-1]["to"]["port"] = "in2"
    swapped["units"].reverse()
    start = perf_counter()
    assert same_structure(original, swapped)
    assert perf_counter() - start < 1


@pytest.mark.parametrize("kind,inlets,outlets,paired", [
    ("line_manifold", ("in1", "in2"), ("out1", "out2"), False),
    ("multistream_exchanger", ("hot_1", "hot_2"), ("hot_1_out", "hot_2_out"), True),
])
def test_numbered_manifold_ports_and_paired_exchanger_passages(kind, inlets, outlets, paired):
    original = pressure_case("valve", VALVE["specs"])
    original["units"].extend([
        {"id": "X", "type": kind}, {"id": "G", "type": "feed"},
        {"id": "H", "type": "heater"}, {"id": "Q", "type": "product"},
    ])
    original["streams"][1:] = [
        s("A", "E", "out", "X", inlets[0]), s("B", "G", "out", "X", inlets[1]),
        s("C", "X", outlets[0], "P", "in"), s("D", "X", outlets[1], "H", "in"),
        s("F1", "H", "out", "Q", "in"),
    ]
    swapped = deepcopy(original)
    swapped["streams"][1]["to"]["port"], swapped["streams"][2]["to"]["port"] = inlets[::-1]
    assert same_structure(original, swapped) is (not paired)
    swapped["streams"][3]["from"]["port"], swapped["streams"][4]["from"]["port"] = outlets[::-1]
    assert same_structure(original, swapped)


def test_comparison_guard_reports_an_undecided_match(monkeypatch):
    original = mixer_splitter_loop(0.2)
    monkeypatch.setattr("opd_engine.design.changes.MAX_MATCH_ATTEMPTS", 0)
    with pytest.raises(StructureComparisonLimit):
        same_structure(original, original)
    report = generate_changes(original, [
        {"rule": "reconnect", "target": "S3", "arguments": {"other": "S4"}},
    ], parent="base")
    assert report["candidates"] == []
    assert report["skipped"] == [{"index": 0, "error": "structure_comparison_limit"}]


def test_symmetric_port_graphs_have_exactly_distinct_encodings():
    def ring(cold_step):
        graph = pressure_case("valve", VALVE["specs"])
        graph["units"] = [{"id": f"H{i}", "type": "heat_exchanger"} for i in range(6)]
        graph["streams"] = [
            s(f"{side}{i}", f"H{i}", f"{side}_out", f"H{(i + step) % 6}", f"{side}_in")
            for i in range(6) for side, step in (("hot", 1), ("cold", cold_step))
        ]
        return graph

    # Every unit has the same four port roles and identically colored neighbours
    # at each refinement step. Cold links form triangles in one and pairs in the other.
    assert not same_structure(ring(2), ring(3))


def test_batch_skips_duplicates_and_reports_limit():
    original = pressure_case("valve", VALVE["specs"], pressure=300000)
    insert = {"rule": "insert", "target": "in", "arguments": HEATER}
    duplicate = {**insert, "arguments": {**HEATER, "specs": {"temperature": q(340, "K")}}}
    replace = {"rule": "replace", "target": "E", "arguments": EXPANDER}
    proposals = [insert, duplicate, {**insert, "target": "missing"}, replace, insert]
    result = generate_changes(original, proposals, parent="base", limit=2)
    assert [c["change"]["rule"] for c in result["candidates"]] == ["insert", "replace"]
    assert result["skipped"] == [{"index": 1, "error": "duplicate_structure"},
                                 {"index": 2, "error": "unknown_target"}]
    assert result["limit_reached"] and result["unprocessed"] == 1
    exact = generate_changes(original, proposals[:-1], parent="base", limit=2)
    assert exact["limit_reached"] and exact["unprocessed"] == 0
    assert not generate_changes(original, proposals[:-1], parent="base")["limit_reached"]
    assert generate_changes(original, proposals, parent="base", limit=MAX_CANDIDATES + 1) == {
        "error": "invalid_limit"}
