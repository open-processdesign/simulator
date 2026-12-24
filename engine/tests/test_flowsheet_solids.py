import copy
import json
from dataclasses import asdict

import jsonschema
import pytest

from opd_engine.models import load

from test_dwsim_adapter import engine as dwsim_engine
from test_reference_adapter import ENGINE, ROOT, bt_feed, feed_doc, q, run


SCHEMA = json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))


def stream(sid, src, dst, outlet="out", inlet="in"):
    return {"id": sid, "from": {"unit": src, "port": outlet}, "to": {"unit": dst, "port": inlet}}


def chain(kind, specs, temperature=300):
    return feed_doc(
        [{"id": "FEED", "type": "feed"}, {"id": "U", "type": kind, "specs": specs},
         {"id": "P", "type": "product"}],
        [bt_feed("S1", "U", T=temperature, P=200000), stream("S2", "U", "P")],
    )


def mass(result, sid, cid):
    return result["streams"][sid].get("solids", {}).get(cid, {}).get("mass_flow", 0)


def test_mixer_splitter_pump_filter():
    case = chain("mixer", {})
    case["units"] += [{"id": "F2", "type": "feed"},
                      {"id": "S", "type": "splitter", "specs": {"split_out1": q(0.25, "1")}},
                      {"id": "PUMP", "type": "pump", "specs": {"pressure": q(250000, "Pa")}},
                      {"id": "FILTER", "type": "filter",
                       "specs": {"solids_recovery": q(0.8, "1"), "cake_liquid_fraction": q(0.1, "1")}},
                      {"id": "L", "type": "product"}, {"id": "C", "type": "product"}]
    second = bt_feed("F2S", "U", T=300, P=200000, F=60, feed_id="F2", port="in2")
    case["streams"][0]["state"]["solids"] = {
        "sand": {"mass_flow": 2, "specific_heat": 750, "psd": [{"size": 0.001, "passing": 1}]},
        "clay": {"mass_flow": 1, "specific_heat": 800},
    }
    second["state"]["solids"] = {
        "sand": {"mass_flow": 6, "specific_heat": 750, "psd": [{"size": 0.002, "passing": 1}]},
        "clay": {"mass_flow": 3, "specific_heat": 800},
    }
    case["streams"][1:] = [second, stream("MIX", "U", "S"),
                          stream("PUMPIN", "S", "PUMP", "out1"), stream("REST", "S", "P", "out2"),
                          stream("SLURRY", "PUMP", "FILTER"),
                          stream("FILTRATE", "FILTER", "L", "filtrate"), stream("CAKE", "FILTER", "C", "cake")]
    jsonschema.validate(case, SCHEMA)
    assert load(case).to_dict() == case
    result, solved = run(case)
    # 2 + 6 = 8 sand and 1 + 3 = 4 clay. A quarter goes to the pump, then
    # 80% of its 2 sand and 1 clay goes to cake. Cake receives 10% of 40 mol/s.
    for sid, sand, clay in [("MIX", 8, 4), ("REST", 6, 3), ("PUMPIN", 2, 1), ("SLURRY", 2, 1),
                           ("CAKE", 1.6, 0.8), ("FILTRATE", 0.4, 0.2)]:
        assert mass(result, sid, "sand") == pytest.approx(sand)
        assert mass(result, sid, "clay") == pytest.approx(clay)
    assert result["streams"]["CAKE"]["molar_flow"]["value"] == pytest.approx(4)
    assert result["streams"]["FILTRATE"]["molar_flow"]["value"] == pytest.approx(36)
    assert result["streams"]["MIX"]["solids"]["sand"]["psd"][0]["passing"] == pytest.approx(0.25)
    for uid in ("U", "S", "PUMP", "FILTER"):
        balance = result["balance"]["units"][uid]
        assert balance["mass_error"]["value"] == pytest.approx(0, abs=1e-9)
        assert balance["energy_error"]["value"] == pytest.approx(0, abs=1e-7)
    assert result["balance"]["solid_components"]["sand"]["error"]["value"] == pytest.approx(0)
    jsonschema.validate(solved.document, SCHEMA)
    assert load(solved.document).to_dict() == solved.document
    json.dumps(solved.document, allow_nan=False)


@pytest.mark.parametrize("target", [290, 330])
def test_heater_cooler_duty(target):
    case = chain("heater", {"temperature": q(target, "K")})
    fluid, _ = run(case)
    case["streams"][0]["state"]["solids"] = {"sand": {"mass_flow": 2, "specific_heat": 750}}
    slurry, _ = run(case)
    # At 330 K, 2 kg/s * 750 J/(kg K) * 30 K = 45 kW. At 290 K, -15 kW.
    expected = 45000 if target == 330 else -15000
    assert slurry["units"]["U"]["duty"]["value"] - fluid["units"]["U"]["duty"]["value"] == pytest.approx(expected)
    assert slurry["balance"]["units"]["U"]["energy_error"]["value"] == pytest.approx(0, abs=1e-8)
    case["units"][1]["specs"] = {"duty": slurry["units"]["U"]["duty"]}
    by_duty, _ = run(case)
    assert by_duty["streams"]["S2"]["temperature"]["value"] == pytest.approx(target)


@pytest.mark.parametrize("bad, code", [
    ({"mass_flow": -1}, "invalid_document"),
    ({"mass_flow": 1, "psd": [{"size": 0.002, "passing": 0.4}, {"size": 0.001, "passing": 1}]},
     "invalid_document"),
    ({"mass_flow": 1}, "calculation_failed"),
])
def test_invalid_solid_data(bad, code):
    case = chain("heater", {"temperature": q(320, "K")})
    case["streams"][0]["state"]["solids"] = {"sand": bad}
    result = ENGINE.simulate(case)
    assert not result.converged
    assert any(issue.code == code for issue in result.issues)
    json.dumps([asdict(issue) for issue in result.issues], allow_nan=False)


def test_invalid_filter_specs():
    case = chain("filter", {"solids_recovery": q(1.01, "1"), "cake_liquid_fraction": q(0.1, "kg/s")})
    case["streams"][1]["from"]["port"] = "filtrate"
    case["units"].append({"id": "Cake", "type": "product"})
    case["streams"].append(stream("S3", "U", "Cake", "cake"))
    for engine in (ENGINE, dwsim_engine()[0]):
        result = engine.simulate(case)
        assert not result.converged
        assert {i.code for i in result.issues} == {"out_of_range", "non_si_unit"}


def test_dwsim_filter_maps_liquid_to_a_native_splitter():
    engine, server = dwsim_engine()
    server.vapour_fraction = 0.0
    case = chain("filter", {"solids_recovery": q(0.9, "1"), "cake_liquid_fraction": q(0.2, "1")})
    case["streams"][0]["state"]["solids"] = {"sand": {"mass_flow": 10}}
    case["streams"][1]["from"]["port"] = "filtrate"
    case["units"].append({"id": "Cake", "type": "product"})
    case["streams"].append(stream("S3", "U", "Cake", "cake"))
    result = engine.simulate(case)
    assert result.converged, result.issues
    assert server.tool("dwsim_unitop_add")[0]["type"] == "Splitter"
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {"SR1": 0.2}
    assert server.tool("dwsim_unitop_connect")[1]["product_stream"] == "S3"
    # 90% of 10 kg/s goes to the cake.
    assert mass(result.document["results"], "S3", "sand") == 9
    assert mass(result.document["results"], "S2", "sand") == pytest.approx(1)


def test_column_rejects_solids():
    case = json.loads((ROOT / "examples" / "benzene-toluene-column.opd.json").read_text(encoding="utf-8"))
    feed = next(s for s in case["streams"] if s.get("state"))
    column = next(u["id"] for u in case["units"] if u["type"] == "shortcut_column")
    feed["state"]["solids"] = {"sand": {"mass_flow": 1}}
    result = ENGINE.simulate(case)
    assert not result.converged
    assert any(i.target.id == column and "cannot carry solids" in i.params["detail"] for i in result.issues
               if i.code == "calculation_failed")


def test_recycle_rejects_unsupported_solid_units():
    case = json.loads((ROOT / "examples" / "hda-recycle-loop.opd.json").read_text(encoding="utf-8"))
    feed = next(s for s in case["streams"] if s["to"]["unit"] in {u["id"] for u in case["units"]
                                                                  if u["type"] == "mixer"}
                and s.get("state"))
    feed["state"]["solids"] = {"sand": {"mass_flow": 1}}
    result = ENGINE.simulate(case)
    assert not result.converged
    assert any("recycle receiving solids" in i.params.get("detail", "") for i in result.issues)


@pytest.mark.parametrize("path", sorted((ROOT / "examples").glob("*.opd.json")), ids=lambda p: p.name)
def test_examples_and_zero_solids(path):
    case = json.loads(path.read_text(encoding="utf-8"))
    assert load(case).to_dict() == case
    jsonschema.validate(case, SCHEMA)
    baseline, _ = run(case)
    baseline.pop("timestamp")
    zero = copy.deepcopy(case)
    for s in zero["streams"]:
        if s.get("state"):
            s["state"]["solids"] = {"sand": {"mass_flow": 0}}
    check, _ = run(zero)
    check.pop("timestamp")
    assert check == baseline


def test_dwsim_heater_adds_sensible_duty_and_valve_reports_mismatch(monkeypatch):
    engine, _ = dwsim_engine()
    mix = {"name": "Mixture", "enthalpy_kJ_kg": 100}
    inlet = {"temperature_K": 300, "pressure_Pa": 200000, "molar_flow_mol_s": 100,
             "mass_flow_kg_s": 10, "phases": [mix]}
    outlet = {**inlet, "temperature_K": 330}
    monkeypatch.setattr(engine, "_run", lambda fs: ({"S1": inlet, "S2": outlet}, {}))
    case = chain("heater", {"temperature": q(330, "K")})
    case["streams"][0]["state"]["solids"] = {"sand": {"mass_flow": 2, "specific_heat": 750}}
    result = engine.simulate(case)
    assert result.converged, result.issues
    # The fake carrier enthalpy is unchanged. The solid adds 2 * 750 * 30 W.
    assert result.document["results"]["units"]["U"]["duty"]["value"] == 45000
    assert mass(result.document["results"], "S2", "sand") == 2
    case["units"][1].update(type="valve", specs={"pressure": q(100000, "Pa")})
    result = engine.simulate(case)
    assert not result.converged
    assert any(i.target.id == "U" and "slurry energy balance" in i.params.get("detail", "")
               for i in result.issues)


def solid_loop(fraction):
    case = chain("mixer", {})
    case["units"].append({"id": "S", "type": "splitter", "specs": {"split_out1": q(fraction, "1")}})
    case["streams"][0]["state"]["solids"] = {"sand": {"mass_flow": 2, "specific_heat": 800}}
    case["streams"][1:] = [stream("M", "U", "S"), stream("R", "S", "U", "out1", "in2"),
                           stream("P1", "S", "P", "out2")]
    return case


def test_solid_loop_closes():
    result, _ = run(solid_loop(0.75))
    assert mass(result, "M", "sand") == pytest.approx(8)
    assert mass(result, "R", "sand") == pytest.approx(6)
    assert mass(result, "P1", "sand") == pytest.approx(2)


def test_no_solid_purge():
    result = ENGINE.simulate(solid_loop(1))
    assert not result.converged
    assert any(i.message_key == "issues.solids_recycle" for i in result.issues)
