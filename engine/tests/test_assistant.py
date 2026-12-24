import json
from copy import deepcopy

import pytest

from opd_engine import runtime
from opd_engine.assistant import explain


def test_real_flash_evidence():
    pytest.importorskip("thermo")
    from test_reference_adapter import FLASH_DRUM

    run = runtime.simulate(deepcopy(FLASH_DRUM))
    unit = json.loads(runtime.explain_json(json.dumps(run)))["units"]["F-101"]
    trace = run["document"]["results"]["traces"]["F-101"]
    assert unit["steps"] == trace["steps"]
    assert unit["references"] == trace["references"]
    finding = next(f for f in unit["findings"] if f["quantity"] == "vapor_fraction" and unit["steps"][f["step"]]["key"] == "flash.rachford_rice")
    assert finding["key"] == "two_phase"


@pytest.mark.parametrize("q,key", [(-1, "heat_removed"), (0, "zero_duty"), (2, "heat_added")])
def test_energy_and_missing_trace(q, key):
    step = {"key": "common.energy_balance", "values": {"duty": {"value": q, "unit": "W"}}}
    results = {"units": {"B": {}}, "traces": {"A": {"steps": [step]}}}
    run = {"converged": True, "document": {"results": results}, "issues": []}
    units = explain(run)["units"]
    assert units["B"]["status"] == "no_trace"
    assert units["A"]["findings"] == [{"key": key, "step": 0, "quantity": "duty"}]
    units["A"]["steps"].clear()
    assert results["traces"]["A"]["steps"] == [step]


def test_failed_run_ignores_saved_results_and_preserves_targets():
    issue = {"code": "missing_spec", "target": {"kind": "unit", "id": "F"}}
    run = {"converged": False, "document": {"results": {"units": {"old": {}}}},
           "issues": [issue, {"code": "future"}]}
    report = explain(run)
    assert report["units"] == {}
    assert report["diagnostics"][0] == {"issue": issue, "checks": ["supply_required_spec"]}
    assert report["diagnostics"][1]["checks"] == []


def test_the_end_with_the_smaller_approach():
    values = {"approach_hot_end": {"value": 56.1, "unit": "K"}, "approach_cold_end": {"value": 21.5, "unit": "K"}}
    run = {"converged": True, "issues": [], "document": {"results": {"traces": {"E": {"steps": [{"key": "exchanger.lmtd_counter_current", "values": values}]}}}}}
    assert explain(run)["units"]["E"]["findings"] == [{"key": "closest_at_cold_end", "step": 0, "quantity": "approach_cold_end"}]


def test_every_code_check_and_finding_has_a_text():
    import re
    from pathlib import Path

    from opd_engine import assistant

    root = Path(__file__).resolve().parents[2]
    findings = set(re.findall(r'"(heat_\w+|zero_duty|invalid_fraction|liquid|vapor|two_phase)"', Path(assistant.__file__).read_text(encoding="utf-8")))
    findings |= {"closest_at_hot_end", "closest_at_cold_end"}
    checks = {c for found in assistant._CHECKS.values() for c in found}
    for language in ("en", "tr"):
        texts = json.loads((root / "web" / "locales" / f"{language}.json").read_text(encoding="utf-8"))
        assert set(texts["assistant"]["checks"]) == checks
        assert set(texts["assistant"]["findings"]) == findings
        assert set(assistant._CHECKS) <= set(texts["issues"])
