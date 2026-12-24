"""Feeds, mixers, splitters, balances, units of measurement, traces, explanations, the runner of the Validation Center and
blocks of units (T953 to T956, T974, T976, T990 to T993).

Expected values are written down by hand (abridged atomic weights of CIAAW, monatomic ideal gases) or follow from a conservation law.
"""

from __future__ import annotations

import copy
import json
import math
import random
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine import runtime  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.assistant import explain  # noqa: E402
from opd_engine.benchmark import _UNITS, benchmark  # noqa: E402
from test_val_plants import link, q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ReferenceAdapter()
CAS = {"argon": "7440-37-1", "helium": "7440-59-7", "benzene": "71-43-2", "toluene": "108-88-3", "water": "7732-18-5", "ethanol": "64-17-5"}
#: g/mol from the abridged atomic weights H 1.008, C 12.011, O 15.999, He 4.0026, Ar 39.95.
MOLAR_MASS = {"argon": 39.95, "helium": 4.0026, "benzene": 6 * 12.011 + 6 * 1.008, "toluene": 7 * 12.011 + 8 * 1.008,
              "water": 2 * 1.008 + 15.999, "ethanol": 2 * 12.011 + 6 * 1.008 + 15.999}
CP = 2.5 * 8.314462618


def state(z, T=300.0, P=101325.0, F=10.0, **more):
    return {"temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(F, "mol/s"), "mole_fractions": z, **more}


def document(names, units, streams, package="IDEAL"):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "case", "thermo": {"package": package},
            "components": [{"id": n, "name": n.capitalize(), "cas": CAS[n]} for n in names], "units": units, "streams": streams}


def feed_only(s, names=("benzene", "toluene"), package="IDEAL"):
    return document(names, [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}], [link("S1", "F", "out", "P", "in", s)], package)


def solve(doc):
    result = ENGINE.simulate(doc)
    assert result.converged, [(i.code, i.params) for i in result.issues]
    return result.document["results"]


def errors(doc):
    result = ENGINE.simulate(doc)
    assert not result.converged and "results" not in result.document
    return [i.code for i in result.issues if i.severity.value == "error"]


def moles(s, c):
    return s["molar_flow"]["value"] * s["mole_fractions"].get(c, 0.0)


# ---------------------------------------------------------------- feeds (T953)

def test_mass_flow_of_a_feed_from_atomic_weights():
    z = {"water": 0.6, "ethanol": 0.3, "benzene": 0.1}
    s = solve(feed_only(state(z, F=12.0), tuple(z)))["streams"]["S1"]
    parts = {c: 12.0 * x * MOLAR_MASS[c] / 1000 for c, x in z.items()}
    assert s["mass_flow"]["value"] == pytest.approx(sum(parts.values()), rel=5e-5)
    for c, m in parts.items():
        assert s["mass_fractions"][c] == pytest.approx(m / sum(parts.values()), abs=2e-5)


def test_order_of_the_components_and_size_of_the_feed():
    z = {"benzene": 0.35, "toluene": 0.65}
    a = solve(feed_only(state(z, T=372.0)))["streams"]["S1"]
    b = solve(feed_only(state(dict(reversed(z.items())), T=372.0, F=30.0), ("toluene", "benzene")))["streams"]["S1"]
    assert 0 < a["vapor_fraction"]["value"] < 1
    for name in ("vapor_fraction", "molar_enthalpy", "molar_entropy", "molar_mass"):
        assert b[name]["value"] == pytest.approx(a[name]["value"], rel=1e-9)
    assert b["enthalpy_flow"]["value"] == pytest.approx(3 * a["enthalpy_flow"]["value"], rel=1e-9)


def test_a_feed_given_by_its_vapour_fraction():
    """Bubble and dew temperature enclose the boiling points' range; the same state given by T and P has the same enthalpy."""
    given = lambda vf: {k: v for k, v in state({"benzene": 0.5, "toluene": 0.5}, vapor_fraction=q(vf)).items() if k != "temperature"}  # noqa: E731
    bubble, half, dew = (solve(feed_only(given(vf)))["streams"]["S1"] for vf in (0.0, 0.5, 1.0))
    T = [s["temperature"]["value"] for s in (bubble, half, dew)]
    assert 353.2 < T[0] < T[1] < T[2] < 383.8  # normal boiling points of benzene and toluene
    again = solve(feed_only(state({"benzene": 0.5, "toluene": 0.5}, T=T[1])))["streams"]["S1"]
    assert again["vapor_fraction"]["value"] == pytest.approx(0.5, abs=1e-6)
    assert again["molar_enthalpy"]["value"] == pytest.approx(half["molar_enthalpy"]["value"], abs=0.1)


def test_fractions_within_the_rounding_are_scaled_to_one():
    s = solve(feed_only(state({"benzene": 0.5, "toluene": 0.5000009})))["streams"]["S1"]
    assert sum(s["mole_fractions"].values()) == pytest.approx(1.0, abs=1e-14)
    assert s["mole_fractions"]["benzene"] == pytest.approx(0.5 / 1.0000009, abs=1e-12)
    s = solve(feed_only(state({"benzene": 1.0})))["streams"]["S1"]  # a component without an entry is absent
    assert s["mole_fractions"]["toluene"] == 0


@pytest.mark.parametrize("change, code", [
    ({"mole_fractions": {"benzene": 0.5, "toluene": 0.6}}, "fractions_not_normalized"),
    ({"mole_fractions": {"benzene": -0.1, "toluene": 1.1}}, "invalid_document"),
    ({"mole_fractions": {"benzene": 0.5, "steam": 0.5}}, "unknown_component"),
    ({"molar_flow": q(-1.0, "mol/s")}, "out_of_range"),
    ({"pressure": q(1.0, "bar")}, "non_si_unit"),
    ({"molar_flow": q(36.0, "kmol/h")}, "non_si_unit"),
    ({"vapor_fraction": q(0.5)}, "conflicting_specs"),
    ({"temperature": q(-5.0, "K")}, "calculation_failed"),
    ({"pressure": q(0.0, "Pa")}, "calculation_failed"),
])
def test_feeds_that_are_refused(change, code):
    assert errors(feed_only({**state({"benzene": 0.5, "toluene": 0.5}), **change})) == [code]


def test_the_same_document_gives_the_same_digits():
    doc = feed_only(state({"benzene": 0.5, "toluene": 0.5}, T=370.0), package="PR")
    first, second = (solve(copy.deepcopy(doc)) for _ in range(2))
    assert {**first, "timestamp": 0} == {**second, "timestamp": 0}


# ---------------------------------------------------------------- mixers (T954)

def mixer(feeds, names, package="IDEAL"):
    units = [{"id": f"F{k}", "type": "feed"} for k in range(len(feeds))] + [{"id": "M", "type": "mixer"}, {"id": "P", "type": "product"}]
    streams = [link(f"S{k}", f"F{k}", "out", "M", f"in{k + 1}", s) for k, s in enumerate(feeds)] + [link("OUT", "M", "out", "P", "in")]
    return document(names, units, streams, package)


def test_gases_of_one_heat_capacity_mix_at_the_mean_temperature():
    """Argon and helium have Cp = 5R/2: T = Σ n T / Σ n. The pressure is the lowest one of the inlets."""
    rng = random.Random(0)
    for _ in range(12):
        feeds = []
        for _ in range(rng.choice([2, 3, 4])):
            x = rng.uniform(0, 1)
            feeds.append(state({"argon": x, "helium": 1 - x}, T=rng.uniform(250, 900), P=rng.uniform(1e5, 9e5), F=rng.uniform(0.1, 50)))
        out = solve(mixer(feeds, ("argon", "helium")))["streams"]["OUT"]
        n = [s["molar_flow"]["value"] for s in feeds]
        assert out["temperature"]["value"] == pytest.approx(sum(a * s["temperature"]["value"] for a, s in zip(n, feeds)) / sum(n), abs=0.05)
        assert out["pressure"]["value"] == min(s["pressure"]["value"] for s in feeds)
        assert moles(out, "argon") == pytest.approx(sum(a * s["mole_fractions"]["argon"] for a, s in zip(n, feeds)), rel=1e-12)


@pytest.mark.parametrize("package", ["PR", "NRTL"])
def test_vapour_into_liquid_keeps_components_mass_and_enthalpy(package):
    rng = random.Random(1)
    names, phases = ("water", "ethanol"), set()
    for _ in range(8):
        x, y = rng.uniform(0.05, 0.95), rng.uniform(0.05, 0.95)
        feeds = [state({"water": x, "ethanol": 1 - x}, T=300.0, F=10.0), state({"water": y, "ethanol": 1 - y}, T=420.0, F=rng.uniform(1, 40))]
        s = solve(mixer(feeds, names, package))["streams"]
        for c in names:
            assert moles(s["OUT"], c) == pytest.approx(moles(s["S0"], c) + moles(s["S1"], c), rel=1e-12)
        for name in ("mass_flow", "enthalpy_flow"):
            into = [s[sid][name]["value"] for sid in ("S0", "S1")]
            assert s["OUT"][name]["value"] == pytest.approx(sum(into), abs=1e-6 * sum(map(abs, into)))  # enthalpies of either sign
        phases.add(0 < s["OUT"]["vapor_fraction"]["value"] < 1)
    assert True in phases


def test_steam_warms_water_by_the_heat_it_gives_off():
    """Water at 20 °C and 1 atm with saturated steam: (h_g − h_out) m_steam = (h_out − h_f) m_water. Saturation table of
    Bairaktarova, Thermodynamics (Virginia Tech, pressbooks.pub/thermo), kJ/kg: 83.91 at 20 °C, 419.17 and 2675.6 at 100 °C (0.1014 MPa)."""
    M = 0.018015268
    for steam in (0.05, 0.1, 0.2):
        water = 1 - steam
        feeds = [state({"water": 1.0}, T=293.15, F=water / M),
                 {k: v for k, v in state({"water": 1.0}, F=steam / M, vapor_fraction=q(1.0)).items() if k != "temperature"}]
        out = solve(mixer(feeds, ("water",), "IAPWS97"))["streams"]["OUT"]
        h = 83.91 * water + 2675.6 * steam
        if h > 419.17:
            assert out["vapor_fraction"]["value"] == pytest.approx((h - 419.17) / (2675.6 - 419.17), abs=2e-4)
        else:
            assert out["molar_enthalpy"]["value"] / M / 1000 == pytest.approx(h, abs=0.2)


def test_an_empty_inlet_and_the_order_of_the_inlets():
    a, b = state({"benzene": 0.9, "toluene": 0.1}, T=320.0, F=5.0), state({"benzene": 0.2, "toluene": 0.8}, T=380.0, F=8.0)
    empty = state({"benzene": 0.5, "toluene": 0.5}, T=350.0, F=0.0)
    ab, ba, three = (solve(mixer(f, ("benzene", "toluene"), "PR"))["streams"]["OUT"] for f in ([a, b], [b, a], [a, b, empty]))
    for other in (ba, three):
        for name in ("temperature", "molar_flow", "vapor_fraction", "enthalpy_flow"):
            assert other[name]["value"] == pytest.approx(ab[name]["value"], rel=1e-9)


def test_equal_streams_stay_as_they_are():
    s = state({"benzene": 0.4, "toluene": 0.6}, T=371.0)
    r = solve(mixer([s, s, s], ("benzene", "toluene"), "PR"))["streams"]
    assert r["OUT"]["molar_flow"]["value"] == pytest.approx(30.0)
    for name in ("temperature", "vapor_fraction", "molar_enthalpy", "molar_entropy"):
        assert r["OUT"][name]["value"] == pytest.approx(r["S0"][name]["value"], rel=1e-8)


# ---------------------------------------------------------------- splitters (T955)

def splitter(shares, s, package="PR"):
    """The last outlet has no share: it takes the rest."""
    n = len(shares) + 1
    units = [{"id": "F", "type": "feed"}, {"id": "T", "type": "splitter", "specs": {f"split_out{k + 1}": q(v) for k, v in enumerate(shares)}},
             *({"id": f"P{k + 1}", "type": "product"} for k in range(n))]
    streams = [link("IN", "F", "out", "T", "in", s), *(link(f"S{k + 1}", "T", f"out{k + 1}", f"P{k + 1}", "in") for k in range(n))]
    return document(("benzene", "toluene"), units, streams, package)


def test_shares_of_flow_mass_and_enthalpy():
    rng = random.Random(2)
    for _ in range(6):
        a, b = rng.uniform(0, 0.5), rng.uniform(0, 0.5)
        r = solve(splitter([a, b], state({"benzene": 0.5, "toluene": 0.5}, T=rng.uniform(300, 420), F=rng.uniform(1, 100))))["streams"]
        for sid, share in (("S1", a), ("S2", b), ("S3", 1 - a - b)):
            for name in ("molar_flow", "mass_flow", "enthalpy_flow"):
                assert r[sid][name]["value"] == pytest.approx(share * r["IN"][name]["value"], rel=1e-9)


def test_every_outlet_has_the_state_of_the_inlet():
    r = solve(splitter([0.2, 0.7], state({"benzene": 0.5, "toluene": 0.5}, T=370.0)))["streams"]
    assert 0 < r["IN"]["vapor_fraction"]["value"] < 1
    for sid in ("S1", "S2", "S3"):
        assert r[sid]["mole_fractions"] == pytest.approx(r["IN"]["mole_fractions"], abs=1e-12)
        for name in ("temperature", "pressure", "vapor_fraction", "molar_enthalpy", "molar_entropy", "density"):
            assert r[sid][name]["value"] == pytest.approx(r["IN"][name]["value"], rel=1e-9)


@pytest.mark.parametrize("share", [0.0, 1.0])
def test_nothing_and_everything(share):
    r = solve(splitter([share], state({"benzene": 0.5, "toluene": 0.5})))["streams"]
    assert r["S1"]["molar_flow"]["value"] == pytest.approx(10 * share, abs=1e-12)
    assert r["S2"]["molar_flow"]["value"] == pytest.approx(10 * (1 - share), abs=1e-12)


@pytest.mark.parametrize("shares", [[0.7, 0.4], [-0.1, 0.5]])
def test_shares_that_cannot_be(shares):
    assert errors(splitter(shares, state({"benzene": 0.5, "toluene": 0.5}))) == ["invalid_split"]


def test_two_splitters_in_a_row_multiply_and_a_mixer_undoes_them():
    s = state({"benzene": 0.3, "toluene": 0.7}, T=372.0, F=40.0)
    units = [{"id": "F", "type": "feed"}, {"id": "A", "type": "splitter", "specs": {"split_out1": q(0.3)}},
             {"id": "B", "type": "splitter", "specs": {"split_out1": q(0.25)}}, {"id": "M", "type": "mixer"}, {"id": "P", "type": "product"}]
    streams = [link("S0", "F", "out", "A", "in", s), link("S1", "A", "out1", "B", "in"), link("S2", "A", "out2", "M", "in1"),
               link("S3", "B", "out1", "M", "in2"), link("S4", "B", "out2", "M", "in3"), link("S5", "M", "out", "P", "in")]
    r = solve(document(("benzene", "toluene"), units, streams, "PR"))["streams"]
    assert r["S3"]["molar_flow"]["value"] == pytest.approx(40 * 0.3 * 0.25)
    for name in ("temperature", "molar_flow", "vapor_fraction", "enthalpy_flow"):
        assert r["S5"][name]["value"] == pytest.approx(r["S0"][name]["value"], rel=1e-8)


# ---------------------------------------------------------------- closure and signs (T956)

@pytest.mark.parametrize("T_out", [500.0, 250.0])
def test_heat_added_is_positive_and_removed_is_negative(T_out):
    units = [{"id": "F", "type": "feed"}, {"id": "E", "type": "heater", "specs": {"temperature": q(T_out, "K")}}, {"id": "P", "type": "product"}]
    r = solve(document(("argon",), units, [link("S1", "F", "out", "E", "in", state({"argon": 1.0}, T=350.0)), link("S2", "E", "out", "P", "in")]))
    duty = 10 * CP * (T_out - 350)
    assert r["units"]["E"]["duty"]["value"] == pytest.approx(duty, rel=1e-4)
    balance = r["balance"]["units"]["E"]
    assert balance["heat"]["value"] == pytest.approx(duty, rel=1e-4) and balance["work"]["value"] == 0
    assert r["balance"]["overall"]["enthalpy_out"]["value"] - r["balance"]["overall"]["enthalpy_in"]["value"] == pytest.approx(duty, rel=1e-4)


def test_balance_of_a_reaction_by_hand():
    """2 H2 + O2 -> 2 H2O: 1 mol/s of O2 in, 40 % of the hydrogen reacts; enthalpy of formation of steam at 298.15 K −241.826 kJ/mol
    (CODATA key values) and equal temperatures of 298.15 K make the duty 0.8 × −241.826 kW."""
    names = {"hydrogen": "1333-74-0", "oxygen": "7782-44-7", "steam": "7732-18-5"}
    doc = document((), [{"id": "F", "type": "feed"}, {"id": "R", "type": "conversion_reactor", "specs": {"temperature": q(298.15, "K")}, "options": {
        "reactions": [{"stoichiometry": {"hydrogen": -2, "oxygen": -1, "steam": 2}, "key": "hydrogen", "conversion": 0.4}]}}, {"id": "P", "type": "product"}],
        [link("S1", "F", "out", "R", "in", state({"hydrogen": 0.02, "oxygen": 0.98}, T=298.15, P=1e4, F=100.0)), link("S2", "R", "out", "P", "in")])
    doc["components"] = [{"id": k, "name": k, "cas": v} for k, v in names.items()]
    r = solve(doc)  # 0.8 % of steam at 0.1 bar stays a gas
    generated = {c: v["generated"]["value"] for c, v in r["balance"]["components"].items()}
    assert generated == pytest.approx({"hydrogen": -0.8, "oxygen": -0.4, "steam": 0.8}, abs=1e-9)
    assert r["units"]["R"]["duty"]["value"] == pytest.approx(-0.8 * 241826, rel=1e-3)
    assert abs(r["balance"]["overall"]["mass_error"]["value"]) < 1e-6


# ---------------------------------------------------------------- units of measurement (T974)

def test_one_drum_in_three_systems_of_units():
    """The same feed and drum written in SI, in metric and in English units. Factors by definition: 1 lb = 0.45359237 kg, °F = 1.8 K − 459.67."""
    values = {"SI": (("K", 350.0, 368.15), ("Pa", 101325.0), ("mol/s", 100.0)), "metric": (("degC", 76.85, 95.0), ("bar", 1.01325), ("kmol/h", 360.0)),
              "English": (("degF", 170.33, 203.0), ("atm", 1.0), ("lbmol/h", 100 * 3600 / 453.59237))}
    si = lambda unit, v: v * _UNITS[unit][0] + _UNITS[unit][1]  # noqa: E731
    flows = []
    for temperatures, pressure, flow in values.values():
        doc = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
        s = doc["streams"][0]["state"]
        s.update(temperature=q(si(temperatures[0], temperatures[1]), "K"), pressure=q(si(*pressure), "Pa"), molar_flow=q(si(*flow), "mol/s"))
        doc["units"][1]["specs"]["temperature"] = q(si(temperatures[0], temperatures[2]), "K")
        flows.append(solve(doc)["streams"]["S2"]["molar_flow"]["value"])
    assert flows[1] == pytest.approx(flows[0], rel=1e-9) and flows[2] == pytest.approx(flows[0], rel=1e-9)


@pytest.mark.parametrize("unit, value, si", [
    ("degF", 212.0, 373.15), ("degF", -459.67, 0.0), ("lbmol/h", 1.0, 0.45359237 * 1000 / 3600), ("hp", 1.0, 550 * 0.45359237 * 9.80665 * 0.3048),
    ("MMBtu/h", 1.0, 1e6 * 1055.05585262 / 3600), ("atm", 1.0, 101325.0), ("t/h", 3.6, 1.0), ("kmol/h", 3.6, 1.0), ("m3/h", 3600.0, 1.0), ("ppm", 1e6, 1.0)])
def test_factors_by_their_definitions(unit, value, si):
    factor, offset = _UNITS[unit]
    assert value * factor + offset == pytest.approx(si, rel=1e-8, abs=1e-9)


# ---------------------------------------------------------------- explanations use only numbers of the run (T991)

def numbers(tree):
    if isinstance(tree, dict):
        return set().union(*map(numbers, tree.values())) if tree else set()
    if isinstance(tree, list):
        return set().union(*map(numbers, tree)) if tree else set()
    return {tree} if isinstance(tree, (int, float)) and not isinstance(tree, bool) else set()


@pytest.mark.parametrize("name", ["flash-drum", "hda-recycle-loop", "benzene-toluene-column", "toluene-cooler-shell-and-tube"])
def test_an_explanation_has_no_number_of_its_own(name):
    run = runtime.simulate(json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8")))
    report = explain(run)
    assert report["status"] == "converged" and any(u["findings"] for u in report["units"].values())
    traces = run["document"]["results"]["traces"]
    for uid, unit in report["units"].items():
        assert numbers(unit["steps"]) <= numbers(traces.get(uid, {}))
        for finding in unit["findings"]:
            value = unit["steps"][finding["step"]]["values"][finding["quantity"]]["value"]
            assert value in numbers(traces[uid])
            if finding["key"] in ("heat_added", "heat_removed"):
                assert (value > 0) == (finding["key"] == "heat_added")
    assert numbers([{k: v for k, v in d.items() if k != "issue"} for d in report["diagnostics"]]) == set()


def test_a_failed_run_is_explained_without_any_result():
    doc = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    del doc["units"][1]["specs"]["temperature"]
    report = explain(runtime.simulate(doc))
    assert report["status"] == "failed" and report["units"] == {}
    assert report["diagnostics"][0]["issue"]["code"] == "missing_spec" and report["diagnostics"][0]["checks"]


# ---------------------------------------------------------------- the runner keeps failures (T992)

LABEL = {"en": "Vapour", "tr": "Buhar"}


def flash_case(reference=43.0, tolerance=0.05, **more):
    check = {"label": LABEL, "path": "streams.S2.molar_flow", "reference": reference, "unit": "mol/s", "tolerance": tolerance, **more}
    return {"id": "x", "kind": "flowsheet", "example": "flash-drum.opd.json", "checks": [check]}


def flash_example():
    return json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def test_a_case_that_does_not_converge_fails_with_its_reason():
    doc = flash_example()
    doc["units"][1]["specs"]["pressure"] = q(-1.0, "Pa")
    answer = benchmark(doc, flash_case())
    assert answer["status"] == "fail" and answer["error"] and not answer["rows"]
    s = state({"benzene": 0.5, "toluene": 0.5})
    loop = document(("benzene", "toluene"), [{"id": "F", "type": "feed"}, {"id": "M", "type": "mixer"}, {"id": "T", "type": "splitter", "specs": {
        "split_back": q(1.0)}}, {"id": "P", "type": "product"}], [link("S1", "F", "out", "M", "in1", s), link("S2", "M", "out", "T", "in"),
                                                                  link("S3", "T", "back", "M", "in2"), link("S4", "T", "out", "P", "in")])
    answer = benchmark(loop, flash_case())  # everything returns: no steady state
    assert answer["status"] == "fail" and "recycle_not_converged" in answer["error"]


@pytest.mark.parametrize("change, part", [
    ({"path": "streams.S99.molar_flow"}, "S99"), ({"path": "streams.S2.mole_fractions"}, "not a number"), ({"reference": None}, ""), ({"unit": "furlong"}, "")])
def test_a_check_without_a_usable_reference_is_not_passed(change, part):
    try:
        answer = benchmark(flash_example(), flash_case(**change))
    except (TypeError, KeyError):
        return  # a case file that is not complete does not run at all
    assert answer["status"] == "fail" and part in (answer["error"] or "")


def test_a_deviation_is_never_rounded_away():
    """Just inside and just outside the limit; a gap note does not turn a miss into a pass, and a note that is not needed is reported."""
    value = benchmark(flash_example(), flash_case())["rows"][0]["value"]
    status = lambda reference, **more: benchmark(flash_example(), flash_case(reference, 0.01, **more))["status"]  # noqa: E731
    assert status(value / 1.0099) == "pass" and status(value / 1.0101) == "fail"
    note = {"en": "known", "tr": "biliniyor"}
    assert status(value / 1.05, gap=note) == "gap" and status(value, gap=note) == "closed"


# ---------------------------------------------------------------- blocks of units (T993)

LOOP = json.loads((ROOT / "examples" / "hda-recycle-loop.opd.json").read_text(encoding="utf-8"))


def values(results, rename=lambda s: s):
    return {(rename(sid), k): v["value"] for sid, s in results["streams"].items() for k, v in s.items() if isinstance(v, dict) and "value" in v}


def test_blocks_are_drawing_only():
    """Units in a block and in a block inside it: the solver sees the same flowsheet and gives the same digits."""
    ids = [u["id"] for u in LOOP["units"] if u["type"] not in ("feed", "product")]
    nested = copy.deepcopy(LOOP)
    nested["subflowsheets"] = [{"id": "loop", "name": "Loop", "units": ids[:3], "at": {"x": 0, "y": 0}},
                               {"id": "inner", "name": "Inner", "units": ids[3:], "parent": "loop", "at": {"x": 0, "y": 0}}]
    jsonschema.validate(nested, json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8")))
    result = ENGINE.simulate(nested)
    assert result.converged and result.document["subflowsheets"] == nested["subflowsheets"]
    assert values(result.document["results"]) == values(solve(LOOP))


def copied(doc, tag):
    """What pasting a block does: every unit and stream again under another name."""
    doc = copy.deepcopy(doc)
    for u in doc["units"]:
        u["id"] += tag
    for s in doc["streams"]:
        s["id"] += tag
        s["from"]["unit"] += tag
        s["to"]["unit"] += tag
    return doc


def test_a_copied_loop_beside_the_first_gives_the_same_numbers():
    twin = copied(LOOP, "-b")
    both = {**copy.deepcopy(LOOP), "units": LOOP["units"] + twin["units"], "streams": LOOP["streams"] + twin["streams"], "layout": {}}
    alone, r = values(solve(LOOP)), solve(both)
    for (sid, name), value in alone.items():
        for tag in ("", "-b"):
            assert r["streams"][sid + tag][name]["value"] == pytest.approx(value, rel=1e-5, abs=1e-6 if name != "enthalpy_flow" else 5.0), (sid + tag, name)


def test_a_copied_block_in_series_works_on_what_the_first_one_leaves():
    """Compressor and cooler of argon twice in a row: both see 300 K, so the same ratio needs the same power."""
    stage = lambda k, P: [{"id": f"C{k}", "type": "compressor", "specs": {"pressure": q(P, "Pa"), "efficiency": q(0.75)}},  # noqa: E731
                          {"id": f"E{k}", "type": "heater", "specs": {"temperature": q(300.0, "K")}}]
    doc = document(("argon",), [{"id": "F", "type": "feed"}, *stage(1, 2e5), *stage(2, 4e5), {"id": "P", "type": "product"}],
                   [link("S0", "F", "out", "C1", "in", state({"argon": 1.0}, P=1e5)), link("S1", "C1", "out", "E1", "in"), link("S2", "E1", "out", "C2", "in"),
                    link("S3", "C2", "out", "E2", "in"), link("S4", "E2", "out", "P", "in")])
    doc["subflowsheets"] = [{"id": f"stage{k}", "name": f"Stage {k}", "units": [f"C{k}", f"E{k}"], "at": {"x": 0, "y": 0}} for k in (1, 2)]
    units = solve(doc)["units"]
    power = 10 * CP * 300 * (2 ** 0.4 - 1) / 0.75
    for k in (1, 2):
        assert units[f"C{k}"]["power"]["value"] == pytest.approx(power, rel=1e-4)
        assert units[f"E{k}"]["duty"]["value"] == pytest.approx(-power, rel=1e-4)


def test_streams_across_the_boundary_close_the_balance_of_a_block():
    r = solve(LOOP)
    inside = {u["id"] for u in LOOP["units"] if u["type"] not in ("feed", "product")}
    inside -= {next(iter(sorted(inside)))}  # leave one unit outside, so that a recycle crosses the boundary
    net = {}
    crossing = 0
    for s in LOOP["streams"]:
        sign = (s["to"]["unit"] in inside) - (s["from"]["unit"] in inside)
        crossing += abs(sign)
        net["mass"] = net.get("mass", 0.0) + sign * r["streams"][s["id"]]["mass_flow"]["value"]
        net["size"] = net.get("size", 0.0) + abs(sign) * r["streams"][s["id"]]["mass_flow"]["value"]
    assert crossing >= 4 and abs(net["mass"]) < 1e-5 * net["size"]
    assert not math.isnan(net["mass"])
