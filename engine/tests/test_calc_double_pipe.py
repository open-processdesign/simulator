"""Double-pipe exchanger (T418) against tables, a textbook example and a published design."""

import json
import math
from pathlib import Path

import pytest

from opd_engine.adapters.hx_geometry import Fluid
from opd_engine.calc import run
from opd_engine.calc.double_pipe import channel, geometry, laminar_annulus
from opd_engine.runtime import simulate, tool_json

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
OIL = {"mass_flow": 0.1, "inlet_temperature": 373.15, "outlet_temperature": 333.15, "density": 852.1,
       "specific_heat": 2131.0, "viscosity": 0.0325, "conductivity": 0.138}
WATER = {"mass_flow": 0.2, "inlet_temperature": 303.15, "density": 994.0, "specific_heat": 4178.0,
         "viscosity": 725e-6, "conductivity": 0.625}


@pytest.mark.parametrize(("ratio", "nusselt"), [(0.05, 17.46), (0.10, 11.56), (0.25, 7.37), (0.50, 5.74), (0.9999, 4.86)])
def test_laminar_annulus_gives_the_table_of_kays_and_perkins(ratio, nusselt):
    """Incropera et al., table 8.2: inner wall at constant temperature, outer wall insulated."""
    assert laminar_annulus(ratio)[0] == pytest.approx(nusselt, abs=0.006)


def test_laminar_friction_limits():
    assert laminar_annulus(0.9999)[1] == pytest.approx(96.0, rel=1e-3)  # parallel plates
    ratio = 0.5  # Hagen–Poiseuille flow of the annulus: Bird, Stewart and Lightfoot, section 2.4
    exact = 64 * (1 - ratio) ** 2 / (1 + ratio**2 - (1 - ratio**2) / math.log(1 / ratio))
    assert laminar_annulus(ratio)[1] == pytest.approx(exact, rel=1e-12)


def test_oil_cooler_of_incropera_example_11_1():
    """Oil in the annulus (laminar), water in a thin 25 mm tube: the book finds 65.9 m of tube.

    The book uses Dittus–Boelter in the tube, this model Gnielinski; the oil film decides, so U hardly changes.
    For the oil it reads Nu = 5.63 between two rows of the table; the exact value at this ratio is 1.4 % lower."""
    answer = run("double_pipe", None, {"hot": OIL, "cold": WATER, "tube_inner_diameter": 0.025, "tube_outer_diameter": 0.0250001,
                                       "pipe_inner_diameter": 0.045, "hairpin_length": 0.1, "hairpins": 100, "roughness": 0})
    assert answer["ok"], answer["issues"]
    values = {k: v["value"] for k, v in answer["values"].items()}
    assert values["duty"] == pytest.approx(8524, rel=1e-3)
    assert values["area_required"] / (math.pi * 0.025) == pytest.approx(65.9, rel=0.02)
    assert answer["sides"]["cold"]["reynolds"]["value"] == pytest.approx(14050, rel=1e-3)
    assert answer["sides"]["hot"]["reynolds"]["value"] == pytest.approx(56.0, rel=1e-3)
    assert answer["sides"]["hot"]["h"]["value"] == pytest.approx(38.8, rel=0.015)


def test_design_of_peccini():
    """Peccini et al., Ind. Eng. Chem. Res. 58 (2019), example 2, trial-and-verification design.

    Their Gnielinski equation takes the friction factor of commercial pipe, ours that of a smooth wall, so our
    coefficients are lower: 21 % in the tube, 7 % in the annulus, 7 % in U. That is on the safe side."""
    model = geometry({"tube_inner_diameter": 0.0266, "tube_outer_diameter": 0.0334, "pipe_inner_diameter": 0.0525,
                      "hairpin_length": 0.762, "wall_conductivity": 55, "fouling_tube": 2e-4, "fouling_annulus": 2e-4,
                      "tube_side": "hot", "hairpins": 7, "branches": 2, "hairpin_loss": 0})
    rated = model.rate(Fluid(2.11, 1000, 2100, 2e-4, 0.175), Fluid(2.52, 850, 1760, 5.5e-4, 0.160))
    assert model.area == pytest.approx(2.24, rel=0.005)
    assert rated["hot"]["velocity"] == pytest.approx(1.89, rel=0.01)
    assert rated["cold"]["velocity"] == pytest.approx(1.15, rel=0.01)
    assert rated["u"] == pytest.approx(824, rel=0.08) and rated["u"] < 824
    assert rated["cold"]["h"] == pytest.approx(1995, rel=0.08)
    assert rated["hot"]["pressure_drop"] == pytest.approx(14.1e3, rel=0.2)
    assert rated["cold"]["pressure_drop"] == pytest.approx(8.0e3, rel=0.2)


def test_the_coefficient_has_no_jump_at_the_ends_of_the_transition():
    def h(re):
        velocity = re * 1e-3 / (1000 * 0.02)
        area = math.pi * 0.02**2 / 4
        return channel(Fluid(1000 * velocity * area, 1000, 4180, 1e-3, 0.6), area, 0.02, 6.0, 0, 0, None)

    for edge in (2300, 4000):
        low, high = h(edge - 1e-6), h(edge + 1e-6)
        assert low["h"] == pytest.approx(high["h"], rel=1e-6)
        assert low["pressure_drop"] == pytest.approx(high["pressure_drop"], rel=1e-6)


@pytest.fixture(scope="module")
def cooler():
    doc = json.loads((EXAMPLES / "toluene-cooler-shell-and-tube.opd.json").read_text(encoding="utf-8"))
    exchanger = next(u for u in doc["units"] if u["id"] == "E-101")
    exchanger["options"] = {}
    exchanger["specs"] = {"hot_outlet_temperature": {"value": 320.0, "unit": "K"}}
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    return solved["document"]


def test_sizing_of_a_solved_exchanger_takes_the_fewest_hairpins(cooler):
    answer = run("double_pipe", cooler, {"unit": "E-101"})
    assert answer["ok"], answer["issues"]
    values = {k: v["value"] for k, v in answer["values"].items()}
    drops = [answer["sides"][s]["pressure_drop"]["value"] for s in ("hot", "cold")]
    assert values["overdesign"] >= 0 and max(drops) <= 1e5
    assert values["duty"] == pytest.approx(abs(cooler["results"]["units"]["E-101"]["duty"]["value"]), rel=1e-9)
    total = values["hairpins"] * values["branches"]
    for branches in range(1, 21):  # no arrangement with fewer hairpins does both
        hairpins = int((total - 1) // branches)
        if hairpins:
            r = run("double_pipe", cooler, {"unit": "E-101", "hairpins": hairpins, "branches": branches})
            assert r["values"]["overdesign"]["value"] < 0 or max(r["sides"][s]["pressure_drop"]["value"] for s in ("hot", "cold")) > 1e5


def test_rating_names_what_is_wrong(cooler):
    answer = run("double_pipe", cooler, {"unit": "E-101", "hairpins": 2})
    assert {i.code for i in answer["issues"]} >= {"exchanger_undersized", "exchanger_pressure_drop"}


@pytest.mark.parametrize(("request_", "code"), [
    ({}, "solve_first"), ({"unit": "E-999"}, "solve_first"), ({"unit": "E-101", "tube_outer_diameter": 0.09}, "double_pipe_diameters"),
    ({"unit": "E-101", "hairpins": 1.5}, "out_of_range"), ({"unit": "E-101", "fins": 3}, "invalid_option"),
    ({"unit": "E-101", "max_pressure_drop": 10}, "double_pipe_not_found"), ({"hot": OIL, "cold": {**WATER, "outlet_temperature": 380}}, "exchanger_cross"),
    ({"hot": OIL}, "missing_spec"),
])
def test_bad_input_gives_an_issue(cooler, request_, code):
    answer = json.loads(tool_json("double_pipe", json.dumps(cooler), json.dumps(request_)))
    assert not answer["ok"] and answer["issues"][0]["code"] == code, answer["issues"]


def test_unknown_tool_and_request():
    assert run("nothing", None, {})["issues"][0].code == "invalid_option"
    assert run("double_pipe", None, [1])["issues"][0].code == "invalid_option"


def test_double_pipe_geometry_in_the_flowsheet(cooler):
    """The unit solves the outlet temperatures from the geometry; duty, U·A and the pressures agree with each other."""
    doc = json.loads(json.dumps(cooler))
    doc.pop("results")
    unit = next(u for u in doc["units"] if u["id"] == "E-101")
    unit["specs"] = {}
    unit["options"] = {"geometry": {"type": "double_pipe", "hairpins": 6, "branches": 4}}
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    results = {k: v["value"] for k, v in solved["document"]["results"]["units"]["E-101"].items()}
    assert results["overdesign"] == pytest.approx(0, abs=1e-5)
    assert results["ua"] == pytest.approx(results["u_overall"] * results["area"], rel=1e-5)
    streams = solved["document"]["results"]["streams"]
    ports = {(s["to"]["unit"], s["to"]["port"]): s["id"] for s in doc["streams"]} | {(s["from"]["unit"], s["from"]["port"]): s["id"] for s in doc["streams"]}
    for side in ("hot", "cold"):
        inlet, outlet = (streams[ports["E-101", f"{side}_{end}"]] for end in ("in", "out"))
        assert inlet["pressure"]["value"] - outlet["pressure"]["value"] == pytest.approx(results[f"pressure_drop_{side}"], rel=2e-3)
        assert outlet["enthalpy_flow"]["value"] - inlet["enthalpy_flow"]["value"] == pytest.approx(
            results["duty"] * (-1 if side == "hot" else 1), rel=1e-6)
    # The calculator agrees with the unit on the solved flowsheet.
    rating = run("double_pipe", solved["document"], {"unit": "E-101", "hairpins": 6, "branches": 4, "max_pressure_drop": 1e7})
    assert rating["values"]["u_overall"]["value"] == pytest.approx(results["u_overall"], rel=1e-3)
    assert rating["values"]["overdesign"]["value"] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize(("geometry_", "option"), [({"type": "spiral"}, "geometry.type"), ({"type": "double_pipe", "hairpins": 0}, "geometry.hairpins"),
                                                   ({"type": "double_pipe", "tube_count": 3}, "geometry.tube_count")])
def test_bad_geometry_is_named(cooler, geometry_, option):
    doc = json.loads(json.dumps(cooler))
    next(u for u in doc["units"] if u["id"] == "E-101")["options"] = {"geometry": geometry_}
    answer = simulate(doc)
    assert not answer["converged"] and answer["issues"][0]["params"]["option"] == option
