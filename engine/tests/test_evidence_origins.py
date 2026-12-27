"""Origin and range of the parameters behind a solution (T1402, D902)."""

import json

import pytest

pytest.importorskip("thermo")

from test_evidence_match import ETHANOL_WATER, EXAMPLES, drum
from test_evidence_ranges import ROOT

from opd_engine.adapters import vle_data
from opd_engine.evidence.origins import beyond, origins, summary, uses
from opd_engine.property_data import properties
from opd_engine.runtime import evidence_origins, evidence_origins_json, simulate

BENZENE_TOLUENE = (("benzene", "71-43-2"), ("toluene", "108-88-3"))


def line(lines, name, *components):
    found = [x for x in lines if x["name"] == name and x["components"] == list(components)]
    assert len(found) == 1, (name, components, [(x["name"], x["components"]) for x in lines])
    return found[0]


def test_a_pair_names_its_source_range_use_and_value():
    doc = drum(T=365.0)
    kij = line(origins(doc), "kij", "benzene", "toluene")
    value, reference = vle_data.kij("PR", "71-43-2", "108-88-3")
    assert (kij["origin"], kij["source"], kij["values"]) == ("data", reference, [["kij", value]])
    assert kij["range"] == [333, 391] and kij["used"] == [365, 365] and kij["beyond"] is None


def test_how_far_a_pair_is_outside_its_measurements():
    kij = line(origins(drum(T=420.0, P=400000.0)), "kij", "benzene", "toluene")
    assert kij["beyond"] == {"below": 0.0, "above": pytest.approx(420 - 391)}
    # The solver warns from 50 K on; the line says it from the first kelvin.
    methanol = (("methanol", "67-56-1"), ("water", "7732-18-5"))
    far = drum("NRTL", methanol, (0.4, 0.6), T=455.0, P=2.2e6)
    warned = next(i for i in simulate({k: v for k, v in far.items() if k != "results"})["issues"] if i["code"] == "fitted_range")
    nrtl = line(origins(far), "nrtl", "methanol", "water")
    assert nrtl["range"] == [warned["params"]["min"], warned["params"]["max"]] and nrtl["beyond"]["above"] == pytest.approx(455 - nrtl["range"][1])


def test_estimated_and_missing_pairs():
    lines = origins(drum("PR", (("hydrogen", "1333-74-0"), ("toluene", "108-88-3")), T=320.0, P=2e6))
    pair = line(lines, "kij", "hydrogen", "toluene")
    assert pair["origin"] == "estimate" and "E-PPR78" in pair["source"] and pair["range"] is None and pair["beyond"] is None
    gas = drum("NRTL", (("nitrogen", "7727-37-9"), ("water", "7732-18-5")), T=300.0)
    missing = line(origins(gas), "nrtl", "nitrogen", "water")
    assert missing["origin"] == "missing" and all(v == 0 for name, v in missing["values"] if "alpha" not in name)
    # Nitrogen as an ordinary solvent: its vapour pressure is continued far above its critical point.
    psat = line(origins(gas), "vapor_pressure", "nitrogen")
    assert psat["above_critical"] and psat["beyond"]["above"] == pytest.approx(300 - psat["range"][1])
    # As a dissolved gas it needs Henry's constant instead.
    solute = origins(drum("NRTL", (("nitrogen", "7727-37-9"), ("water", "7732-18-5")), T=300.0, henry_components=["nitrogen"]))
    assert not [x for x in solute if x["name"] == "vapor_pressure" and x["components"] == ["nitrogen"]]
    henry = line(solute, "henry", "nitrogen", "water")
    assert (henry["source"], henry["range"], henry["beyond"]) == ("IAPWS G7-04", [273.15, 473.15], None)


def test_only_what_the_method_needs_is_listed():
    assert "vapor_pressure" not in uses("PR", None) and "vapor_pressure" in uses("NRTL", None)
    assert uses("NRTL", "SRK")["liquid_heat_capacity"] == ("only liquid", "stream_table")  # the enthalpy comes from the equation of state
    assert "liquid_density" not in uses("GERG2008", None) and uses("IAPWS97", None) == {}
    names = {x["name"] for x in origins(drum())}
    assert "vapor_pressure" not in names and {"gas_heat_capacity", "liquid_density", "kij"} <= names


def test_the_value_is_the_one_of_the_property_table():
    doc = drum("NRTL", ETHANOL_WATER, (0.4, 0.6), T=353.0)
    psat = line(origins(doc), "vapor_pressure", "water")
    table = properties(doc, {"component": "water", "temperature": 353.0})["properties"]
    row = next(r for r in table if r["property"] == "vapor_pressure")
    assert psat["values"] == [[353.0, pytest.approx(row["value"], rel=1e-12)]] and psat["source"] == row["source"]


def test_an_entered_correlation_and_its_range():
    doc = {k: v for k, v in drum("IDEAL", BENZENE_TOLUENE, T=365.0).items() if k != "results"}
    doc["components"][0]["correlations"] = [{"property": "vapor_pressure", "equation": "ANTOINE", "coefficients": [9.0306, 1211.033, -52.35], "T_min": 280, "T_max": 350,
                                             "reference": "my table"}]
    psat = line(origins(simulate(doc)["document"]), "vapor_pressure", "benzene")
    assert (psat["origin"], psat["source"], psat["range"]) == ("user", "my table", [280, 350])
    assert psat["beyond"] == {"below": 0.0, "above": pytest.approx(15)}


def test_a_liquid_with_a_gas_above_its_critical_point_takes_no_density_from_the_correlations():
    names = {(x["name"], *x["components"]) for x in origins(drum("PR", (("hydrogen", "1333-74-0"), ("toluene", "108-88-3")), T=320.0, P=2e6))}
    assert ("liquid_density", "hydrogen") not in names and ("liquid_density", "toluene") not in names


def test_the_stages_of_a_column_count():
    doc = simulate(json.loads((ROOT / "examples" / "benzene-toluene-rigorous-column.opd.json").read_text(encoding="utf-8")))["document"]
    stages = doc["results"]["profiles"]["T-1"]["series"]["temperature"]["values"]
    used = line(origins(doc), "kij", "benzene", "toluene")["used"]
    assert used[0] <= min(stages) and used[1] >= max(stages)


def test_a_unit_with_its_own_method_has_its_own_lines():
    doc = {k: v for k, v in drum("NRTL", ETHANOL_WATER, (0.4, 0.6), T=353.0, P=101300.0).items() if k != "results"}
    doc["units"][1]["thermo"] = {"package": "UNIQUAC"}
    lines = origins(simulate(doc)["document"])
    assert [x["units"] for x in lines if x["name"] == "uniquac"] == [["F"]]


def test_methods_with_a_range_of_their_own():
    given = [{"component": c, "pressure": 101325.0, "points": [{"temperature": 340, "k": a}, {"temperature": 360, "k": b}]} for c, a, b in (("benzene", 0.9, 1.7), ("toluene", 0.35, 0.7))]
    lines = origins(drum("KVALUE", BENZENE_TOLUENE, T=365.0, k_values=given))
    k = line(lines, "k_value", "benzene")
    assert k["range"] == [340, 360] and k["beyond"]["above"] == pytest.approx(5) and k["values"][0][1] > 1.7
    gerg = drum("GERG2008", (("methane", "74-82-8"), ("ethane", "74-84-0")), T=200.0, P=2e6)
    assert line(origins(gerg), "GERG2008")["range"] == [90, 450]


def test_the_plant_with_known_gaps():
    doc = simulate(EXAMPLES["hda-chemcad-validation.opd.json"])["document"]
    lines = origins(doc)
    pair = line(lines, "kij", "hydrogen", "benzene")
    assert pair["range"] == [303, 303] and pair["beyond"]["above"] == pytest.approx(pair["used"][1] - 303)
    assert line(lines, "kij", "toluene", "biphenyl")["origin"] == "user"
    # Read far above the measurements in the reactor, but only for the stream table.
    viscosity = line(lines, "gas_viscosity", "methane")
    assert viscosity["enters"] == "stream_table" and viscosity["beyond"]["above"] > 200
    counts = summary(lines)
    assert counts["lines"] == len(lines) and counts["outside"] == sum(x["beyond"] is not None for x in lines)
    for x in lines:
        assert x["source"] or x["origin"] in ("missing", "default"), x
        assert x["used"][0] <= x["used"][1]


def test_room_for_rounding():
    assert beyond([332.6, 391.4], [333, 391]) is None and beyond([332.4, 380], [333, 391]) == {"below": pytest.approx(0.6), "above": 0.0}
    assert beyond(None, [1, 2]) is None and beyond([1, 2], None) is None


def test_the_app_gets_the_same_lines_and_is_told_to_solve_first():
    doc = drum()
    answer = evidence_origins(doc)
    assert answer["ok"] and answer["lines"] == origins(doc)
    assert json.loads(evidence_origins_json(json.dumps(doc)))["counts"] == answer["counts"]
    assert [i["code"] for i in evidence_origins({**doc, "results": None})["issues"]] == ["evidence_need_results"]
