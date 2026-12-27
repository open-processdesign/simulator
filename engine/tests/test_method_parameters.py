"""Parameters that every method would have (T1413), against the engine that solves with that method."""

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.adapters import reference
from opd_engine.methods import catalogue, variant
from opd_engine.models import load

CAS = {"water": "7732-18-5", "ethanol": "64-17-5", "benzene": "71-43-2", "hexane": "110-54-3", "hydrogen": "1333-74-0", "methane": "74-82-8",
       "acetone": "67-64-1", "chloroform": "67-66-3", "propane": "74-98-6", "salt": "7647-14-5", "acetic_acid": "64-19-7", "toluene": "108-88-3",
       "nitrogen": "7727-37-9", "methanol": "67-56-1", "butanol": "71-36-3"}
MIXTURES = [("water", "ethanol", "benzene"), ("hydrogen", "methane", "toluene"), ("water", "acetic_acid", "hexane"), ("acetone", "chloroform"),
            ("methane", "propane", "nitrogen"), ("water", "salt"), ("water",), ("methanol", "water", "hydrogen"), ("water", "butanol")]


def doc(*names, package="PR", **thermo):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names], "thermo": {"package": package, **thermo}}


def answer(flowsheet, *methods):
    result = runtime.method_parameters(flowsheet, {"methods": list(methods)} if methods else {})
    assert result["ok"], result
    return {row["method"]: row for row in result["methods"]}


@pytest.mark.parametrize("names", MIXTURES, ids="-".join)
def test_agrees_with_the_engine_that_solves(names):
    """The same methods can be set up, and the pairs without parameters are those the solver warns about."""
    for method, row in answer(doc(*names)).items():
        fs = load(variant.draft(variant.candidate(doc(*names), method, variant.conditions(doc(*names)))))
        issues = [i for i in reference.ReferenceAdapter()._check_method(fs, []) if i.severity.value == "error"] if method != "PITZER" else []
        works, thermo = not issues, None
        if works and method == "PITZER":
            from opd_engine.adapters.brine import BrineError, Salts

            try:
                Salts(fs)
            except BrineError:
                works = False
        elif works:
            try:
                thermo = reference._Thermo(fs)
            except (ValueError, NotImplementedError):
                works = False
        limited = {limit["code"] for limit in catalogue()["methods"][method]["limits"]}
        if works or not limited & {"two_components", "no_association"} or row["components"]:
            assert works == (not row["components"]) or method == "KVALUE", (method, row)
        if thermo is not None and method not in ("PSRK", "KVALUE"):
            warned = {frozenset((i.params["i"], i.params["j"])) for i in thermo.issues if i.code == "missing_binary_parameter"}
            assert warned == {frozenset((p["i"], p["j"])) for p in row["pairs"] if p["source"] == "missing"}, method


def test_groups_without_an_interaction_are_named():
    found = answer(doc("chloroform", "acetic_acid", "water"), "UNIFAC", "UNIFAC_DORTMUND", "PSRK")
    for row in found.values():
        for pair in row["pairs"]:
            assert pair["source"] in ("published", "completed", "missing")
            assert pair["source"] != "missing" or pair["groups"]
    fs = load(variant.draft(doc("chloroform", "acetic_acid", "water", package="UNIFAC")))
    completed = any(i.code in ("unifac_completed", "unifac_contradicted") for i in reference._Thermo(fs).issues)
    assert completed == any(p["source"] == "completed" for p in found["UNIFAC"]["pairs"])


def test_a_fit_shows_the_temperatures_of_its_measurements():
    pair = answer(doc("ethanol", "benzene"), "NRTL")["NRTL"]["pairs"][0]
    low, high = pair["temperature"]
    assert pair["source"] == "database" and "ThermoML" in pair["reference"] and 250 < low <= high < 500


def test_values_of_the_user_count_only_where_they_belong():
    kij = [{"i": "ethanol", "j": "benzene", "name": "kij", "value": .1, "source": "user"}]
    nrtl = [{"i": a, "j": b, "name": "nrtl_b", "value": 300.0, "source": "user"} for a, b in (("ethanol", "benzene"), ("benzene", "ethanol"))]
    found = answer(doc("ethanol", "benzene", binary_parameters=kij + nrtl))
    source = {m: row["pairs"][0]["source"] for m, row in found.items() if row["pairs"]}
    assert {m for m, s in source.items() if s == "user"} == {"PR", "PRSV", "TCPR"}
    assert variant.with_method(doc("ethanol", "benzene", binary_parameters=kij + nrtl), "NRTL")["thermo"]["binary_parameters"] == nrtl
    assert variant.with_method(doc("water", package="NRTL", enthalpy="SRK"), "PR")["thermo"] == {"package": "PR", "binary_parameters": []}
    assert variant.with_method(doc("water", package="NRTL", enthalpy="SRK"), "NRTL")["thermo"]["enthalpy"] == "SRK"


def test_gases_with_henrys_law_need_no_pair_between_them():
    gases = doc("water", "hydrogen", "methane", package="NRTL", henry_components=["hydrogen", "methane"])
    pairs = {(p["i"], p["j"]): p["source"] for p in answer(gases, "NRTL")["NRTL"]["pairs"]}
    assert pairs == {("water", "hydrogen"): "database", ("water", "methane"): "database", ("hydrogen", "methane"): "not_used"}


@pytest.mark.parametrize("flowsheet, request_", [
    ({"components": [{"id": "x", "name": "x", "cas": "0-00-0"}]}, {}), ({"components": 3}, {}), (doc("water"), {"methods": ["FANCY"]}),
    (doc("water"), {"methods": []}), (doc("water"), {"methods": "PR"})])
def test_bad_input_is_an_answer(flowsheet, request_):
    result = runtime.method_parameters(flowsheet, request_)
    assert not result["ok"] and result["issues"] and result["methods"] == []
