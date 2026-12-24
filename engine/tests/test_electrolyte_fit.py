"""Electrolyte and amine parameters from measurements (T346, T349)."""

import json
import math
import random
from dataclasses import asdict

import numpy as np
import pytest

from opd_engine.adapters.pitzer import MW_WATER, Pitzer, charge
from opd_engine.calc import run
from opd_engine.calc.acid_gas import MDEA_POINTS
from opd_engine.calc.electrolyte_fit import nrtl, pitzer_terms
from opd_engine.data.electrolytes import PAIRS
from opd_engine.data.hamer_wu import HAMER_WU, MOLALITIES
from opd_engine.electrolyte_nrtl import _DEFAULT, electrolyte_nrtl
from opd_engine.electrolytes import SUBSTANCES


def fit(ok=True, **request):
    a = run("electrolyte_fit", None, request)
    json.dumps(a, allow_nan=False, default=asdict)
    assert a["ok"] is ok, a["issues"]
    return a


def rows(formula):
    osmotic, activity = HAMER_WU[formula]
    return [{"molality": m, "osmotic_coefficient": p, "activity_coefficient": g} for m, p, g in zip(MOLALITIES, osmotic, activity) if p is not None]


def best(a):
    return [row[1] for row in a["tables"]["parameters"]["rows"]]


def codes(a):
    return [i.code for i in a["issues"]]


@pytest.mark.parametrize("formula", HAMER_WU)
def test_built_in_parameters_against_the_tables(formula):
    """The parameters of `electrolyte_nrtl` reproduce Hamer and Wu, and all but the published ones are the fit itself."""
    a = fit(kind="nrtl", formula=formula, measurements=rows(formula))
    forward, reverse, largest = _DEFAULT[formula]
    assert best(a) == pytest.approx([forward, reverse], abs=0.08 if formula in ("NaCl", "KCl") else 1e-3)
    assert largest == max(r["molality"] for r in rows(formula))
    for r in rows(formula):
        phi, ln_gamma = nrtl(formula, 298.15, r["molality"], (forward, reverse))
        assert phi == pytest.approx(r["osmotic_coefficient"], rel=0.07) and math.exp(ln_gamma) == pytest.approx(r["activity_coefficient"], rel=0.11)


@pytest.mark.parametrize("formula", ["NaOH", "KBr", "LiCl", "NaBr", "HCl"])
def test_new_salts_against_the_pitzer_model(formula):
    """Pitzer parameters of PHREEQC's file, another fit to measurements, at 1 and 2 mol/kg."""
    for m in (1.0, 2.0):
        r = electrolyte_nrtl({"substances": [{"formula": formula, "molality": m}]})
        model = Pitzer(list(SUBSTANCES[formula]), 298.15)
        ln_gamma, ln_water = model.ln_gamma(np.array([m, m]))
        assert r["mean_activity_coefficients"][formula]["molality"] == pytest.approx(math.exp(ln_gamma.mean()), rel=0.06)
        assert r["osmotic_coefficient"] == pytest.approx(-ln_water / (2 * MW_WATER * m), rel=0.06)


def test_pitzer_parameters_of_sodium_chloride():
    """Pitzer and Mayorga (1973), table I: 0.0765, 0.2664, 0.00127."""
    assert best(fit(kind="pitzer", formula="NaCl", measurements=rows("NaCl"))) == pytest.approx([0.0765, 0.2664, 0.00127], abs=0.006)


@pytest.mark.parametrize("kind,formula,true", [("nrtl", "NaCl", (9.0, -4.6)), ("nrtl", "CaCl2", (10.5, -5.2)), ("pitzer", "MgCl2", (0.35, 1.65, 0.006)), ("pitzer", "Na2SO4", (0.02, 1.1, 0.005))])
def test_finds_the_parameters_that_made_the_points(kind, formula, true):
    rnd, points, noise = random.Random(3), [], 1e-3
    for m in (0.1, 0.3, 0.7, 1.0, 1.5, 2.0, 2.5, 3.0):
        phi, ln_gamma = nrtl(formula, 298.15, m, true) if kind == "nrtl" else [t[0] + sum(a * b for a, b in zip(t[1:], true)) for t in pitzer_terms(formula, 298.15, m)]
        points.append((m, phi, ln_gamma))
    exact = fit(kind=kind, formula=formula, measurements=[{"molality": m, "osmotic_coefficient": p, "activity_coefficient": math.exp(g)} for m, p, g in points])
    assert best(exact) == pytest.approx(true, rel=1e-4)
    a = fit(kind=kind, formula=formula, measurements=[{"molality": m, "osmotic_coefficient": p + rnd.gauss(0, noise), "activity_coefficient": math.exp(g + rnd.gauss(0, noise))} for m, p, g in points])
    for (_, value, half, low, high), wanted in zip(a["tables"]["parameters"]["rows"], true):
        assert low < value < high and abs(value - wanted) < 2 * half < 0.2 * abs(wanted) + 0.2


def test_osmotic_and_activity_coefficients_of_the_pitzer_terms_agree():
    """Gibbs–Duhem: d(m φ) = m d ln γ + dm for every term."""
    for formula in ("NaCl", "CaCl2", "K2SO4"):
        m, d = 1.3, 1e-4
        (p1, g1), (p2, g2) = pitzer_terms(formula, 298.15, m - d), pitzer_terms(formula, 298.15, m + d)
        for k in range(4):
            assert ((m + d) * p2[k] - (m - d) * p1[k]) / (2 * d) - (1 if k == 0 else 0) == pytest.approx(m * (g2[k] - g1[k]) / (2 * d), abs=1e-6)


def test_the_interval_holds_the_truth_about_nineteen_times_in_twenty():
    rnd, hits, true = random.Random(11), 0, (0.08, 0.27, 0.001)
    grid = (0.1, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
    clean = {m: pitzer_terms("NaCl", 298.15, m)[0] for m in grid}
    for _ in range(300):
        a = fit(kind="pitzer", formula="NaCl", measurements=[{"molality": m, "osmotic_coefficient": t[0] + sum(a * b for a, b in zip(t[1:], true)) + rnd.gauss(0, 0.003)} for m, t in clean.items()])
        hits += a["tables"]["parameters"]["rows"][0][3] < true[0] < a["tables"]["parameters"]["rows"][0][4]
    assert 270 <= hits <= 297


def test_constant_of_an_amine():
    a = fit(kind="amine", pressures=[{"temperature": T, "strength": 1000 * s, "loading": x, "co2_pressure": p} for T, s, x, p in MDEA_POINTS])
    assert best(a) == pytest.approx([-5.6531177, -4398.5524], rel=1e-5)  # the constant that `amine_sweetening` uses
    assert all(abs(row[4]) < 0.35 for row in a["tables"]["residuals"]["rows"])


@pytest.mark.parametrize("request_,code", [
    ({"kind": "nrtl", "formula": "NaCl", "measurements": [{"molality": 1.0, "osmotic_coefficient": 0.94}]}, "electrolyte_fit_points"),
    ({"kind": "pitzer", "formula": "MgSO4", "measurements": [{"molality": 1.0, "osmotic_coefficient": 0.5}]}, "electrolyte_fit_valence"),
    ({"kind": "nrtl", "formula": "NaHCO3", "measurements": [{"molality": 1.0, "osmotic_coefficient": 0.8}]}, "electrolyte_fit_weak"),
    ({"kind": "nrtl", "formula": "XYZ", "measurements": [{"molality": 1.0, "osmotic_coefficient": 0.8}]}, "unknown_substance"),
    ({"kind": "nrtl", "formula": "NaCl"}, "missing_spec"),
    ({"kind": "amine", "pressures": [{"temperature": 313.15, "strength": 4000.0, "loading": 0.3, "co2_pressure": 1e-9}]}, "electrolyte_fit_pressure"),
    ({"kind": "amine", "pressures": [{"temperature": 313.15, "strength": 4000.0, "loading": 0.3, "co2_pressure": 1.3e4}] * 4}, "electrolyte_fit_points"),
])
def test_refuses(request_, code):
    assert codes(fit(False, **request_)) == [code]


def test_says_when_the_solution_is_stronger_than_the_fit():
    def issues(formula, m, **more):
        return [i["code"] for i in electrolyte_nrtl({"substances": [{"formula": formula, "molality": m}], **more})["issues"]]
    assert issues("KNO3", 3.0) == [] and issues("KNO3", 3.5) == ["nrtl_range"] and issues("KNO3", 3.5, tau={"KNO3": [7.6, -3.5]}) == []
    assert not electrolyte_nrtl({"substances": [{"formula": "NaBr", "molality": 1.0}], "temperature": 320.0})["ok"]  # only 25 °C


@pytest.mark.parametrize("formula", ["NaCl", "MgBr2", "K2SO4", "BaCl2"])
def test_pitzer_terms_in_the_general_model(formula):
    """The formulas for one salt give what the model for any mixture gives with the same parameters."""
    ions = SUBSTANCES[formula]
    cation, anion = sorted(ions, key=charge, reverse=True)
    parameters = [column[0] for column in (PAIRS[cation, anion][1], PAIRS[cation, anion][2], PAIRS[cation, anion][4])]
    assert PAIRS[cation, anion][3][0] == 0
    for m in (0.2, 1.0, 1.7):
        ln_gamma, ln_water = Pitzer([cation, anion], 298.15).ln_gamma(np.array([ions[cation] * m, ions[anion] * m]))
        phi, ln_mean = ([t[0] + sum(a * b for a, b in zip(t[1:], parameters)) for t in pitzer_terms(formula, 298.15, m)])
        nu = sum(ions.values())
        assert phi == pytest.approx(-ln_water / (nu * m * MW_WATER), rel=1e-6)
        assert ln_mean == pytest.approx((ions[cation] * ln_gamma[0] + ions[anion] * ln_gamma[1]) / nu, rel=1e-6, abs=1e-8)


def test_pka_of_mdea():
    a = fit(kind="amine", pressures=[{"temperature": T, "strength": 1000 * s, "loading": x, "co2_pressure": p} for T, s, x, p in MDEA_POINTS])
    assert a["values"]["pka_25"]["value"] == pytest.approx((5.6531177 + 4398.5524 / 298.15) / math.log(10), rel=1e-6)
