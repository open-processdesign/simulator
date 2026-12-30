"""Selected-unit equivalence and boundary checks (T1575, D1060)."""

import copy
import json

import pytest

from opd_engine.adapters import reference
from opd_engine.runtime import selected_json
from test_reference_adapter import ENGINE, ROOT, bt_feed, feed_doc, q


# Declared in D1060 before any replay. A zero reference must match exactly.
RELATIVE = 1e-6
TEMPERATURE_K = 1e-4


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8"))


def pipe(id_, source, target, outlet="out", inlet="in"):
    return {"id": id_, "from": {"unit": source, "port": outlet}, "to": {"unit": target, "port": inlet}}


def full(doc):
    answer = ENGINE.simulate(doc)
    assert answer.converged, answer.issues
    return answer


def boundary(answer, doc, uid):
    streams = answer.document["results"]["streams"]
    return {s["id"]: {**streams[s["id"]], **answer.inlet_details.get(s["id"], {})}
            for s in doc["streams"] if s["to"]["unit"] == uid and s["id"] in streams}


def equal_quantities(actual, expected, differences):
    for key, qref in expected.items():
        if not isinstance(qref, dict) or not {"value", "unit"} <= qref.keys():
            continue
        found = actual[key]
        ref_value, unit = qref["value"], qref["unit"]
        assert found["unit"] == unit
        delta = abs(found["value"] - ref_value)
        if unit == "K":
            differences["K"] = max(delta, differences["K"])
            assert delta <= TEMPERATURE_K, (key, found, qref)
        else:
            relative = delta / abs(ref_value) if ref_value else delta
            differences["relative"] = max(relative, differences["relative"])
            assert relative <= (RELATIVE if ref_value else 0), (key, found, qref)


def compare(doc, uid, baseline, prior=None):
    prior = prior or baseline
    result = ENGINE.simulate_scope(doc, [uid], prior.document, prior.inlet_details)
    assert result.converged, result.issues
    assert result.executed == (uid,)
    actual, expected = result.document["results"], baseline.document["results"]
    outlets = [s["id"] for s in doc["streams"] if s["from"]["unit"] == uid]
    assert set(actual["streams"]) == set(outlets)
    assert set(actual["units"]) <= {uid}
    assert set(actual.get("traces", {})) <= {uid}
    assert set(result.traces) <= {f"stream/{sid}" for sid in outlets}
    assert "balance" not in actual and "study" not in actual
    differences = {"K": 0, "relative": 0}
    for sid in outlets:
        equal_quantities(actual["streams"][sid], expected["streams"][sid], differences)
        for key in ("mole_fractions", "solids"):
            assert actual["streams"][sid].get(key) == expected["streams"][sid].get(key)
    equal_quantities(actual["units"].get(uid, {}), expected["units"].get(uid, {}), differences)
    print(uid, differences, [
        (sid, *(actual["streams"][sid][key]["value"] for key in ("temperature", "pressure", "molar_flow")))
        for sid in outlets
    ], {k: v["value"] for k, v in actual["units"].get(uid, {}).items() if v["unit"] == "W"})
    return result


@pytest.mark.parametrize(("name", "uids"), [
    ("benzene-toluene-column", ("P-1", "H-1", "T-1")),
    ("dme-unit-200-validation", ("V-1", "R-101")),
    ("flash-drum", ("F-101",)),
    ("toluene-cooler-shell-and-tube", ("E-101",)),
])
def test_example_equivalence_and_repeat_full_solve(name, uids):
    doc = example(name)
    baseline = full(doc)
    for uid in uids:
        compare(doc, uid, baseline)
    old = dict(baseline.document["results"])
    new = dict(full(doc).document["results"])
    old.pop("timestamp")
    new.pop("timestamp")
    assert new == old


def pump_heater():
    return feed_doc(
        [{"id": "FEED", "type": "feed"},
         {"id": "PUMP", "type": "pump", "specs": {"pressure": q(150000, "Pa")}},
         {"id": "HEAT", "type": "heater", "specs": {"duty": q(100000, "W")}},
         {"id": "END", "type": "product"}],
        [bt_feed("S1", "PUMP", T=300), pipe("S2", "PUMP", "HEAT"), pipe("S3", "HEAT", "END")],
    )


def test_v02_executes_only_the_heater(monkeypatch):
    doc = pump_heater()
    original = full(doc)
    doc["units"][2]["specs"]["duty"] = q(200000, "W")
    expected = full(doc)
    assert boundary(original, doc, "HEAT") == boundary(expected, doc, "HEAT")
    calls = []
    calculate = reference.calculate_unit

    def watched(unit, *args):
        calls.append(unit.id)
        return calculate(unit, *args)

    monkeypatch.setattr(reference, "calculate_unit", watched)
    preview = ENGINE.simulate_scope(doc, ["HEAT"], original.document, original.inlet_details, preview=True)
    assert not preview.issues and "results" not in preview.document
    assert not calls
    actual = compare(doc, "HEAT", expected, original).document["results"]
    assert calls == ["HEAT"]
    assert set(actual["traces"]) == {"HEAT"}
    assert actual["units"]["HEAT"]["duty"]["value"] == pytest.approx(200000, abs=1)


def test_stale_and_recycle_refuse_before_calculation(monkeypatch):
    monkeypatch.setattr(reference, "calculate_unit", lambda *_: pytest.fail("entered unit solver"))
    doc = pump_heater()
    error, = ENGINE.simulate_scope(doc, ["HEAT"], {}).issues
    assert error.code == "scope.stale"
    assert error.params == {"stream": "S2", "source": "PUMP"}
    for name, uid in [("hda-recycle-loop", "H-1"), ("hda-benzene-plant-template", "T-101")]:
        error, = ENGINE.simulate_scope(example(name), [uid], {}).issues
        assert error.code == "scope.loop"
        assert uid in error.params["cause"]
    for uid in ("FEED", "END", "UNKNOWN"):
        assert ENGINE.simulate_scope(doc, [uid], {}).issues[0].code == "scope.selection"


def test_unrelated_incomplete_branch_and_engine_protocol():
    doc = pump_heater()
    baseline = full(doc)
    doc["units"] += [{"id": "F2", "type": "feed"}, {"id": "H2", "type": "heater"}]
    doc["streams"] += [pipe("S4", "F2", "H2")]
    assert not ENGINE.simulate(doc).converged
    request = {"unit_ids": ["HEAT"], "prior": baseline.document, "inlet_details": baseline.inlet_details}
    reply = json.loads(selected_json(json.dumps(doc), json.dumps(request)))
    assert reply["executed"] == ["HEAT"] and reply["converged"]
    assert reply["document"]["results"]["streams"]["S3"] == baseline.document["results"]["streams"]["S3"]


def test_own_method_and_solid_inlet():
    doc = pump_heater()
    doc["units"][2]["thermo"] = {"package": "SRK"}
    doc["streams"][0]["state"]["solids"] = {"sand": {"mass_flow": 2, "specific_heat": 750}}
    result = compare(doc, "HEAT", full(doc)).document["results"]
    assert result["streams"]["S3"]["solids"]["sand"]["mass_flow"] == 2
    assert any("method" in key for key in result["units"]["HEAT"])


def test_mixer_with_two_feed_states_and_two_liquids():
    doc = example("butanol-water-decanter")
    mixer = next(u for u in doc["units"] if u["id"] == "M-1")
    decanter = next(u for u in doc["units"] if u["id"] == "D-1")
    doc["units"] = [doc["units"][0], {"id": "SECOND", "type": "feed"}, mixer, decanter,
                    {"id": "L1", "type": "product"}, {"id": "L2", "type": "product"}]
    feed, mixed, light, heavy = doc["streams"][:4]
    second = copy.deepcopy(feed)
    second["id"] = "S0"
    second["from"]["unit"] = "SECOND"
    second["to"]["port"] = "in2"
    light["to"] = {"unit": "L1", "port": "in"}
    heavy["to"] = {"unit": "L2", "port": "in"}
    doc["streams"] = [feed, second, mixed, light, heavy]
    baseline = full(doc)
    compare(doc, "M-1", baseline)
    result = compare(doc, "D-1", baseline).document["results"]
    assert all(result["streams"][sid]["molar_flow"]["value"] > 0 for sid in ("S3", "S4"))


@pytest.mark.parametrize("kind", ["sets", "adjust", "formulas", "optimize", "energy_link", "controller", "design_spec"])
def test_coupled_specifications_refuse(kind):
    doc = pump_heater()
    u = {"kind": "unit", "id": "HEAT", "field": "duty"}
    s = {"kind": "stream", "id": "S3", "field": "temperature"}
    studies = {
        "sets": [{"source": u, "destination": u}],
        "adjust": [{"variable": u, "observe": s, "target": q(320, "K"), "lower": 1, "upper": 200000}],
        "formulas": [{"id": "Heat-duty", "expression": "1", "destination": u}],
        "optimize": {"goal": "minimize", "objective": s, "variables": [{"variable": u, "lower": 1, "upper": 200000}]},
    }
    if kind in {"energy_link", "controller", "design_spec"}:
        doc["units"][1]["options"] = {kind: "HEAT"}
    else:
        doc["study"] = {kind: studies[kind]}
    error, = ENGINE.simulate_scope(doc, ["HEAT"], {}).issues
    reason = {"sets": "controller", "adjust": "design", "formulas": "formula",
              "optimize": "optimise", "energy_link": "energy", "controller": "controller",
              "design_spec": "design"}
    assert error.code == "scope." + reason[kind]
    assert error.params["cause"]


def test_intermediate_unit_inside_design_spec_feedback():
    doc = pump_heater()
    doc["units"][-1] = {"id": "END", "type": "heater", "specs": {"temperature": q(330, "K")}}
    doc["units"].append({"id": "PRODUCT", "type": "product"})
    doc["streams"].append(pipe("S4", "END", "PRODUCT"))
    doc["study"] = {"adjust": [{
        "variable": {"kind": "unit", "id": "PUMP", "field": "pressure"},
        "observe": {"kind": "unit", "id": "END", "field": "duty"},
        "target": q(400000, "W"), "lower": 101325, "upper": 250000,
    }]}
    error, = ENGINE.simulate_scope(doc, ["HEAT"], {}).issues
    assert error.code == "scope.design"
    assert error.params["cause"] == "PUMP / END"


def test_example_splitter():
    doc = example("hda-recycle-loop")
    uid = "SP-1"
    recycle = next(s for s in doc["streams"] if s["from"] == {"unit": uid, "port": "out2"})
    recycle["to"] = {"unit": "VENT", "port": "in"}
    doc["units"] = [u for u in doc["units"] if u["id"] != "C-1"] + [{"id": "VENT", "type": "product"}]
    doc["streams"] = [s for s in doc["streams"] if s["from"]["unit"] != "C-1"]
    compare(doc, uid, full(doc))


def test_pitzer_unit_uses_the_full_solver_boundary():
    doc = example("salt-works-recycle")
    recycle = next(s for s in doc["streams"] if s["from"]["unit"] == "SP-1" and s["to"]["unit"] == "M-1")
    recycle["to"] = {"unit": "RECYCLE-OUT", "port": "in"}
    doc["units"].append({"id": "RECYCLE-OUT", "type": "product"})
    compare(doc, "SP-1", full(doc))


def test_zero_flow_outlet_and_computed_inlet():
    doc = pump_heater()
    doc["units"][2] = {"id": "HEAT", "type": "splitter", "specs": {"split_out1": q(1, "1")}}
    doc["units"] += [{"id": "MIX", "type": "mixer"}, {"id": "PRODUCT", "type": "product"}]
    doc["streams"][2]["from"]["port"] = "out1"
    doc["streams"] += [pipe("S4", "HEAT", "MIX", "out2", "in1"), pipe("S5", "MIX", "PRODUCT")]
    baseline = full(doc)
    assert baseline.document["results"]["streams"]["S4"]["molar_flow"]["value"] == 0
    compare(doc, "HEAT", baseline)
    compare(doc, "MIX", baseline)
