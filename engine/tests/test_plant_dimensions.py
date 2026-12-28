"""Dimensions of the equipment for the drawing in three dimensions (T1541)."""

import json
import math
from pathlib import Path

import pytest

from opd_engine.plant_dimensions import NEUTRAL, SHAPES, bundle_of, vessel_of
from opd_engine.runtime import plant_dimensions, plant_dimensions_json

ROOT = Path(__file__).parents[2]
KINDS = json.loads((ROOT / "schema/flowsheet.schema.json").read_text(encoding="utf-8"))["properties"]["units"]["items"]["properties"]["type"]["enum"]
SOURCES, BASES = {"calculated", "entered", "schematic"}, {"result", "input", "cost_estimate", "geometry", "stages", "ends", "proportion", "typical"}


def one(kind, specs=None, results=None, options=None):
    unit = {"id": "U", "type": kind, "specs": {k: {"value": v, "unit": "m"} for k, v in (specs or {}).items()}, "options": options or {}}
    doc = {"units": [unit], "streams": []}
    if results is not None:
        doc["results"] = {"converged": True, "streams": {}, "units": {"U": {k: {"value": v, "unit": "m"} for k, v in results.items()}}}
    answer = plant_dimensions(doc, {})
    assert answer["ok"], answer["issues"]
    return answer["plant_items"][0]


def marked(item):
    for dims in (item["dimensions"], *(p["dimensions"] for p in item["parts"])):
        assert dims
        for name, d in dims.items():
            assert d["source"] in SOURCES and d["basis"] in BASES and math.isfinite(d["value"]) and d["value"] > 0, (item["unit"], name, d)


def test_every_kind_of_unit_has_a_shape():
    assert set(SHAPES) == set(KINDS)


@pytest.mark.parametrize("kind", KINDS)
def test_without_results_everything_is_schematic(kind):
    item = one(kind)
    marked(item)
    assert {d["source"] for d in item["dimensions"].values()} == {"schematic"}
    assert item["shape"] == SHAPES[kind][0]


def test_unknown_kind_is_a_neutral_box():
    assert one("something_new")["shape"] == NEUTRAL[0]


def test_vessel_from_its_sizing():
    dims = one("flash", results={"vessel_diameter": 2.0, "vessel_height": 6.0, "duty": 1.0})["dimensions"]
    assert (dims["diameter"]["source"], dims["height"]["source"], dims["volume"]["source"]) == ("calculated",) * 3
    assert dims["volume"]["value"] == pytest.approx(math.pi * 6)


def test_column_shell_is_the_active_height_and_both_ends():
    item = one("distillation_column", {"number_of_stages": 12}, {"column_diameter": 1.4, "column_active_height": 9.0, "column_actual_trays": 15})
    dims = item["dimensions"]
    assert dims["active_height"]["value"] == 9 and dims["active_height"]["source"] == "calculated"
    assert dims["height"] == {"value": 13.0, "unit": "m", "source": "schematic", "basis": "ends"}
    assert dims["trays"]["value"] == 15 and "stages" not in dims
    assert dims["volume"]["source"] == "schematic"  # half known is not known
    assert [p["role"] for p in item["parts"]] == ["condenser", "reboiler"]


def test_theoretical_stages_are_not_called_trays():
    dims = one("distillation_column", {"number_of_stages": 12})["dimensions"]
    assert "trays" not in dims and dims["stages"]["value"] == 10
    assert dims["active_height"] == {"value": 6.0, "unit": "m", "source": "schematic", "basis": "stages"}
    spaced = one("stage_column", {"number_of_stages": 10, "tray_spacing": 0.5, "column_diameter": 0.9})
    assert spaced["dimensions"]["active_height"]["value"] == 5 and spaced["dimensions"]["active_height"]["source"] == "calculated"
    assert spaced["dimensions"]["diameter"]["source"] == "entered" and spaced["parts"] == []


def test_entered_exchanger_geometry():
    geometry = {"tube_outer_diameter": 0.019, "tube_length": 4.88, "tube_count": 160, "shell_inner_diameter": 0.489}
    dims = one("heat_exchanger", options={"geometry": geometry})["dimensions"]
    assert {k: dims[k]["source"] for k in ("diameter", "length", "tubes", "area")} == {"diameter": "entered", "length": "entered", "tubes": "entered", "area": "calculated"}
    assert dims["area"]["value"] == pytest.approx(math.pi * 0.019 * 4.88 * 160)


def test_assumed_proportions_keep_what_is_known():
    area = {"value": 100.0, "unit": "m2", "source": "calculated", "basis": "result"}
    bundle = bundle_of(area)
    assert bundle["tubes"]["value"] * math.pi * 0.01905 * bundle["length"]["value"] == pytest.approx(100, rel=0.005)
    assert bundle["area"] is area and bundle["diameter"]["source"] == bundle["tubes"]["source"] == "schematic"
    vessel = vessel_of({"value": 5.0, "unit": "m3", "source": "entered", "basis": "input"})
    assert math.pi / 4 * vessel["diameter"]["value"] ** 2 * vessel["height"]["value"] == pytest.approx(5)


def test_many_tubes_are_not_one_wide_bed():
    dims = one("packed_bed_reactor", {"bed_diameter": 0.04, "bed_length": 6.0, "tubes": 1000})["dimensions"]
    assert dims["tube_diameter"]["value"] == 0.04 and dims["diameter"]["value"] > 1 and dims["diameter"]["source"] == "schematic"
    assert dims["volume"]["value"] == pytest.approx(1000 * math.pi / 4 * 0.04**2 * 6) and dims["volume"]["source"] == "calculated"


def test_pipes_have_the_entered_diameter_or_a_marked_one():
    def end(unit, port):
        return {"unit": unit, "port": port}

    bore = {"value": 0.2, "unit": "m"}
    doc = {"units": [{"id": "A", "type": "feed"}, {"id": "L", "type": "pipe", "specs": {"pipe_diameter": bore}},
                     {"id": "M", "type": "line_manifold", "specs": {"line_diameter_out1": {"value": 0.05, "unit": "m"}}}, {"id": "B", "type": "product"}, {"id": "C", "type": "product"}],
           "streams": [{"id": "S1", "from": end("A", "out"), "to": end("L", "in")}, {"id": "S2", "from": end("L", "out"), "to": end("M", "in1")},
                       {"id": "S3", "from": end("M", "out1"), "to": end("B", "in")}, {"id": "S4", "from": end("M", "out2"), "to": end("C", "in")}]}
    lines = {x["stream"]: x["diameter"] for x in plant_dimensions(doc, {})["plant_lines"]}
    assert {k: (d["value"], d["source"]) for k, d in lines.items()} == {"S1": (0.2, "entered"), "S2": (0.2, "entered"), "S3": (0.05, "entered"), "S4": (0.15, "schematic")}


@pytest.mark.parametrize("name", ["hda-chemcad-validation", "toluene-cooler-shell-and-tube", "two-stage-co2-membranes"])
def test_examples(name):
    pytest.importorskip("thermo")
    from opd_engine.runtime import costing, simulate

    doc = simulate(json.loads((ROOT / f"examples/{name}.opd.json").read_text(encoding="utf-8")))["document"]
    answer = json.loads(plant_dimensions_json(json.dumps(doc), "{}"))
    assert answer["solved"] and [e["unit"] for e in answer["plant_items"]] == [u["id"] for u in doc["units"]]
    for item in answer["plant_items"]:
        marked(item)
    # The areas of the cost estimate, not others.
    areas = {(r["unit"], round(r["size"]["value"], 9)) for r in costing(doc, {})["equipment"] if r["size"]["unit"] == "m2"}
    drawn = {(e["unit"], round(p["dimensions"]["area"]["value"], 9)) for e in answer["plant_items"] for p in (e, *e["parts"])
             if p["dimensions"].get("area", {}).get("basis") in ("cost_estimate", "result") and p["shape"] in ("exchanger", "kettle")}
    assert drawn == areas and areas
