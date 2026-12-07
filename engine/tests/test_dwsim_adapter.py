"""DWSIM adapter (T91 part 1): validation, translation to server calls and result mapping,
against a fake server. The real server runs in the `dwsim-smoke` workflow."""

from __future__ import annotations

import json
import math
from copy import deepcopy
from pathlib import Path

import pytest

from opd_engine.adapter import Severity
from opd_engine.adapters.dwsim import DwsimAdapter, molar_mass
from opd_engine.adapters.dwsim_mcp_client import DwsimMcpClient

ROOT = Path(__file__).resolve().parents[2]
FLASH = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def q(v: float, u: str) -> dict:
    return {"value": v, "unit": u}


def doc(units: list[dict], streams: list[dict], package: str = "PR") -> dict:
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t",
            "components": FLASH["components"], "thermo": {"package": package},
            "units": units, "streams": streams}


FEED_STATE = {"temperature": q(300.0, "K"), "pressure": q(2e5, "Pa"),
              "molar_flow": q(10.0, "mol/s"), "mole_fractions": {"benzene": 0.4, "toluene": 0.6}}


def chain(unit: dict) -> dict:
    """FEED → unit → PROD."""
    return doc(
        [{"id": "FEED", "type": "feed"}, unit, {"id": "PROD", "type": "product"}],
        [{"id": "S1", "from": {"unit": "FEED", "port": "out"}, "to": {"unit": unit["id"], "port": "in"},
          "state": FEED_STATE},
         {"id": "S2", "from": {"unit": unit["id"], "port": "out"}, "to": {"unit": "PROD", "port": "in"}}],
    )


class FakeServer:
    """Records tool calls; every stream comes back at 350 K, 1 bar, 10 mol/s, half vapour."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.energy_kw = -1.25
        self.vapour_fraction = 0.5

    def __call__(self, method: str, path: str, body: dict | None) -> dict:
        if path == "/health":
            return {"status": "ok"}
        rid, m = body["id"], body["method"]
        if m == "initialize":
            return {"jsonrpc": "2.0", "id": rid,
                    "result": {"serverInfo": {"name": "dwsim-mcp-server", "version": "1.0.0"}}}
        name, args = body["params"]["name"], body["params"]["arguments"]
        self.calls.append((name, args))
        payload: dict = {}
        if name == "dwsim_flowsheet_create":
            payload = {"flowsheet_id": "f"}
        elif name == "dwsim_thermo_add_compounds":
            payload = {"added": [item.title() for item in args["names"]]}
        elif name == "dwsim_solve_run":
            payload = {"ok": True, "error_count": 0, "errors": []}
        elif name == "dwsim_unitop_get_results":
            payload = {"properties": {"Power": {"value": str(self.energy_kw), "units": "kW"}}}
        elif name == "dwsim_stream_get_results":
            h = {"S1": 100.0, "S2": 150.0}.get(args["name"], 120.0)
            comps = {"Benzene": {"mole_fraction": 0.4, "mass_fraction": 0.36},
                     "Toluene": {"mole_fraction": 0.6, "mass_fraction": 0.64}}
            temperature = {"HOT_IN": 360.0, "HOT_OUT": 350.0,
                           "COLD_IN": 290.0, "COLD_OUT": 300.0}.get(args["name"], 350.0)
            h = {"COLD_IN": 100.0, "COLD_OUT": 110.0}.get(args["name"], h)
            payload = {"name": args["name"], "temperature_K": temperature, "pressure_Pa": 1e5,
                       "mass_flow_kg_s": 0.86, "molar_flow_mol_s": 10.0,
                       "phases": [{"name": "Mixture", "fraction": 1.0, "enthalpy_kJ_kg": h,
                                   "compounds": comps},
                                  {"name": "Vapor", "fraction": self.vapour_fraction, "enthalpy_kJ_kg": 0,
                                   "compounds": comps}]}
        text = json.dumps(payload)
        return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}]}}

    def tool(self, name: str) -> list[dict]:
        return [a for n, a in self.calls if n == name]


def engine() -> tuple[DwsimAdapter, FakeServer]:
    server = FakeServer()
    return DwsimAdapter(client=DwsimMcpClient(server)), server


def errors(issues) -> list[str]:
    return [i.code for i in issues if i.severity is Severity.ERROR]


def test_molar_mass():
    assert molar_mass("C7H8") == pytest.approx(92.14, abs=0.01)
    assert molar_mass("H2O") == pytest.approx(18.015, abs=0.01)
    with pytest.raises(ValueError):
        molar_mass("Xx2")


def test_unconfigured_adapter_reports_unavailable():
    assert "engine_unavailable" in errors(DwsimAdapter().validate(FLASH))


def test_gibbs_reactor_sets_direct_feed_compounds_and_reads_native_duty():
    ad, server = engine()
    server.vapour_fraction = 1.0
    case = chain({"id": "R-1", "type": "gibbs_reactor", "specs": {"temperature": q(350, "K")}})
    case["thermo"]["package"] = "IDEAL"
    case["components"] = [*case["components"],
                          {"id": "n2", "name": "Nitrogen", "formula": "N2", "cas": "7727-37-9"}]
    result = ad.simulate(case)
    assert result.converged, result.issues
    assert server.tool("dwsim_reactor_set_compounds") == [
        {"flowsheet_id": "f", "name": "R-1", "compounds": ["Benzene", "Toluene"]},
    ]
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {
        "ReactivePhaseBehavior": "Vapor", "ReactorOperationMode": "OutletTemperature",
        "OutletTemperature": 350, "DeltaP": 0,
    }
    assert result.document["results"]["units"]["R-1"]["duty"] == q(-1250, "W")
    case["thermo"]["package"] = "PR"
    assert "gibbs_requires_ideal" in errors(ad.validate(case))


def test_unsupported_unit_and_spec_are_reported_before_a_solve():
    ad, server = engine()
    hx = chain({"id": "R-1", "type": "cstr"})
    assert "unsupported_unit" in errors(ad.validate(hx))
    heater = chain({"id": "E-1", "type": "heater", "specs": {"duty": q(1e4, "W")}})
    codes = errors(ad.validate(heater))
    assert "unsupported_spec" in codes and "missing_spec" in codes
    assert not ad.simulate(heater).converged
    assert server.calls == []


def test_adiabatic_conversion_reactor_builds_ordered_reactions_and_combines_products():
    ad, server = engine()
    # FakeServer reports unchanged component flows, so use zero conversion to test topology.
    reaction = {"key": "toluene", "conversion": 0.0, "stoichiometry": {"toluene": -1, "benzene": 1}}
    case = chain({"id": "R-1", "type": "conversion_reactor", "specs": {"duty": q(0, "W"),
                  "pressure_drop": q(1e4, "Pa")}, "options": {"reactions": [reaction, reaction]}})
    result = ad.simulate(case)
    assert result.converged, result.issues
    reactions = server.tool("dwsim_reaction_add_conversion")
    assert [r["rank"] for r in reactions] == [0, 1]
    assert [r["conversion"] for r in reactions] == ["0.0", "0.0"]
    assert all(r["base_compound"] == "Toluene" and r["phase"] == "Mixture" for r in reactions)
    settings = server.tool("dwsim_unitop_set")[0]["properties"]
    assert settings == {"ReactionSetID": reactions[0]["reaction_set"],
                        "ReactorOperationMode": "Adiabatic", "DeltaP": 1e4}
    connections = server.tool("dwsim_unitop_connect")
    assert connections[0]["product_stream"] == connections[2]["feed_stream"]
    assert connections[1]["product_stream"] == connections[3]["feed_stream"]
    assert connections[2]["product_stream"] == "S2"
    units = result.document["results"]["units"]
    assert units["R-1"]["extent_2"] == q(0, "mol/s")
    assert units["R-1"]["duty"] == q(0, "W")
    assert set(result.document["results"]["streams"]) == {"S1", "S2"}


def test_conversion_reactor_rejects_incorrect_product():
    ad, _ = engine()
    reaction = {"key": "toluene", "conversion": 0.25, "stoichiometry": {"toluene": -1, "benzene": 1}}
    case = chain({"id": "R-1", "type": "conversion_reactor", "specs": {"duty": q(0, "W")},
                  "options": {"reactions": [reaction]}})
    result = ad.simulate(case)
    assert not result.converged
    assert "calculation_failed" in errors(result.issues)


@pytest.mark.parametrize(("duty", "kind", "mode", "energy_port"), [
    (1800.0, "Heater", "HeatAdded", "energy_feed"),
    (-1800.0, "Cooler", "HeatRemoved", "energy_product"),
])
def test_conversion_reactor_applies_specified_duty_once_after_recombining(duty, kind, mode, energy_port):
    ad, server = engine()
    server.energy_kw = 1.8
    reaction = {"key": "toluene", "conversion": 0.0, "stoichiometry": {"toluene": -1, "benzene": 1}}
    case = chain({"id": "R-1", "type": "conversion_reactor", "specs": {"duty": q(duty, "W")},
                  "options": {"reactions": [reaction, reaction]}})
    result = ad.simulate(case)
    assert result.converged, result.issues
    units = server.tool("dwsim_unitop_add")
    assert [u["type"] for u in units] == ["ConversionReactor", "Mixer", kind]
    settings = server.tool("dwsim_unitop_set")
    assert settings[0]["properties"]["ReactorOperationMode"] == "Adiabatic"
    assert settings[1]["properties"] == {"CalcMode": mode, "DeltaQ": 1.8, "DeltaP": 0.0, "Eficiencia": 100.0}
    connections = server.tool("dwsim_unitop_connect")
    assert connections[2]["product_stream"] == connections[4]["feed_stream"]
    assert connections[4]["product_stream"] == "S2"
    assert energy_port in connections[5] and connections[5]["unitop"] == units[2]["name"]
    assert result.document["results"]["units"]["R-1"]["duty"] == q(duty, "W")
    assert set(result.document["results"]["streams"]) == {"S1", "S2"}
    server.energy_kw = 3.6
    wrong_duty = ad.simulate(case)
    assert not wrong_duty.converged
    assert "calculation_failed" in errors(wrong_duty.issues)


def test_conversion_reactor_reads_the_signed_duty_at_specified_temperature():
    ad, server = engine()
    reaction = {"key": "toluene", "conversion": 0.0, "stoichiometry": {"toluene": -1, "benzene": 1}}
    case = chain({"id": "R-1", "type": "conversion_reactor", "specs": {"temperature": q(350, "K")},
                  "options": {"reactions": [reaction]}})
    result = ad.simulate(case)
    assert result.converged, result.issues
    settings = server.tool("dwsim_unitop_set")[0]["properties"]
    assert settings["ReactorOperationMode"] == "OutletTemperature"
    assert settings["OutletTemperature"] == 350
    energy = server.tool("dwsim_stream_add_energy")[0]["name"]
    assert any(c.get("energy_feed") == energy for c in server.tool("dwsim_unitop_connect"))
    assert server.tool("dwsim_unitop_get_results")[0]["name"] == energy
    assert result.document["results"]["units"]["R-1"]["duty"] == q(-1250, "W")


def test_dwsim_gas_equilibrium_reactor_uses_formation_data_and_native_duty():
    ad, server = engine()
    server.vapour_fraction = 1.0
    reaction = {"stoichiometry": {"toluene": -1, "benzene": 1}}
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"temperature": q(350, "K")},
                  "options": {"reactions": [reaction]}})
    case["components"] = [{**component, "name": component["name"].lower()}
                          for component in case["components"]]
    result = ad.simulate(case)
    assert result.converged, result.issues
    kinds = [unit["type"] for unit in server.tool("dwsim_unitop_add")]
    assert kinds == ["EquilibriumReactor", "Mixer"]
    native = server.tool("dwsim_reaction_add_equilibrium")[0]
    assert native["phase"] == "Vapor" and native["basis"] == "fugacity"
    assert native["base_compound"] == "Toluene" and "lnkeq_expression" not in native
    assert set(server.tool("dwsim_stream_add_material")[0]["composition"]) == {"Benzene", "Toluene"}
    assert server.tool("dwsim_unitop_set")[0]["properties"]["OutletTemperature"] == 350
    assert result.document["results"]["units"]["R-1"]["duty"] == q(-1250, "W")
    assert result.document["results"]["units"]["R-1"]["extent_1"] == q(0, "mol/s")
    server.vapour_fraction = 0.5
    failure = ad.simulate(case)
    assert not failure.converged
    assert "calculation_failed" in errors(failure.issues)


@pytest.mark.parametrize("option", ["liquid", "multiple reactions"])
def test_dwsim_equilibrium_reactor_rejects_modes_outside_its_capabilities(option):
    ad, server = engine()
    reaction = {"stoichiometry": {"toluene": -1, "benzene": 1}}
    options = {"reactions": [reaction]}
    if option == "liquid":
        options["phase"] = "liquid"
    else:
        options["reactions"].append(reaction)
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"temperature": q(350, "K")},
                  "options": options})
    assert "unsupported_spec" in errors(ad.validate(case))
    assert not ad.simulate(case).converged
    assert server.calls == []


def test_dwsim_ideal_liquid_equilibrium_uses_molar_fractions_without_a_gas_pressure_offset():
    ad, server = engine()
    server.vapour_fraction = 0.0
    reaction = {"stoichiometry": {"benzene": -1, "toluene": 2}, "ln_k": {"a": 0.1, "b": 200}}
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"temperature": q(350, "K")},
                  "options": {"phase": "liquid", "reactions": [reaction]}})
    case["thermo"]["package"] = "IDEAL"
    assert ad.simulate(case).converged
    native = server.tool("dwsim_reaction_add_equilibrium")[0]
    assert native["phase"] == "Liquid"
    assert native["basis"] == "molar fraction"
    assert native["lnkeq_expression"] == "(0.1) + (200.0) / T + (0.0) * Log(T)"
    server.vapour_fraction = 1.0
    assert not ad.simulate(case).converged
    case["thermo"]["package"] = "NRTL"
    assert "unsupported_spec" in errors(ad.validate(case))


def test_dwsim_equilibrium_translates_and_reports_a_custom_gas_correlation():
    ad, server = engine()
    server.vapour_fraction = 1.0
    reaction = {"stoichiometry": {"toluene": -2, "benzene": 1}, "ln_k": {"a": -2, "b": 1200, "c": -0.25}}
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"temperature": q(350, "K")},
                  "options": {"reactions": [reaction]}})
    result = ad.simulate(case)
    assert result.converged, result.issues
    expression = server.tool("dwsim_reaction_add_equilibrium")[0]["lnkeq_expression"]
    a, rest = expression.split(" + ", 1)
    assert float(a[1:-1]) == pytest.approx(-2 + math.log(101325 / 100000))
    assert rest == "(1200.0) / T + (-0.25) * Log(T)"
    assert server.tool("dwsim_unitop_set")[0]["properties"]["InternalLoopTolerance"] == 1e-8
    k = result.document["results"]["units"]["R-1"]["equilibrium_constant_1"]
    assert k["unit"] == "1"
    assert k["value"] == pytest.approx(math.exp(-2 + 1200 / 350 - 0.25 * math.log(350)))


@pytest.mark.parametrize("coefficients", [{}, {"d": 1.0}, {"a": "Log(T)"}, {"b": True}, {"c": float("inf")}])
def test_dwsim_equilibrium_rejects_invalid_correlation_coefficients(coefficients):
    ad, server = engine()
    reaction = {"stoichiometry": {"toluene": -1, "benzene": 1}, "ln_k": coefficients}
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"temperature": q(350, "K")},
                  "options": {"reactions": [reaction]}})
    result = ad.simulate(case)
    assert not result.converged
    assert "invalid_option" in errors(result.issues)
    assert server.calls == []


@pytest.mark.parametrize(("specs", "error"), [
    ({"duty": q(0, "W")}, None),
    ({"temperature": q(350, "K"), "duty": q(0, "W")}, "conflicting_specs"),
    ({}, "missing_spec"),
])
def test_dwsim_equilibrium_reactor_adiabatic_specification(specs, error):
    ad, server = engine()
    server.vapour_fraction = 1.0
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": specs,
                  "options": {"reactions": [{"stoichiometry": {"toluene": -1, "benzene": 1}}]}})
    result = ad.simulate(case)
    if error is not None:
        assert not result.converged
        assert error in errors(result.issues)
        assert server.calls == []
        return
    assert result.converged, result.issues
    assert server.tool("dwsim_unitop_set")[0]["properties"]["ReactorOperationMode"] == "Adiabatic"
    assert not server.tool("dwsim_stream_add_energy")
    assert not server.tool("dwsim_unitop_get_results")
    reactor = result.document["results"]["units"]["R-1"]
    assert reactor["duty"] == q(0, "W") and reactor["temperature"] == q(350, "K")


@pytest.mark.parametrize("duty", [1500.0, -1500.0])
def test_dwsim_equilibrium_reactor_sets_a_signed_native_heat_input(duty):
    ad, server = engine()
    server.vapour_fraction = 1.0
    server.energy_kw = duty / 1000.0
    case = chain({"id": "R-1", "type": "equilibrium_reactor", "specs": {"duty": q(duty, "W")},
                  "options": {"reactions": [{"stoichiometry": {"toluene": -1, "benzene": 1}}]}})
    result = ad.simulate(case)
    assert result.converged, result.issues
    assert [unit["type"] for unit in server.tool("dwsim_unitop_add")] == ["EquilibriumReactor", "Mixer"]
    energy = server.tool("dwsim_stream_add_energy")[0]["name"]
    assert any(c.get("energy_feed") == energy and c["unitop"] == "R-1"
               for c in server.tool("dwsim_unitop_connect"))
    settings = {a["name"]: a["properties"] for a in server.tool("dwsim_unitop_set")}
    assert settings[energy] == {"EnergyFlow": duty / 1000.0}
    assert settings["R-1"]["ReactorOperationMode"] == "Adiabatic"
    assert result.document["results"]["units"]["R-1"]["duty"] == q(duty, "W")


@pytest.mark.parametrize(("thermal", "kind", "props", "energy_port"), [
    ({"duty": q(2500.0, "W")}, "Heater", {"CalcMode": "HeatAdded", "DeltaQ": 2.5}, "energy_feed"),
    ({"duty": q(-2500.0, "W")}, "Cooler", {"CalcMode": "HeatRemoved", "DeltaQ": 2.5}, "energy_product"),
    ({"vapor_fraction": q(0.4, "1")}, "Heater", {"CalcMode": "OutletVaporFraction",
     "OutletVaporFraction": 0.4, "OutletVaporFractionMassBasis": False}, "energy_feed"),
    ({"temperature": q(368.15, "K")}, "Heater", {"CalcMode": "OutletTemperature",
     "OutletTemperature": 368.15}, "energy_feed"),
])
def test_flash_conditions_feed_at_specified_pressure_drop(thermal, kind, props, energy_port):
    ad, server = engine()
    case = deepcopy(FLASH)
    case["units"][1]["specs"] = {**thermal, "pressure_drop": q(20000.0, "Pa")}
    case["streams"][0]["id"] = "opd_flash_1"  # Reserve the first synthetic tag, ignoring case.
    result = ad.simulate(case)
    assert result.converged, result.issues
    assert [a["type"] for a in server.tool("dwsim_unitop_add")] == ["Vessel", kind]
    assert [a["properties"] for a in server.tool("dwsim_unitop_set")] == [
        {**props, "DeltaP": 20000.0, "Eficiencia": 100.0}]
    connections = server.tool("dwsim_unitop_connect")
    assert connections[0]["feed_stream"] == "opd_flash_1"
    assert connections[0]["product_stream"] == connections[2]["feed_stream"] == "OPD_FLASH_2"
    assert energy_port in connections[1]
    assert set(result.document["results"]["streams"]) == {"opd_flash_1", "S2", "S3"}
    assert set(result.document["results"]["units"]) == {"F-101"}


def test_flash_sets_absolute_pressure_before_vapour_fraction():
    ad, server = engine()
    case = deepcopy(FLASH)
    case["units"][1]["specs"] = {"pressure": q(95000.0, "Pa"), "vapor_fraction": q(0.4, "1")}
    result = ad.simulate(case)
    assert result.converged, result.issues
    assert [a["type"] for a in server.tool("dwsim_unitop_add")] == ["Vessel", "Valve", "Heater"]
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {
        "CalcMode": "OutletPressure", "OutletPressure": 95000.0}
    connections = server.tool("dwsim_unitop_connect")
    assert connections[0]["product_stream"] == connections[1]["feed_stream"]
    assert connections[1]["product_stream"] == connections[3]["feed_stream"]


def test_flash_rejects_conflicting_specs_and_out_of_range_fraction():
    ad, server = engine()
    case = deepcopy(FLASH)
    case["units"][1]["specs"].update(pressure_drop=q(20000.0, "Pa"), vapor_fraction=q(1.1, "1"))
    result = ad.simulate(case)
    assert not result.converged
    assert errors(result.issues) == ["conflicting_specs", "conflicting_specs", "out_of_range"]
    assert server.calls == []


def test_recycle_stream_is_split_and_reported_at_the_outlet():
    ad, server = engine()
    units = [
        {"id": "FEED", "type": "feed"}, {"id": "M", "type": "mixer"},
        {"id": "S", "type": "splitter", "specs": {"split_out1": q(0.25, "1")}},
        {"id": "PROD", "type": "product"},
    ]
    streams = [
        {"id": sid, "from": {"unit": source, "port": out},
         "to": {"unit": target, "port": inlet}}
        for sid, source, out, target, inlet in [
            ("F1", "FEED", "out", "M", "in1"),
            ("S1", "M", "out", "S", "in"),
            ("OPD_RECYCLE_1", "S", "out1", "M", "in2"),
            ("P1", "S", "out2", "PROD", "in"),
        ]
    ]
    streams[0]["state"] = FEED_STATE
    result = ad.simulate(doc(units, streams))

    assert ad.capabilities().supports_recycle
    assert result.converged, result.issues
    recycle = next(call["name"] for call in server.tool("dwsim_unitop_add")
                   if call["type"] == "Recycle")
    connections = server.tool("dwsim_unitop_connect")
    recycle_connection = next(call for call in connections if call["unitop"] == recycle)
    assert recycle_connection["product_stream"] == "OPD_RECYCLE_1"
    upstream = recycle_connection["feed_stream"]
    assert upstream != recycle_connection["product_stream"]
    assert any(call["unitop"] == "S" and call.get("product_stream") == upstream
               for call in connections)
    assert any(call["unitop"] == "M" and call.get("feed_stream") == "OPD_RECYCLE_1"
               for call in connections)
    assert set(result.document["results"]["streams"]) == {stream["id"] for stream in streams}


def test_flash_drum_translation_and_results():
    ad, server = engine()
    res = ad.simulate(FLASH)
    assert res.converged, res.issues
    feed = next(a for a in server.tool("dwsim_stream_add_material") if a["name"] == "S1")
    assert feed["temperature_K"] == 350.0 and feed["molar_flow_mol_s"] == 100.0
    w_b = 0.5 * molar_mass("C6H6") / (0.5 * molar_mass("C6H6") + 0.5 * molar_mass("C7H8"))
    assert feed["composition"]["Benzene"] == pytest.approx(w_b)
    assert server.tool("dwsim_unitop_add") == [{"flowsheet_id": "f", "type": "Vessel", "name": "F-101"}]
    props = server.tool("dwsim_unitop_set")[0]["properties"]
    assert props == {"OverrideT": True, "FlashTemperature": 368.15,
                     "OverrideP": True, "FlashPressure": 101325}
    assert server.tool("dwsim_stream_add_energy") == [{"flowsheet_id": "f", "name": "E_F-101"}]
    out = res.document["results"]
    assert out["engine"] == "dwsim" and out["engine_version"] == "dwsim-mcp-server 1.0.0"
    s2 = out["streams"]["S2"]
    assert s2["vapor_fraction"]["value"] == 0.5
    assert s2["mole_fractions"] == {"benzene": 0.4, "toluene": 0.6}
    # duty = Σ out − Σ in of mass flow × specific enthalpy (kJ/kg → W)
    assert out["units"]["F-101"]["duty"]["value"] == pytest.approx(1000 * 0.86 * (150 + 120 - 100))
    assert server.calls[-1][0] == "dwsim_flowsheet_close"


def test_heater_gets_energy_stream_and_outlet_temperature():
    ad, server = engine()
    res = ad.simulate(chain({"id": "E-1", "type": "heater",
                             "specs": {"temperature": q(400.0, "K"), "pressure_drop": q(1e4, "Pa")}}))
    assert res.converged, res.issues
    assert server.tool("dwsim_stream_add_energy") == [{"flowsheet_id": "f", "name": "E_E-1"}]
    assert {"flowsheet_id": "f", "unitop": "E-1", "energy_feed": "E_E-1"} in server.tool("dwsim_unitop_connect")
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {
        "DeltaP": 1e4, "CalcMode": "OutletTemperature", "OutletTemperature": 400.0}
    assert res.document["results"]["units"]["E-1"]["duty"]["value"] == pytest.approx(1000 * 0.86 * 50)


def test_valve_and_pump_specs():
    ad, server = engine()
    ad.simulate(chain({"id": "V-1", "type": "valve", "specs": {"pressure": q(1e5, "Pa")}}))
    ad.simulate(chain({"id": "P-1", "type": "pump",
                       "specs": {"pressure_increase": q(5e5, "Pa"), "efficiency": q(0.6, "1")}}))
    sets = [a["properties"] for a in server.tool("dwsim_unitop_set")]
    assert {"CalcMode": "OutletPressure", "OutletPressure": 1e5} in sets
    assert {"Eficiencia": 60.0, "CalcMode": "Delta_P", "DeltaP": 5e5} in sets


def test_splitter_puts_the_open_outlet_last():
    ad, server = engine()
    d = doc(
        [{"id": "FEED", "type": "feed"},
         {"id": "T-1", "type": "splitter", "specs": {"split_out2": q(0.3, "1")}},
         {"id": "A", "type": "product"}, {"id": "B", "type": "product"}],
        [{"id": "S1", "from": {"unit": "FEED", "port": "out"}, "to": {"unit": "T-1", "port": "in"},
          "state": FEED_STATE},
         {"id": "S2", "from": {"unit": "T-1", "port": "out1"}, "to": {"unit": "A", "port": "in"}},
         {"id": "S3", "from": {"unit": "T-1", "port": "out2"}, "to": {"unit": "B", "port": "in"}}],
    )
    assert ad.simulate(d).converged
    conns = [a for a in server.tool("dwsim_unitop_connect") if "product_stream" in a]
    assert [(a["product_stream"], a["product_port"]) for a in conns] == [("S3", 0), ("S2", 1)]
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {"SR1": 0.3}


@pytest.mark.parametrize(
    ("specs", "expected"),
    [
        ({"pressure": q(3e5, "Pa")},
         {"CalcMode": "OutletPressure", "POut": 3e5, "AdiabaticEfficiency": 75.0}),
        ({"pressure_increase": q(2e5, "Pa"), "efficiency": q(0.8, "1")},
         {"CalcMode": "Delta_P", "DeltaP": 2e5, "AdiabaticEfficiency": 80.0}),
    ],
)
def test_compressor_specs_and_power(specs, expected):
    ad, server = engine()
    result = ad.simulate(chain({"id": "C-1", "type": "compressor", "specs": specs}))
    assert result.converged, result.issues
    assert server.tool("dwsim_unitop_add")[0]["type"] == "Compressor"
    assert server.tool("dwsim_unitop_set")[0]["properties"] == expected
    assert result.document["results"]["units"]["C-1"]["power"] ["value"] == pytest.approx(43_000.0)


def test_compressor_requires_pressure_spec():
    ad, server = engine()
    result = ad.simulate(chain({"id": "C-1", "type": "compressor"}))
    assert "missing_spec" in errors(result.issues)
    assert server.calls == []


@pytest.mark.parametrize(
    ("thermal_specs", "expected_thermal"),
    [
        ({"duty": q(8600.0, "W")}, {"CalcMode": "CalcBothTemp", "HeatDuty": 8.6}),
        ({"hot_outlet_temperature": q(350.0, "K")},
         {"CalcMode": "CalcTempColdOut", "HotSideOutletTemperature": 350.0}),
        ({"cold_outlet_temperature": q(300.0, "K")},
         {"CalcMode": "CalcTempHotOut", "ColdSideOutletTemperature": 300.0}),
        ({"ua": q(250.0, "W/K")},
         {"CalcMode": "CalcBothTemp_UA", "OverallCoefficient": 250.0, "Area1": 1.0}),
        ({"u_overall": q(125.0, "W/m2/K"), "area": q(2.0, "m2")},
         {"CalcMode": "CalcBothTemp_UA", "OverallCoefficient": 125.0, "Area1": 2.0}),
        ({"u_overall": q(125.0, "W/m2/K")}, "missing_spec"),
        ({"area": q(2.0, "m2")}, "missing_spec"),
        ({"u_overall": q(0.0, "W/m2/K"), "area": q(2.0, "m2")}, "out_of_range"),
        ({"u_overall": q(125.0, "W/m2/K"), "area": q(-2.0, "m2")}, "out_of_range"),
        ({"ua": q(250.0, "W/K"), "u_overall": q(125.0, "W/m2/K"),
          "area": q(2.0, "m2")}, "conflicting_specs"),
        ({"ua": q(0.0, "W/K")}, "out_of_range"),
        ({"ua": q(-5.0, "W/K")}, "out_of_range"),
        ({"duty": q(8600.0, "W"), "ua": q(250.0, "W/K")}, "conflicting_specs"),
        ({"duty": q(8600.0, "W"), "hot_outlet_temperature": q(350.0, "K")}, "conflicting_specs"),
        ({"hot_outlet_temperature": q(350.0, "K"),
          "cold_outlet_temperature": q(300.0, "K")}, "conflicting_specs"),
    ],
)
def test_heat_exchanger_thermal_specifications(thermal_specs, expected_thermal):
    ad, server = engine()
    units = [{"id": "H", "type": "feed"}, {"id": "C", "type": "feed"},
             {"id": "HX", "type": "heat_exchanger",
              "specs": {**thermal_specs, "hot_pressure_drop": q(2000.0, "Pa")}},
             {"id": "HP", "type": "product"}, {"id": "CP", "type": "product"}]
    streams = [
        {"id": sid, "from": {"unit": source, "port": out},
         "to": {"unit": target, "port": inlet}}
        for sid, source, out, target, inlet in [
            ("HOT_IN", "H", "out", "HX", "hot_in"),
            ("COLD_IN", "C", "out", "HX", "cold_in"),
            ("HOT_OUT", "HX", "hot_out", "HP", "in"),
            ("COLD_OUT", "HX", "cold_out", "CP", "in"),
        ]
    ]
    streams[0]["state"] = {**FEED_STATE, "temperature": q(360.0, "K")}
    streams[1]["state"] = {**FEED_STATE, "temperature": q(290.0, "K")}
    result = ad.simulate(doc(units, streams))
    if isinstance(expected_thermal, str):
        assert expected_thermal in errors(result.issues)
        assert server.calls == []
        return
    assert result.converged, result.issues
    assert server.tool("dwsim_unitop_set")[0]["properties"] == {
        **expected_thermal,
        "HotSidePressureDrop": 2000.0, "ColdSidePressureDrop": 0.0,
    }
    assert [(call["feed_port"], call["feed_stream"], call["product_stream"])
            for call in server.tool("dwsim_unitop_connect")] == [
        (0, "COLD_IN", "COLD_OUT"), (1, "HOT_IN", "HOT_OUT"),
    ]
    results = result.document["results"]["units"]["HX"]
    assert results["duty"]["value"] == pytest.approx(8600.0)
    assert results["hot_outlet_temperature"] == q(350.0, "K")
    assert results["cold_outlet_temperature"] == q(300.0, "K")


@pytest.mark.parametrize(
    ("package", "server_name"),
    [("IDEAL", "Raoult's Law"), ("NRTL", "NRTL")],
)
def test_additional_property_packages(package, server_name):
    ad, server = engine()
    assert package in ad.capabilities().thermo_packages
    result = ad.simulate({**FLASH, "thermo": {"package": package}})
    assert result.converged, result.issues
    assert server.tool("dwsim_thermo_set_property_package") == [
        {"flowsheet_id": "f", "name": server_name},
    ]


def test_uniquac_is_rejected_until_the_dwsim_discrepancy_is_resolved():
    ad, server = engine()
    assert "UNIQUAC" not in ad.capabilities().thermo_packages
    result = ad.simulate({**FLASH, "thermo": {"package": "UNIQUAC"}})
    assert not result.converged
    assert "unsupported_thermo" in [i.code for i in result.issues]
    assert not server.tool("dwsim_thermo_set_property_package")
