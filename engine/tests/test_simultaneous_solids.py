"""Loops with solids solved at once (T519): the masses of the size classes are unknowns like the flows of the fluid."""

import copy

import pytest

from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.simultaneous import simultaneous
from test_solids_units import AIR, COARSE, CURVE, MOVING, UREA, case
from test_units_t09 import q, st

BOTH = pytest.mark.parametrize("unknowns", ["tears", "streams"])


def link(sid, a, out, b, port, state=None):
    return {"id": sid, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **({"state": state} if state else {})}


def document(components, units, streams, package="PR"):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "solids", "components": components, "thermo": {"package": package},
            "units": [{"id": uid, "type": kind, **more} for uid, kind, more in units], "streams": streams}


def grinding(opening=0.01, product=0.008):
    """Crusher in closed circuit with a screen."""
    rock = {"ore": {"mass_flow": 10, "density": 2650, "specific_heat": 800, "psd": COARSE}}
    crusher = next(u for u in case("crusher", {"product_size": product, "work_index": 46800}, MOVING, rock)["units"] if u["type"] == "crusher")
    return document(AIR, [("F", "feed", {}), ("M", "mixer", {}), ("U", "crusher", {k: v for k, v in crusher.items() if k not in ("id", "type")}),
                          ("S", "screen", {"specs": {"screen_opening": q(opening, "m"), "wire_diameter": q(0.002, "m")}}), ("FINE", "product", {})],
                    [link("A", "F", "out", "M", "in1", {**copy.deepcopy(MOVING["in"]), "solids": rock}), link("B", "M", "out", "U", "in"), link("C", "U", "out", "S", "in"),
                     link("R", "S", "oversize", "M", "in2"), link("P", "S", "undersize", "FINE", "in")])


def crystals(back=0.9):
    """Crystals are filtered off and most of the mother liquor goes back."""
    unit = next(u for u in case("solution_crystallizer", {"temperature": 300, "growth_rate": 5e-8, "residence_time": 3600, "crystal_density": 1320, "crystal_heat_capacity": 1500, "crystallisation_heat": 2.3e5},
                                {"in": st(340, 2e5, 100, {"urea": 0.4, "water": 0.6})}, {}, UREA, solute="urea", crystal_solvent="water", solubility=CURVE)["units"] if u["id"] == "U")
    return document(UREA, [("F", "feed", {}), ("M", "mixer", {}), ("U", "solution_crystallizer", {k: v for k, v in unit.items() if k not in ("id", "type")}),
                           ("X", "filter", {"specs": {"solids_recovery": q(0.98, "1"), "cake_liquid_fraction": q(0.05, "1")}}), ("S", "splitter", {"specs": {"split_out1": q(back, "1")}}),
                           ("K", "product", {}), ("L", "product", {})],
                    [link("A", "F", "out", "M", "in1", st(340, 2e5, 100, {"urea": 0.4, "water": 0.6})), link("B", "M", "out", "U", "in"), link("C", "U", "slurry", "X", "in"),
                     link("D", "X", "cake", "K", "in"), link("E", "X", "filtrate", "S", "in"), link("R", "S", "out1", "M", "in2"), link("G", "S", "out2", "L", "in")])


def solids(answer, sid, name):
    return answer["document"]["results"]["streams"][sid]["solids"][name]


@BOTH
@pytest.mark.parametrize("build, name", [(grinding, "ore"), (crystals, "urea")])
def test_same_solution_as_the_sequential_solver(build, name, unknowns):
    doc = build()
    answer = simultaneous(doc, {"unknowns": unknowns, "method": "newton"})
    assert answer["ok"], answer["issues"]
    known = ReferenceAdapter().simulate(doc).document["results"]["streams"]
    assert answer["values"]["residual"]["value"] < 1e-9 and answer["values"]["gap"]["value"] < 1e-6
    for sid, state in known.items():
        found = answer["document"]["results"]["streams"][sid]
        assert found["molar_flow"]["value"] == pytest.approx(state["molar_flow"]["value"], rel=1e-6, abs=1e-9)
        for solid, s in state.get("solids", {}).items():
            assert found["solids"][solid]["mass_flow"] == pytest.approx(s["mass_flow"], rel=1e-6)
    if name == "ore":
        assert solids(answer, "P", name)["mass_flow"] == pytest.approx(10, rel=1e-7)


def ref(kind, uid, field):
    return {"kind": kind, "id": uid, "field": field}


@BOTH
def test_a_design_target_on_the_solids(unknowns):
    """The size of the crusher's product that sends a given flow back from the screen."""
    doc = grinding()
    doc["study"] = {"adjust": [{"variable": ref("unit", "U", "product_size"), "observe": ref("unit", "S", "oversize_flow"), "target": q(1.0, "kg/s"), "lower": 0.004, "upper": 0.009}]}
    answer = simultaneous(doc, {"unknowns": unknowns})
    assert answer["ok"], answer["issues"]
    (row,) = answer["simultaneous"]["adjusted"]
    assert row["observed"]["value"] == pytest.approx(1.0, rel=1e-8)
    assert 0.004 < row["value"]["value"] < 0.008  # finer than with 2.08 kg/s
    again = grinding(product=row["value"]["value"])
    assert ReferenceAdapter().simulate(again).document["results"]["units"]["S"]["oversize_flow"]["value"] == pytest.approx(1.0, rel=1e-6)


@BOTH
def test_solids_that_no_unit_changes(unknowns):
    """A slurry that is heated in a loop: the flows of the solid do not depend on the fluid."""
    sand = {"methanol": {"mass_flow": 2.0, "specific_heat": 800, "density": 2650}}
    doc = document([{"id": "water", "name": "water", "cas": "7732-18-5"}, {"id": "methanol", "name": "methanol", "cas": "67-56-1"}],
                   [("F", "feed", {}), ("M", "mixer", {}), ("H", "heater", {"specs": {"duty": q(2e5, "W")}}), ("S", "splitter", {"specs": {"split_out1": q(0.5, "1")}}), ("P", "product", {})],
                   [link("A", "F", "out", "M", "in1", {**st(300, 5e5, 100, {"water": 1.0, "methanol": 0.0}), "solids": sand}), link("B", "M", "out", "H", "in"), link("C", "H", "out", "S", "in"),
                    link("R", "S", "out1", "M", "in2"), link("D", "S", "out2", "P", "in")])
    answer = simultaneous(doc, {"unknowns": unknowns, "method": "newton"})
    assert answer["ok"], answer["issues"]
    out = answer["document"]["results"]["streams"]["D"]
    assert out["solids"]["methanol"]["mass_flow"] == pytest.approx(2.0, rel=1e-8)
    known = ReferenceAdapter().simulate(doc).document["results"]["streams"]["D"]
    assert out["temperature"]["value"] == pytest.approx(known["temperature"]["value"], abs=1e-4)
    # All heat leaves with water (75.3 J/(mol K); 8 % more with this method, which the app says) and sand.
    assert out["temperature"]["value"] - 300 == pytest.approx(2e5 / (100 * 75.3 * 1.08 + 2 * 800), rel=0.02)
