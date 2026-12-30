"""V02/V04. Software parity only. Same SI results within 1e-9 relative
or 1e-8 absolute, duty within 1 W of the specification (D1053)."""
import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")
from opd_engine import runtime
from opd_engine.adapters import reference


def line():
    path = Path(__file__).parents[2] / "examples/benzene-toluene-column.opd.json"
    doc = json.loads(path.read_text(encoding="utf8"))
    doc["units"] = doc["units"][:3] + [{"id": "T-1", "type": "product"}]
    doc["streams"] = doc["streams"][:3]
    doc["units"][2]["specs"] = {"duty": {"value": 100000, "unit": "W"}}
    return doc


def selected(doc, prior, unit="H-1"):
    return json.loads(runtime.selected_json(json.dumps(doc), json.dumps({"unit_ids": [unit], "prior": prior})))


def test_only_heater_executes_and_matches_full(monkeypatch):
    doc = line()
    prior = runtime.simulate(doc)["document"]
    doc["units"][2]["specs"]["duty"]["value"] = 200000
    full = runtime.simulate(doc)["document"]["results"]
    called = []
    calculate = reference.calculate_unit

    def record(u, *args):
        called.append(u.id)
        return calculate(u, *args)

    monkeypatch.setattr(reference, "calculate_unit", record)
    reply = selected(doc, prior)
    assert called == reply["executed"] == ["H-1"]
    result = reply["document"]["results"]
    assert set(result["traces"]) == {"H-1"}
    assert "balance" not in result
    assert set(result["units"]) == {"H-1"} and set(result["streams"]) == {"S3"}
    assert result["units"]["H-1"]["duty"]["value"] == pytest.approx(200000, abs=1)
    for key, uid in (("units", "H-1"), ("streams", "S3")):
        actual = result[key][uid]
        assert actual.keys() == full[key][uid].keys()
        for name, expected in full[key][uid].items():
            if "unit" in expected:
                assert actual[name]["unit"] == expected["unit"]
                assert actual[name]["value"] == pytest.approx(expected["value"], rel=1e-9, abs=1e-8)
            else:
                assert actual[name] == pytest.approx(expected, rel=1e-9, abs=1e-8)


def test_stale_boundary_and_loop_never_execute(monkeypatch):
    doc = line()
    prior = runtime.simulate(doc)["document"]
    monkeypatch.setattr(reference, "calculate_unit", lambda *args: pytest.fail("unexpected calculation"))
    changed = copy.deepcopy(doc)
    changed["units"][1]["specs"]["pressure"]["value"] += 5000
    issue, = selected(changed, prior)["issues"]
    assert issue["code"] == "scope.stale"
    assert issue["params"] == {"stream": "S2", "source": "P-1"}
    preview = json.loads(runtime.selected_json(json.dumps(doc), json.dumps({"unit_ids": ["P-1"], "preview": True})))
    assert not preview["issues"] and not preview["executed"]
    loop = json.loads((Path(__file__).parents[2] / "examples/hda-recycle-loop.opd.json").read_text())
    heater = next(u["id"] for u in loop["units"] if u["type"] == "heater")
    assert selected(loop, prior, heater)["issues"][0]["code"] == "scope.loop"
