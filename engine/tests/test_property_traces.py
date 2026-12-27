"""Steps of the properties of a stream (T1409): one per property and family of methods, with the numbers of the stream table."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

EXAMPLES = Path(__file__).parents[2] / "examples"


def solve(name, thermo=None):
    doc = json.loads((EXAMPLES / f"{name}.opd.json").read_text("utf-8"))
    if thermo:
        doc["thermo"] = thermo
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    streams = answer["document"]["results"]["streams"]
    return streams, {sid: {s["key"].split(".")[1]: s for s in answer["traces"][f"stream/{sid}"]["steps"]} for sid in streams if f"stream/{sid}" in answer["traces"]}, answer


def rows(step):
    names = [c["name"] for c in step["table"]["columns"]]
    return [dict(zip(names, r["values"]), label=r["label"]) for r in step["table"]["rows"]]


def pick(steps, start):
    return next((s for name, s in steps.items() if name.startswith(start)), None)


def value(step, name):
    return step["values"][name]["value"]


@pytest.mark.parametrize(("name", "thermo", "kinds"), [
    ("flash-drum", {"package": "IDEAL"}, {"enthalpy_activity"}),
    ("flash-drum", {"package": "UNIFAC"}, {"enthalpy_activity"}),
    ("flash-drum", {"package": "PR"}, {"enthalpy_eos"}),
    ("flash-drum", {"package": "PCSAFT"}, {"enthalpy_eos"}),
    ("flash-drum", {"package": "LKP"}, {"enthalpy_eos"}),
    ("flash-drum", {"package": "GRAYSON"}, {"enthalpy_eos"}),
    ("flash-drum", {"package": "KVALUE"}, {"enthalpy_activity"}),
    ("flash-drum", {"package": "PR", "enthalpy": "LKP"}, {"enthalpy_eos"}),
    ("butanol-water-decanter", None, {"enthalpy_activity"}),
])
def test_the_steps_agree_with_the_stream_table(name, thermo, kinds):
    streams, found, _ = solve(name, thermo)
    assert set(found) == set(streams)
    assert {k for steps in found.values() for k in steps if k.startswith("enthalpy")} == kinds
    for sid, steps in found.items():
        s = streams[sid]
        assert value(pick(steps, "phases"), "vapor_fraction") == s["vapor_fraction"]["value"]
        mass = steps["molar_mass"]
        assert math.fsum(r["z"] * r["component_molar_mass"] for r in rows(mass)) == pytest.approx(value(mass, "molar_mass")) and mass["values"]["mass_flow"] == s["mass_flow"]
        enthalpy = pick(steps, "enthalpy")
        assert enthalpy["values"]["molar_enthalpy"] == s["molar_enthalpy"] and enthalpy["values"]["enthalpy_flow"]["value"] == s["enthalpy_flow"]["value"]
        assert math.fsum(r["phase_fraction"] * r["h"] for r in rows(enthalpy)) == pytest.approx(s["molar_enthalpy"]["value"], abs=1.0)
        for r in rows(enthalpy):
            assert r["ideal_gas_enthalpy"] + r["enthalpy_departure"] == pytest.approx(r["h"], abs=1e-6 * max(abs(r["h"]), 1e3))
        density = pick(steps, "density")
        assert density["values"]["density"] == s["density"]
        assert value(density, "molar_mass") / math.fsum(r["phase_fraction"] * r["molar_volume"] for r in rows(density)) == pytest.approx(s["density"]["value"], rel=1e-12)
        capacity = pick(steps, "heat_capacity")
        assert (capacity is None) == ("molar_heat_capacity" not in s)
        if capacity:
            assert capacity["values"]["molar_heat_capacity"] == s["molar_heat_capacity"]


@pytest.mark.parametrize(("package", "family"), [("IDEAL", "ideal"), ("NRTL", "activity"), ("SRK", "eos"), ("KVALUE", "curve"), ("GRAYSON", "grayson")])
def test_k_values_of_a_stream_with_two_phases(package, family):
    doc = json.loads((EXAMPLES / "flash-drum.opd.json").read_text("utf-8"))
    feed = next(s for s in doc["streams"] if s.get("state"))
    feed["state"]["temperature"] = {"value": 368.0, "unit": "K"}
    doc["thermo"] = {"package": package}
    answer = simulate(doc)
    steps = {s["key"]: s for s in answer["traces"][f"stream/{feed['id']}"]["steps"]}
    beta = value(steps["stream.phases_two"], "vapor_fraction")
    assert 0 < beta < 1
    for r in rows(steps[f"flash.k_values_{family}"]):
        assert r["K"] == pytest.approx(r["y"] / r["x"]) and beta * r["y"] + (1 - beta) * r["x"] == pytest.approx(r["z"], abs=1e-6)


def test_heat_capacity_of_a_gas_and_a_liquid():
    streams, found, _ = solve("flash-drum")
    gas = next(sid for sid, s in streams.items() if s["vapor_fraction"]["value"] == 1)
    step = found[gas]["heat_capacity_gas"]
    assert 0 < value(step, "ideal_gas_heat_capacity") < value(step, "molar_heat_capacity")
    assert any("heat_capacity_liquid" in s for s in found.values())
    assert "density_method" in found[gas] and any("density_correlation" in s for s in found.values())


def test_water_and_steam():
    doc = json.loads((EXAMPLES / "flash-drum.opd.json").read_text("utf-8"))
    doc["components"] = [{"id": "water", "name": "water", "cas": "7732-18-5"}]
    doc["thermo"] = {"package": "IAPWS97"}
    for s in doc["streams"]:
        if s.get("state"):
            s["state"]["mole_fractions"] = {"water": 1.0}
    unit = next(u for u in doc["units"] if u["type"] == "flash")
    unit["specs"]["temperature"]["value"] = 400.0
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    kinds = {s["key"] for t in answer["traces"].values() for s in t["steps"]}
    assert {"stream.enthalpy_steam", "stream.density_method", "stream.heat_capacity_steam"} <= kinds
    assert all("iapws_if97" in t["references"] for t in answer["traces"].values())


def test_two_liquids():
    streams, found, _ = solve("butanol-water-decanter")
    split = [steps for steps in found.values() if "phases_liquids" in steps]
    assert split and all(math.fsum(r["phase_fraction"] for r in rows(s["phases_liquids"])) == pytest.approx(1) for s in split)


def test_the_steps_are_not_saved():
    _, _, answer = solve("flash-drum")
    assert not any(k.startswith("stream/") for k in answer["document"]["results"]["traces"])
