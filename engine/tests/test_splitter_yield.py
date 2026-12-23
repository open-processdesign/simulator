"""Component splitter and yield reactor (T145A)."""

import json
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
CAS = {"benzene": "71-43-2", "toluene": "108-88-3", "ethane": "74-84-0", "ethylene": "74-85-1",
       "hydrogen": "1333-74-0", "methane": "74-82-8"}
M = {"ethane": 30.069, "ethylene": 28.05316, "hydrogen": 2.01588}


def q(value, unit):
    return {"value": value, "unit": unit}


def run(kind, ports, fractions, T, options, specs, package="PR"):
    units = [{"id": "F", "type": "feed"}, {"id": "U", "type": kind, "options": options, "specs": specs}]
    streams = [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "U", "port": "in"},
                "state": {"temperature": q(T, "K"), "pressure": q(2e5, "Pa"), "molar_flow": q(10.0, "mol/s"),
                          "mole_fractions": fractions}}]
    for p in ports:
        units.append({"id": f"P_{p}", "type": "product"})
        streams.append({"id": f"S_{p}", "from": {"unit": "U", "port": p}, "to": {"unit": f"P_{p}", "port": "in"}})
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": kind, "thermo": {"package": package},
           "components": [{"id": c, "name": c, "cas": CAS[c]} for c in fractions], "units": units, "streams": streams}
    return simulate(doc)


def codes(out):
    return {i["code"] for i in out["issues"]}


def split(recoveries, **specs):
    return run("component_splitter", ("top", "bottom"), {"benzene": 0.4, "toluene": 0.6}, 330.0,
               {"recoveries": recoveries}, specs)


def test_component_splitter_follows_the_recoveries_and_closes_the_balances():
    out = split({"benzene": 0.95, "toluene": 0.02})
    assert out["converged"], out["issues"]
    jsonschema.validate(out["document"], SCHEMA)
    r = out["document"]["results"]
    top, bottom = r["streams"]["S_top"], r["streams"]["S_bottom"]
    assert top["molar_flow"]["value"] == pytest.approx(4 * 0.95 + 6 * 0.02)
    assert top["mole_fractions"]["benzene"] == pytest.approx(3.8 / 3.92)
    assert bottom["molar_flow"]["value"] * bottom["mole_fractions"]["benzene"] == pytest.approx(0.2)
    assert abs(r["balance"]["overall"]["mass_error"]["value"]) < 1e-12
    assert abs(r["balance"]["overall"]["energy_error"]["value"]) < 1e-9


def test_a_perfect_split_and_an_empty_product():
    pure = split({"benzene": 1.0})  # toluene not listed: all of it leaves at the bottom
    assert pure["document"]["results"]["streams"]["S_bottom"]["mole_fractions"]["toluene"] == 1.0
    empty = split({"benzene": 0.0})
    assert empty["converged"]
    assert empty["document"]["results"]["streams"]["S_top"]["molar_flow"]["value"] == 0


@pytest.mark.parametrize("recoveries,code", [({}, "missing_spec"), ({"benzene": 1.2}, "out_of_range"),
                                             ({"water": 0.5}, "unknown_component")])
def test_component_splitter_input_errors(recoveries, code):
    out = split(recoveries)
    assert not out["converged"] and code in codes(out)


def crack(yields, **specs):
    return run("yield_reactor", ("out",), {"ethane": 1.0, "ethylene": 0.0, "hydrogen": 0.0}, 900.0,
               {"yields": yields}, specs)


def ethane_yields(X):
    """Mass yields of C2H6 -> C2H4 + H2 at conversion X."""
    total = M["ethylene"] + M["hydrogen"]
    return {"ethane": 1 - X, "ethylene": X * M["ethylene"] / total, "hydrogen": X * M["hydrogen"] / total}


@pytest.mark.parametrize("specs", [{"temperature": q(1100.0, "K")}, {"duty": q(5e5, "W")}])
def test_yield_reactor_equals_the_conversion_reactor(specs):
    out = crack(ethane_yields(0.6), **specs)
    ref = run("conversion_reactor", ("out",), {"ethane": 1.0, "ethylene": 0.0, "hydrogen": 0.0}, 900.0,
              {"reactions": [{"stoichiometry": {"ethane": -1, "ethylene": 1, "hydrogen": 1}, "key": "ethane",
                              "conversion": 0.6}]}, specs)
    assert out["converged"], out["issues"]
    assert "yield_elements" not in codes(out)
    a, b = (r["document"]["results"] for r in (out, ref))
    assert a["streams"]["S_out"]["molar_flow"]["value"] == pytest.approx(b["streams"]["S_out"]["molar_flow"]["value"], rel=1e-4)
    assert a["streams"]["S_out"]["temperature"]["value"] == pytest.approx(b["streams"]["S_out"]["temperature"]["value"], abs=0.1)
    assert a["units"]["U"]["duty"]["value"] == pytest.approx(b["units"]["U"]["duty"]["value"], rel=1e-3)
    assert abs(a["balance"]["overall"]["energy_error"]["value"]) < 1e-9


def test_yields_that_break_an_element_balance_are_reported():
    out = crack({"ethane": 0.4, "ethylene": 0.6}, temperature=q(1100.0, "K"))
    assert out["converged"]
    assert {i["params"]["element"] for i in out["issues"] if i["code"] == "yield_elements"} == {"C", "H"}


def test_yields_must_add_up_to_one():
    out = crack({"ethane": 0.4, "ethylene": 0.5}, temperature=q(1100.0, "K"))
    assert not out["converged"] and "yields_sum" in codes(out)
