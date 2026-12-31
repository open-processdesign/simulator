"""D1081 aqueous volatility warnings through the browser's solve entry point."""

import json

import pytest

from opd_engine.runtime import simulate_json

from test_coursework_b import load_case, rate
from test_multiphase import separation


WARNING = "dilute_aqueous_volatility"


def solve(doc):
    answer = json.loads(simulate_json(json.dumps(doc)))
    assert answer["converged"], answer["issues"]
    warnings = [issue for issue in answer["issues"] if issue["code"] == WARNING]
    return answer["document"]["results"]["streams"], warnings


@pytest.mark.parametrize(("stages", "recovery"), [(7, 0.523148), (8, 0.524699)])
def test_published_absorber_warns_without_changing_saved_rating(stages, recovery):
    streams, warnings = solve(load_case(f"b04-absorber-{stages}"))
    assert 1 - rate(streams["vapor"], "acetone") / rate(streams["gas"], "acetone") == pytest.approx(recovery, abs=1e-6)
    warning, = warnings
    assert warning["severity"] == "warning"
    assert warning["target"] == {"kind": "stream", "id": "liquid"}
    assert warning["params"] == {"i": "Acetone", "j": "Water", "method": "NRTL",
                                 "henry_method": "NRTL", "factor": pytest.approx(2.57, abs=0.02)}


@pytest.mark.parametrize("change", ["henry", "hot", "custom", "local_henry"])
def test_absorber_warning_respects_the_screen_limits_and_overrides(change):
    doc = load_case("b04-absorber-7")
    if change == "henry":
        doc["thermo"]["henry_components"].append("acetone")
    elif change == "hot":
        for stream in doc["streams"][:2]:
            stream["state"]["temperature"]["value"] = 310
        doc["units"][2]["specs"]["temperature"]["value"] = 310
    elif change == "custom":
        doc["thermo"]["binary_parameters"] = [
            {"i": "acetone", "j": "water", "name": "nrtl_a", "value": 0.0, "source": "database"},
        ]
    else:
        doc["units"][2]["thermo"] = {"package": "NRTL", "henry_components": ["nitrogen", "acetone"]}
    _, warnings = solve(doc)
    assert warnings == []


@pytest.mark.parametrize("package", ["NRTL", "WILSON", "UNIQUAC"])
def test_tabulated_triethylamine_warning_with_supported_henry_method(package):
    doc = separation("three_phase_flash", package, {"water": 0.9999, "amine": 0.0001},
                     temperature=298.15, pressure=101325)
    doc["components"].append({"id": "amine", "cas": "121-44-8", "name": "Triethylamine"})
    doc["units"][1]["type"] = "flash"
    doc["units"].pop()
    doc["streams"].pop()
    doc["streams"][-1]["from"]["port"] = "liquid"
    _, warnings = solve(doc)
    warning, = warnings
    assert warning["params"]["method"] == package
    assert warning["params"]["i"] == "Triethylamine"
    assert warning["params"]["factor"] > 1e6
    assert warning["params"]["henry_method"] == ("NRTL" if package == "UNIQUAC" else package)
