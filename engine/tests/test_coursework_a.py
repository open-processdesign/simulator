"""T1577-A published coursework comparisons, using the site's JSON entry points."""

import json
from pathlib import Path

import pytest

from opd_engine.runtime import diagram_json, simulate_json, validate_json

CASES = Path(__file__).resolve().parents[2] / "validation" / "t1577-a"
# target, published value, limit, and optional relative basis
CHECKS = {
    "separator": [
        ("top.mass_kg_h", 55, .01), ("top.mass_fractions.nitrogen", .545, .001),
        ("bottom.mass_kg_h", 45, .01), ("bottom.mass_fractions.nitrogen", .444, .001),
    ],
    "separator-recycle": [
        ("top.mass_kg_h", 70.83, .01), ("top.mass_fractions.nitrogen", .530, .001),
        ("bottom.mass_kg_h", 58.33, .01), ("bottom.mass_fractions.nitrogen", .429, .001),
        ("purge.mass_kg_h", 29.165, .01), ("purge.mass_fractions.nitrogen", .429, .001),
    ],
    "air-mixer": [("out.temperature_c", 17.43, .10)],
    "water-mixer": [("out.temperature_c", 55.21, .10)],
    "bubble-p-25": [
        ("pressure", 51.81, .05, "relative"), ("vapor_benzene", .642, .02),
        ("benzene_psat", 95.1, .05, "relative"), ("toluene_psat", 28.5, .05, "relative"),
    ],
    "bubble-p-80": [
        ("pressure", 63.32, .05, "relative"), ("vapor_benzene", .64, .02),
        ("benzene_psat", 101.3, .05, "relative"), ("toluene_psat", 38.0, .05, "relative"),
    ],
    "bubble-t": [("Flash.temperature", 363.04, 1)],
    "dew-t": [("Flash.temperature", 371.2, 1)],
    "ideal-flash": [
        ("vapor.mole_fractions.ethanol", .584, .02),
        ("liquid.mole_fractions.ethanol", .90, .02),
        ("vapor.mol_min", .949, .02), ("liquid.mol_min", .051, .02),
    ],
    "ester-bubble": [("Flash.temperature", 348.45, 1)],
    "ester-dew": [("Flash.temperature", 346.05, 1)],
    "ester-flash": [
        ("liquid.mole_fractions.ester", .110, .02),
        ("vapor.mole_fractions.ester", .206, .02),
        ("Flash.vapor_fraction", .5, .20),
    ],
    "water-exchanger": [
        ("Exchanger.duty_kw", 160.5, .02, "relative"),
        ("Exchanger.cold_outlet_c", 33.7, .30),
        ("Exchanger.lmtd", 79.1, .30),
        ("Exchanger.ua_kw_k", 2.03, .02, "relative"),
    ],
    "steam-boiler": [("Boiler.duty_mw", 7.97, .01, "relative")],
    "co2-valve": [("out.temperature_c", -5.56, 1), ("Valve.vapor_fraction", .2267, .02)],
    "compressor-quiz": [
        ("Compressor.temperature", 660, 2), ("Compressor.isentropic_temperature", 600, 2),
        ("Compressor.work_kj_kg", 370.303, .02, "relative"),
    ],
    "polytropic-air": [
        ("Compressor.temperature", 389.75, 2), ("Compressor.power_kw", 1.456, .02, "relative"),
    ],
    "steam-reheat": [
        ("Pump.work_kj_kg", 4.99, .02, "relative"),
        ("Turbine.work_kj_kg", 666.71, .02, "relative"),
        ("LPTurbine.work_kj_kg", 484.05, .02, "relative"),
        ("Boiler.heat_kj_kg", 3236.96, .02, "relative"),
        ("Reheater.heat_kj_kg", 304.74, .02, "relative"),
        ("efficiency", .322, .005),
    ],
    "steam-rankine": [
        ("inferred_mass_kg_s", 21.568, .02, "relative"),
        ("Condenser.duty_kw", -44786, .02, "relative"),
        ("Pump.work_kj_kg", 5.04, .02, "relative"),
        ("Turbine.work_kj_kg", 927.3, .02, "relative"),
        ("Boiler.heat_kj_kg", 2998.8, .02, "relative"),
        ("efficiency", .307, .005),
    ],
}


def value(result, key):
    return result[key]["value"]


def stream_values(stream):
    data = {
        "temperature_c": value(stream, "temperature") - 273.15,
        "mol_min": value(stream, "molar_flow") * 60,
    }
    if "mass_flow" in stream:
        data["mass_kg_h"] = value(stream, "mass_flow") * 3600
    for field in ("mole_fractions", "mass_fractions"):
        data.update({f"{field}.{component}": fraction for component, fraction in stream.get(field, {}).items()})
    return data


def unit_values(unit, mass_rate):
    data = {}
    for key in ("temperature", "isentropic_temperature", "vapor_fraction", "lmtd"):
        if key in unit:
            data[key] = value(unit, key)
    if "power" in unit:
        power_kw = value(unit, "power") / 1000
        data.update(power_kw=power_kw, work_kj_kg=power_kw / mass_rate)
    if "duty" in unit:
        duty_kw = value(unit, "duty") / 1000
        data.update(duty_kw=duty_kw, duty_mw=duty_kw / 1000, heat_kj_kg=duty_kw / mass_rate)
    if "ua" in unit:
        data.update(ua_kw_k=value(unit, "ua") / 1000,
                    cold_outlet_c=value(unit, "cold_outlet_temperature") - 273.15)
    return data


def replay(case):
    doc = (CASES / f"{case}.opd.json").read_text(encoding="utf-8")
    issues = [issue for issue in json.loads(validate_json(doc)) if issue["severity"] == "error"]
    if issues:
        pytest.fail(str(issues))
    run = json.loads(simulate_json(doc))
    if not run["converged"]:
        pytest.fail(str(run["issues"]))
    results = run["document"]["results"]
    if case.startswith("bubble-p-"):
        feed = json.loads(doc)["streams"][0]["state"]
        request = {"type": "pxy", "i": "benzene", "j": "toluene",
                   "temperature": value(feed, "temperature"), "points": 21}
        columns = json.loads(diagram_json(doc, json.dumps(request)))["columns"]
        index = columns["x"]["values"].index(feed["mole_fractions"]["benzene"])
        pressures = columns["bubble"]["values"]
        scale = 760 / 101325 if case == "bubble-p-25" else .001
        return {"pressure": pressures[index] * scale, "vapor_benzene": columns["y"]["values"][index],
                "benzene_psat": pressures[-1] * scale, "toluene_psat": pressures[0] * scale}

    values = {}
    for name, stream in results["streams"].items():
        values.update({f"{name}.{key}": val for key, val in stream_values(stream).items()})
    # The machine and heater documents use "in" as their basis stream.
    basis_stream = results["streams"].get("in") or next(iter(results["streams"].values()))
    mass_rate = value(basis_stream, "mass_flow")
    for name, unit in results["units"].items():
        values.update({f"{name}.{key}": val for key, val in unit_values(unit, mass_rate).items()})
    if case in {"steam-rankine", "steam-reheat"}:
        work = values["Turbine.work_kj_kg"]
        heat = values["Boiler.heat_kj_kg"]
        if case == "steam-reheat":
            work += values["LPTurbine.work_kj_kg"]
            heat += values["Reheater.heat_kj_kg"]
        values["efficiency"] = (work - values["Pump.work_kj_kg"]) / heat
        if case == "steam-rankine":
            values["inferred_mass_kg_s"] = 20_000 / values["Turbine.work_kj_kg"]
    return values


@pytest.mark.parametrize("case", [
    pytest.param(case, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="Source extrapolates the benzene Antoine curve"
    )) if case == "bubble-t" else case
    for case in CHECKS if case != "polytropic-air"
])
def test_coursework_replay(case):
    values = replay(case)
    for target, published, limit, *basis in CHECKS[case]:
        tolerance = limit * abs(published) if basis else limit
        assert values[target] == pytest.approx(published, abs=tolerance), target


def test_coursework_polytropic_source_requires_efficiency_above_one():
    doc = (CASES / "polytropic-air.opd.json").read_text(encoding="utf-8")
    issues = [issue for issue in json.loads(validate_json(doc)) if issue["severity"] == "error"]
    assert len(issues) == 1
    issue = issues[0]
    assert issue["code"] == "out_of_range"
    assert issue["target"] == {"kind": "unit", "id": "Compressor"}
    assert issue["params"]["spec"] == "efficiency"
    assert issue["params"]["max"] == 1


@pytest.mark.parametrize("flow", ["counter_current", "co_current"])
@pytest.mark.parametrize("spec", ["duty", "hot_outlet_temperature"])
def test_exchanger_zero_duty(flow, spec):
    doc = json.loads((CASES / "water-exchanger.opd.json").read_text(encoding="utf-8"))
    exchanger = next(unit for unit in doc["units"] if unit["id"] == "Exchanger")
    exchanger["options"] = {"flow": flow}
    exchanger["specs"] = {spec: {"value": 0, "unit": "W"} if spec == "duty"
                           else doc["streams"][0]["state"]["temperature"]}
    encoded = json.dumps(doc)
    assert not [issue for issue in json.loads(validate_json(encoded)) if issue["severity"] == "error"]
    run = json.loads(simulate_json(encoded))
    assert run["converged"], run["issues"]
    result = run["document"]["results"]["units"]["Exchanger"]
    assert value(result, "duty") == 0
    assert value(result, "ua") == 0
    assert value(result, "lmtd") == pytest.approx(94)
    assert value(result, "mean_temperature_difference") == pytest.approx(94)
