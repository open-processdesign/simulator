"""The unit at which two property methods part (T1419)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def q(value, unit):
    return {"value": value, "unit": unit}


def plant(package, heat_to, *tail):
    """Feed at 25 °C → pump → heater → what `tail` says, for ethanol and water."""
    units = [("FEED", "feed", {}), ("P-1", "pump", {"pressure": q(3e5, "Pa"), "efficiency": q(.75, "1")}), ("E-1", "heater", {"temperature": q(heat_to, "K")}), *tail]
    streams = [("FEED", "out", "P-1", "in"), ("P-1", "out", "E-1", "in")]
    if tail:
        streams += [("E-1", "out", tail[0][0], "in"), (tail[0][0], "vapor", "TOP", "in"), (tail[0][0], "liquid", "END", "in")]
        units.append(("TOP", "product", {}))
    else:
        streams.append(("E-1", "out", "END", "in"))
    units.append(("END", "product", {}))
    feed = {"temperature": q(298.15, "K"), "pressure": q(101325.0, "Pa"), "molar_flow": q(100.0, "mol/s"), "mole_fractions": {"e": .3, "w": .7}}
    return {
        "format": "opd-flowsheet", "version": "0.1", "name": "t", "thermo": {"package": package},
        "components": [{"id": "e", "name": "ethanol", "cas": "64-17-5"}, {"id": "w", "name": "water", "cas": "7732-18-5"}],
        "units": [{"id": i, "type": t, "specs": s} for i, t, s in units],
        "streams": [{"id": f"S{k}", "from": {"unit": a, "port": p}, "to": {"unit": b, "port": r}, **({"state": feed} if k == 1 else {})}
                    for k, (a, p, b, r) in enumerate(streams, 1)],
    }


def solved(doc):
    result = runtime.simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


def compare(doc, method):
    thermo = runtime.method_variants(doc, {"methods": [method]})["methods"][0]["thermo"]
    result = runtime.method_difference(solved(doc), {"thermo": thermo})
    assert result["ok"], result["issues"]
    return result, {row["unit"]: row for row in result["units"]}


FLASH = ("F-1", "flash", {"temperature": {"value": 355.0, "unit": "K"}, "pressure": {"value": 101325.0, "unit": "Pa"}})


def test_the_split_of_a_flash_is_where_raoults_law_parts_from_nrtl():
    # Both take the heat of the liquid from the same measured data, so that pump and heater agree.
    result, units = compare(plant("NRTL", 330.0, FLASH), "IDEAL")
    assert result["first"] == "F-1"
    assert "flow" in units["F-1"]["why"]
    assert units["P-1"]["status"] == units["E-1"]["status"] == units["FEED"]["status"] == "same"


def test_the_heat_of_liquid_water_is_where_peng_robinson_parts_from_nrtl():
    result, units = compare(plant("NRTL", 350.0), "PR")
    assert result["first"] == "E-1" and units["E-1"]["why"] == ["heat"]
    heat = units["E-1"]["heat"]
    assert heat["name"] == "duty" and heat["second"] > 1.02 * heat["first"]


def test_zero_points_of_the_enthalpy_do_not_count():
    """The two enthalpies of the same liquid lie far apart, but what the pump and a small heater add is the same."""
    doc = plant("NRTL", 300.0)
    result, units = compare(doc, "PR")
    assert result["first"] is None and units["P-1"]["status"] == units["E-1"]["status"] == "same"
    liquid = [_Thermo(load({**doc, "thermo": {"package": m}})).flash([.3, .7], T=298.15, P=3e5).H for m in ("NRTL", "PR")]
    assert abs(liquid[0] - liquid[1]) > 5 * runtime.method_difference(solved(doc), {"thermo": {"package": "PR"}})["thresholds"]["heat_floor"]


def test_the_same_method_never_parts():
    result, units = compare(plant("NRTL", 330.0, FLASH), "NRTL")
    assert result["first"] is None and result["failed"] == []
    assert all(row["flow"] < 1e-6 and row["temperature"]["value"] < 1e-6 for row in units.values())


def test_a_boiling_liquid_enters_the_next_unit_as_a_liquid():
    doc = json.loads((EXAMPLES / "methanol-water-column-nrtl.opd.json").read_text(encoding="utf-8"))
    _, units = compare(doc, "WILSON")
    column = next(row for row in units.values() if row["type"] == "shortcut_column")
    assert column["kept_phase"] and abs(column["kept_phase"][0]["shift"]) < 2


def test_recycles_and_units_that_agree():
    doc = json.loads((EXAMPLES / "hda-recycle-loop.opd.json").read_text(encoding="utf-8"))
    result, units = compare(doc, "SRK")
    assert result["first"] is None  # PR and SRK agree on every unit within the thresholds
    assert [row["loop"] for row in units.values()].count(True) >= 5


def test_a_unit_that_fails_is_named_with_the_reason():
    doc = plant("NRTL", 330.0, FLASH)
    done = solved(doc)
    # A pump cannot take a feed that this method makes a vapour: the results are changed to such a stream.
    done["results"]["streams"]["S1"]["temperature"]["value"] = 400.0
    result = runtime.method_difference(done, {"thermo": {"package": "IDEAL"}})
    row = next(r for r in result["units"] if r["unit"] == "P-1")
    assert row["status"] == "failed" and row["issue"]["message_key"] and "P-1" in result["failed"]


def test_needs_a_solution_and_a_method():
    doc = plant("NRTL", 330.0)
    assert not runtime.method_difference(doc, {"thermo": {"package": "PR"}})["ok"]
    assert not runtime.method_difference(solved(doc), {})["ok"]
    assert json.loads(runtime.method_difference_json(json.dumps(solved(doc)), '{"thermo": {"package": "PR"}}'))["ok"]
