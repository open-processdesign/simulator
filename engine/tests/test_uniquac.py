"""UNIQUAC (T21) against experimental VLE at 1 atm (same data as the NRTL test)."""

from __future__ import annotations

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime  # noqa: E402

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import test_nrtl as base  # noqa: E402


@pytest.mark.parametrize("x,y,t_c", [(0.10, 0.418, 87.7), (0.30, 0.665, 78.0), (0.50, 0.779, 73.1), (0.80, 0.915, 67.6)])
def test_methanol_water_uniquac_matches_experiment(x, y, t_c):
    T, ys, result = base.bubble(base.MW, {"methanol": x, "water": 1 - x}, package="UNIQUAC")
    assert T == pytest.approx(t_c + 273.15, abs=0.7)
    assert ys["methanol"] == pytest.approx(y, abs=0.02)
    assert not [i for i in result.issues if i.code == "missing_binary_parameter"]


def test_ethanol_water_azeotrope_uniquac():
    T, _, _ = base.bubble(base.EW, {"ethanol": 0.894, "water": 0.106}, package="UNIQUAC")
    assert T == pytest.approx(78.15 + 273.15, abs=0.8)


def test_uniquac_parameter_sources():
    rows = runtime.binary_parameters({"components": base.MW, "thermo": {"package": "UNIQUAC"}})
    assert [(r["i"], r["j"], r["name"], r["source"]) for r in rows] == [
        ("methanol", "water", "uniquac_b", "database"), ("water", "methanol", "uniquac_b", "database")]


def test_uniquac_with_an_absent_component_solves():
    # thermo's UNIQUAC divides by x_i; absent components get a trace in the flash.
    comps = base.MW + [{"id": "ethanol", "name": "Ethanol", "cas": "64-17-5"}]
    T, ys, result = base.bubble(comps, {"methanol": 0.5, "water": 0.5, "ethanol": 0.0}, package="UNIQUAC")
    assert T == pytest.approx(73.1 + 273.15, abs=0.7)


CAS = {"ethanol": "64-17-5", "benzene": "71-43-2", "propanol": "71-23-8", "water": "7732-18-5",
       "ether": "108-20-3", "toluene": "108-88-3", "hexane": "110-54-3"}


def _doc(package, *names):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names], "thermo": {"package": package}}


def _codes(result):
    return [i["code"] for i in result["issues"]]


def test_ethanol_benzene_azeotrope_without_a_liquid_split():
    # 1 atm: 67.9 °C at 0.449 mol ethanol (Gmehling, Azeotropic Data; CRC Handbook). Alkanol r and q, D080.
    r = runtime.diagram(_doc("UNIQUAC", "ethanol", "benzene"), {"type": "txy", "i": "ethanol", "j": "benzene", "pressure": 101325.0})
    assert _codes(r) == [] and len(r["azeotropes"]) == 1
    assert r["azeotropes"][0]["temperature"]["value"] == pytest.approx(341.05, abs=0.6)
    assert r["azeotropes"][0]["x"]["value"] == pytest.approx(0.449, abs=0.02)


@pytest.mark.parametrize("pair", [("ethanol", "toluene"), ("ethanol", "hexane"), ("propanol", "benzene")])
def test_alkanol_pairs_agree_with_wilson(pair):
    request = {"type": "txy", "i": pair[0], "j": pair[1], "pressure": 101325.0, "points": 11}
    u, n = (runtime.diagram(_doc(p, *pair), request)["columns"] for p in ("UNIQUAC", "WILSON"))
    assert u["y"]["values"] == pytest.approx(n["y"]["values"], abs=0.05)
    assert u["bubble"]["values"] == pytest.approx(n["bubble"]["values"], abs=1.5)  # two separate fits


def test_database_parameters_that_disagree_are_flagged():
    request = {"type": "txy", "i": "ether", "j": "water", "pressure": 101325.0, "points": 5}
    doc = _doc("UNIQUAC", "ether", "water")
    assert "uniquac_disagrees" in _codes(runtime.diagram(doc, request))
    # The user's own parameters are not second-guessed.
    doc["thermo"]["binary_parameters"] = [
        {"i": a, "j": b, "name": "uniquac_b", "value": v, "source": "user"}
        for a, b, v in (("ether", "water", -100.0), ("water", "ether", -50.0))]
    assert "uniquac_disagrees" not in _codes(runtime.diagram(doc, request))
