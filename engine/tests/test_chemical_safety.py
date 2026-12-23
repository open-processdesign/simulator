"""Record checks using synthetic SDS, GHS and compatibility evidence."""

import json

import pytest

from opd_engine.chemical_safety import compatibility, ghs, sds_links


def _doc():
    return {
        "components": [
            {"id": "a", "cas": "107-07-3"},  # CAS check-digit documentation example.
            {"id": "b", "cas": "71-43-2"},  # Benzene/toluene flowsheet example.
            {"id": "c", "cas": "108-88-3"},
            {"id": "d"},
        ],
        "units": [{"id": "vessel"}],
        "streams": [
            {"id": "feed", "to": {"unit": "vessel"},
             "state": {"mole_fractions": {"a": 0.4, "b": 0.6, "d": 0}}},
            {"id": "out", "from": {"unit": "vessel"}},
        ],
    }


def _sheet(**changes):
    return {"cas": "107-07-3", "supplier": "Example supplier", "product_name": "Example product",
            "language": "en", "jurisdiction": "Example A", "revision_date": "2024-02-29",
            "version": "2", "url": "https://example.invalid/sds/2.pdf", **changes}


def _sds_request(*rows, **changes):
    return {"records": list(rows), "as_of": "2024-03-01", "max_age_days": 1, **changes}


def _label(**changes):
    return {"cas": "107-07-3", "jurisdiction": "Example A", "hazard_class": "Fixture class",
            "category": "2", "h_code": "H310 + H300", "pictogram": "GHS06", "signal_word": "Danger",
            "source": "Synthetic test fixture", "date": "2024-02-29", **changes}


def _pair(**changes):
    return {"kind": "component", "pair": ["b", "a"], "result": "caution",
            "hazard_text": "Synthetic test fixture",
            "evidence": {"source": "Synthetic test fixture", "date": "2024-02-29"},
            "review": {"name": "Example reviewer", "date": "2024-03-01", "status": "reviewed"},
            **changes}


def _assert_invalid(result, path):
    json.dumps(result, allow_nan=False)
    assert result["ok"] is False
    issue, = result["issues"]
    assert issue["code"] == "invalid_option"
    assert issue["params"]["option"] == path


def test_sds_matches_cas_and_sorts_revisions_and_checks_age():
    # March 1 is one day after February 29 and two after February 28 in 2024.
    original = _sheet(revision_date="2024-02-28", version="1", url=None, file_name="original.pdf")
    newest = _sheet()
    other_language = _sheet(language="tr")
    result = sds_links(_doc(), _sds_request(original, newest, other_language))
    assert result["ok"]
    json.dumps(result, allow_nan=False)
    a, b, c, d = result["components"]
    assert a["cas"] == "107-07-3"
    assert a["newest_revision"] == "2024-02-29"
    assert [sheet["age_days"] for sheet in a["sheets"]] == [1, 1, 2]
    assert [sheet["version"] for sheet in a["old_sheets"]] == ["1"]
    assert a["old_sheets"][0]["file_name"] == "original.pdf"
    assert b["newest_revision"] is None
    assert c["sheets"] == []
    assert d["cas"] is None
    assert result["missing_components"] == ["b", "c", "d"]


@pytest.mark.parametrize("valid,invalid", [("107-07-3", "107-07-4"), ("71-43-2", "71-43-3"),
                                           ("108-88-3", "108-88-4")])
def test_cas_check_digits(valid, invalid):
    # 107-07: 7 + 0*2 + 7*3 + 0*4 + 1*5 = 33, so the last digit is 3.
    # 71-43: 3 + 4*2 + 1*3 + 7*4 = 42.
    # 108-88: 8 + 8*2 + 8*3 + 0*4 + 1*5 = 53.
    assert sds_links(_doc(), _sds_request(_sheet(cas=valid)))["ok"]
    _assert_invalid(sds_links(_doc(), _sds_request(_sheet(cas=invalid))), "records[0].cas")


@pytest.mark.parametrize("changes,path", [
    ({"url": "http://example.invalid/sheet.pdf"}, "records[0].url"),
    ({"url": "https://[bad"}, "records[0].url"),
    ({"url": "https://[::1]suffix/a"}, "records[0].url"),
    ({"url": "https://example.invalid:99999/a"}, "records[0].url"),
    ({"url": "https://user@example.invalid/sheet.pdf"}, "records[0].url"),
    ({"url": "https://example.invalid/a\n.pdf"}, "records[0].url"),
    ({"url": None, "file_name": "../sheet.pdf"}, "records[0].file_name"),
    ({"file_name": "sheet.pdf"}, "records[0].url or file_name"),
    ({"revision_date": "2023-02-29"}, "records[0].revision_date"),
    ({"revision_date": "20240301"}, "records[0].revision_date"),
    ({"revision_date": "2024-03-02"}, "records[0].revision_date"),
])
def test_sds_rejects_invalid_links_and_dates(changes, path):
    _assert_invalid(sds_links(_doc(), _sds_request(_sheet(**changes))), path)


def test_sds_rejects_duplicate_revision_and_invalid_age():
    _assert_invalid(sds_links(_doc(), _sds_request(_sheet(), _sheet(url="https://example.invalid/copy"))),
                    "records[1] (duplicate revision)")
    for age in (True, -1, 1.5, float("inf")):
        _assert_invalid(sds_links(_doc(), _sds_request(max_age_days=age)), "max_age_days")


def test_ghs_disagreement_and_missing_stay_separate():
    rows = [_label(), _label(jurisdiction="Example B", category="3"),
            _label(hazard_class="Second fixture class", h_code="H420", pictogram=None, signal_word=None),
            _label(cas="71-43-2", h_code="H402", pictogram="GHS09")]
    result = ghs(_doc(), {"records": rows})
    assert result["ok"]
    json.dumps(result, allow_nan=False)
    assert result["jurisdictions"] == ["Example A", "Example B"]
    a, b, _, _ = result["components"]
    assert a["by_jurisdiction"]["Example A"][0]["h_code"] == "H300+H310"
    assert a["by_jurisdiction"]["Example B"][0]["category"] == "3"
    assert b["by_jurisdiction"]["Example B"] == []
    assert b["missing_jurisdictions"] == ["Example B"]
    assert result["missing_components"] == ["c", "d"]
    assert [(item["component"], item["hazard_class"], item["kind"]) for item in result["disagreements"]] == [
        ("a", "Fixture class", "classification"), ("a", "Second fixture class", "coverage"),
    ]


def test_ghs_equal_label_elements_with_different_sources_and_code_order():
    result = ghs(_doc(), {"records": [
        _label(h_code="H300 + H310 + H330"),
        _label(jurisdiction="Example B", h_code="H330+H300+H310", source="Another synthetic fixture",
               date="2025-01-01", signal_word="danger"),
    ]})
    assert result["ok"]
    assert result["disagreements"] == []
    result = ghs(_doc(), {"records": [
        _label(), _label(jurisdiction="Example B", h_code="H300"),
        _label(jurisdiction="Example B", h_code="H310"),
    ]})
    assert result["ok"]
    assert result["disagreements"] == []
    assert ghs(_doc(), {"records": [_label(h_code="H360Fd")]})["ok"]


@pytest.mark.parametrize("changes,path", [
    ({"h_code": "H299"}, "h_code"),
    ({"h_code": "H300+H315"}, "h_code"),
    ({"h_code": "H300+H300"}, "h_code"),
    ({"h_code": "H350x"}, "h_code"),
    ({"pictogram": "GHS10"}, "pictogram"),
    ({"pictogram": []}, "pictogram"),
    ({"signal_word": "Alert"}, "signal_word"),
    ({"source": ""}, "source"),
    ({"date": "2024-02-30"}, "date"),
])
def test_ghs_rejects_unlisted_codes_and_bad_provenance(changes, path):
    _assert_invalid(ghs(_doc(), {"records": [_label(**changes)]}), f"records[0].{path}")


def test_compatibility_counts_pairs_and_keeps_unreviewed_evidence_visible():
    result = compatibility(_doc(), {"records": [
        _pair(), _pair(pair=["a", "d"], result="no reaction expected", review={"status": "unreviewed"}),
    ]})
    assert result["ok"]
    json.dumps(result, allow_nan=False)
    matrix = result["matrix"]
    # Four components give 3 + 2 + 1 = 6 unique pairs (12 off-diagonal cells).
    assert sum(cell is not None for row in matrix.values() for cell in row.values()) == 12
    assert sum(cell is not None and cell["status"] == "not assessed"
               for row in matrix.values() for cell in row.values()) == 8
    for left in matrix:
        assert matrix[left][left] is None
        for right in matrix:
            assert matrix[left][right] == matrix[right][left]
    assert matrix["a"]["c"]["result"] is None
    assert matrix["a"]["b"]["result"] == "caution"
    cell = matrix["a"]["d"]
    assert cell["status"] == "unreviewed"
    assert cell["unreviewed_count"] == 1
    assert cell["records"][0]["result"] == "no reaction expected"
    assert cell["result"] is None


def test_compatibility_conflict_between_group_and_component_evidence():
    records = [_pair(), _pair(kind="group", pair=["X", "X"], result="incompatible",
                              review={"status": "unreviewed"})]
    result = compatibility(_doc(), {"records": records, "groups": {"a": ["X"], "b": ["X"]}})
    assert result["ok"]
    cell = result["matrix"]["a"]["b"]
    assert cell["status"] == "conflicting"
    assert cell["result"] is None
    assert len(cell["records"]) == 2
    assert result["findings"] == [{"pair": ["a", "b"], "results": ["caution", "incompatible"]}]


def test_compatibility_uses_entered_and_solved_compositions_and_reports_missing():
    doc = _doc()
    feed = {"kind": "stream", "id": "feed"}
    unit = {"kind": "unit", "id": "vessel"}
    assert compatibility(doc, {"scope": feed})["components"] == ["a", "b"]
    result = compatibility(doc, {"scope": unit})
    assert result["components"] == ["a", "b"]
    assert result["missing_composition"] == ["out"]
    doc["results"] = {"converged": False, "streams": {"out": {"mole_fractions": {"c": 1}}}}
    assert compatibility(doc, {"scope": unit})["missing_composition"] == ["out"]
    doc["results"]["converged"] = True
    doc["results"]["streams"]["feed"] = {"mole_fractions": {"b": 1}}
    result = compatibility(doc, {"scope": unit})
    assert result["components"] == ["b", "c"]
    assert result["missing_composition"] == []
    assert compatibility(doc, {"scope": feed})["components"] == ["b"]


@pytest.mark.parametrize("changes,path", [
    ({"kind": []}, "kind"),
    ({"pair": ["a", "absent"]}, "pair"),
    ({"result": "unknown"}, "result"),
    ({"evidence": {}}, "evidence.source"),
    ({"review": {"status": "reviewed"}}, "review.name"),
    ({"review": {"name": "Example reviewer", "status": "reviewed", "date": "2024-02-28"}}, "review.date"),
])
def test_compatibility_rejects_invalid_evidence(changes, path):
    _assert_invalid(compatibility(_doc(), {"records": [_pair(**changes)]}), f"records[0].{path}")


def test_compatibility_rejects_invalid_scope_and_composition():
    _assert_invalid(compatibility(_doc(), {"scope": {"kind": "unit", "id": "missing"}}), "scope.id")
    doc = _doc()
    doc["streams"][0]["state"]["mole_fractions"]["a"] = float("nan")
    _assert_invalid(compatibility(doc, {"scope": {"kind": "stream", "id": "feed"}}),
                    "streams.feed.mole_fractions")


@pytest.mark.parametrize("function", [sds_links, ghs, compatibility])
def test_malformed_arguments_return_json_issues(function):
    _assert_invalid(function([], {}), "doc")
    _assert_invalid(function(_doc(), None), "request")


def test_no_sds_classifications_or_compatibility_records_are_bundled():
    # Every shipped chemical row would require an opened source, URL and date.
    doc = _doc()
    assert sds_links(doc, _sds_request())["missing_components"] == ["a", "b", "c", "d"]
    assert ghs(doc, {})["missing_components"] == ["a", "b", "c", "d"]
    assert all(cell is None or cell["status"] == "not assessed"
               for row in compatibility(doc, {})["matrix"].values() for cell in row.values())
