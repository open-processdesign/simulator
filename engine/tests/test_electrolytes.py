"""Electrolyte solutions (T187): Pitzer's model against printed measurements and against itself."""

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from opd_engine.adapters.pitzer import MW_WATER, Pitzer, UnbalancedCharge, debye_huckel_slope, equilibrate
from opd_engine.electrolytes import SUBSTANCES
from opd_engine.runtime import electrolytes, electrolytes_json


def ask(kind, *substances, T=298.15, **more):
    result = electrolytes({"type": kind, "temperature": T, "substances": [{"formula": f, "molality": m} for f, m in substances], **more})
    assert result["ok"], result["issues"]
    return result


def value(result, key):
    return result["values"][key]["value"]


def test_debye_huckel_slope():
    assert debye_huckel_slope(298.15) == pytest.approx(0.3915, abs=5e-4)  # Pitzer (1991)
    assert debye_huckel_slope(373.15) == pytest.approx(0.460, abs=2e-3)


# Mean activity coefficients at 25 °C: Robinson & Stokes, Electrolyte Solutions (1959), appendix 8.10
@pytest.mark.parametrize("formula, m, gamma, tolerance", [
    ("NaCl", 0.1, 0.778, 0.01), ("NaCl", 1, 0.657, 0.01), ("NaCl", 6, 0.986, 0.01), ("KCl", 1, 0.604, 0.01), ("KCl", 4, 0.577, 0.01),
    ("HCl", 1, 0.809, 0.01), ("NaOH", 1, 0.677, 0.02), ("CaCl2", 1, 0.500, 0.02), ("MgCl2", 1, 0.569, 0.02), ("Na2SO4", 1, 0.201, 0.03),
    ("KNO3", 1, 0.443, 0.02), ("NaNO3", 1, 0.548, 0.02), ("NH4Cl", 1, 0.603, 0.02), ("KBr", 1, 0.617, 0.02), ("HNO3", 3, 0.909, 0.04),
    ("H2SO4", 1, 0.130, 0.12),
])
def test_mean_activity_coefficients(formula, m, gamma, tolerance):
    result = electrolytes({"type": "activity", "temperature": 298.15, "substances": [{"formula": formula, "molality": m}]})
    assert value(result, "mean_activity_coefficient") == pytest.approx(gamma, rel=tolerance)


@pytest.mark.parametrize("m, phi", [(0.1, 0.606), (0.5, 0.522), (1, 0.525), (2, 0.678)])
def test_osmotic_coefficient_of_magnesium_sulfate(m, phi):
    """The tables' γ of 2–2 salts rests on an assumed value at 0.1 mol/kg, their φ does not."""
    assert value(ask("activity", ("MgSO4", m)), "osmotic_coefficient") == pytest.approx(phi, rel=0.03)


def test_gibbs_duhem():
    """Σ m d ln a = −55.5 d ln a_w along any path: the two answers of the model belong to one Gibbs energy."""
    names = ["Na+", "K+", "Mg+2", "Ca+2", "Cl-", "SO4-2", "HCO3-", "CO2"]
    m = np.array([1.2, 0.5, 0.8, 0.02, 2.4, 0.42, 0.1, 0.1])
    model = Pitzer(names, 310.0)
    for direction in (m, np.array([1, 0, 0, 0, 1, 0, 0, 0.0]), np.array([0, 0, 1, 0, 0, 1, 0, 0.0]), np.array([0, 0, 0, 0, 0, 0, 0, 1.0])):
        h = 1e-5
        high, low = model.ln_activity(m + h * direction), model.ln_activity(m - h * direction)
        assert float(m @ (high[0] - low[0])) == pytest.approx(-(high[1] - low[1]) / MW_WATER, rel=1e-6)


# g of water-free salt in 100 g of water (CRC Handbook); the constants of these salts are not fitted to it
@pytest.mark.parametrize("formula, mass, T, grams, solid", [
    ("NaCl", 58.443, 298.15, 36.0, "Halite"), ("NaCl", 58.443, 373.15, 39.0, "Halite"), ("KCl", 74.551, 298.15, 35.5, "Sylvite"),
    ("KCl", 74.551, 353.15, 51.3, "Sylvite"), ("NaNO3", 84.994, 298.15, 91.2, "Nitratine"), ("Na2SO4", 142.04, 293.15, 19.2, "Mirabilite"),
    ("Na2SO4", 142.04, 333.15, 45.3, "Thenardite"), ("MgCl2", 95.211, 298.15, 56.0, "Bischofite"), ("MgSO4", 120.366, 298.15, 35.7, "Epsomite"),
    ("CaSO4", 136.14, 298.15, 0.208, "Gypsum"),
])
def test_solubility_against_the_handbook(formula, mass, T, grams, solid):
    result = ask("solubility", (formula, 0.001), T=T, end_temperature=T + 2)
    column = next(c for k, c in result["columns"].items() if k.startswith("solubility"))
    assert solid in column["label"]
    assert column["values"][0] * mass / 10 == pytest.approx(grams, rel=0.04)


@pytest.mark.parametrize("formula, mass, T, grams", [
    ("KNO3", 101.103, 293.15, 31.66), ("KBr", 119.002, 298.15, 67.8), ("NH4Cl", 53.491, 298.15, 39.5), ("(NH4)2SO4", 132.14, 298.15, 76.4),
    ("K2SO4", 174.26, 298.15, 12.0), ("Na2CO3", 105.988, 293.15, 21.4), ("NaBr", 102.894, 298.15, 94.6), ("Ca(NO3)2", 164.088, 298.15, 144),
])
def test_solubility_fitted(formula, mass, T, grams):
    result = ask("solubility", (formula, 0.001), T=T, end_temperature=T + 2)
    column = next(c for k, c in result["columns"].items() if k.startswith("solubility"))
    assert column["values"][0] * mass / 10 == pytest.approx(grams, rel=0.06)


def test_common_ion_and_salting_in():
    def gypsum(*others):
        columns = ask("solubility", ("CaSO4", 0.001), *others, end_temperature=300.15)["columns"]
        return next(c for k, c in columns.items() if k.startswith("solubility"))["values"][0]

    assert gypsum(("Na2SO4", 0.1)) < gypsum() < gypsum(("NaCl", 2))
    assert gypsum(("NaCl", 2)) == pytest.approx(0.053, rel=0.08)  # Marshall & Slusher (1966)


def test_freezing_and_boiling():
    one = ask("activity", ("NaCl", 1))
    assert value(one, "freezing_point") - 273.15 == pytest.approx(-3.37, abs=0.05)  # CRC Handbook
    assert value(one, "density") == pytest.approx(1036, rel=2e-3)
    assert value(one, "specific_heat") == pytest.approx(3910, rel=0.01)
    assert value(ask("activity", ("CaCl2", 1)), "freezing_point") - 273.15 == pytest.approx(-5.85, abs=0.35)
    brine = ask("activity", ("NaCl", 6.7), T=373.15)
    assert value(brine, "boiling_point") - 373.13 == pytest.approx(8.7, abs=0.4)  # saturated brine boils at 108.7 °C


@pytest.mark.parametrize("substances, pH, tolerance", [
    ([("HCl", 0.1)], 1.10, 0.03), ([("NaOH", 0.1)], 12.88, 0.05), ([("NH3", 0.1)], 11.12, 0.05), ([("NaHCO3", 0.025), ("Na2CO3", 0.025)], 10.012, 0.03),  # the last: NIST buffer
    ([("CO2", 0.034)], 3.91, 0.05), ([("CO2", 0.02), ("NaHCO3", 0.02)], 6.29, 0.05), ([("Na2CO3", 0.1)], 11.3, 0.3),
])
def test_ph(substances, pH, tolerance):
    assert value(ask("activity", *substances), "ph") == pytest.approx(pH, abs=tolerance)


SEA = [("NaCl", 0.4263), ("MgCl2", 0.0547), ("Na2SO4", 0.0293), ("CaCl2", 0.0107), ("KCl", 0.0106), ("NaHCO3", 0.0021)]


def test_seawater_evaporates_in_the_known_order():
    result = ask("evaporation", *SEA)
    share, columns = result["columns"]["evaporated"]["values"], result["columns"].values()

    def first(solid):
        column = next(c for c in columns if solid in c.get("label", ""))
        return 1 / (1 - share[next(k for k, v in enumerate(column["values"]) if v)])

    assert first("Calcite") < first("Gypsum") < first("Halite") < first("Epsomite")
    assert first("Gypsum") == pytest.approx(3.3, abs=0.4)  # concentration factors of salt works
    assert first("Halite") == pytest.approx(10.5, abs=1.2)


def test_amounts_are_kept():
    amounts = {"Na+": 8.0, "K+": 3.0, "Mg+2": 1.0, "Cl-": 11.0, "SO4-2": 1.0}
    s = equilibrate(amounts, 1.0, 298.15)
    assert len(s.solids) >= 2
    from opd_engine.adapters.pitzer import in_masters, solid_in_masters
    total: dict[str, float] = {}
    for name, m in zip(s.names, s.molality):
        for ion, k in in_masters(name).items():
            total[ion] = total.get(ion, 0) + k * m * s.water
    for name, n in s.solids.items():
        for ion, k in solid_in_masters(name).items():
            total[ion] = total.get(ion, 0) + k * n
    for ion, n in amounts.items():
        assert total[ion] == pytest.approx(n, rel=1e-8)
    assert total["H+"] == pytest.approx(0, abs=1e-9)
    assert s.water / MW_WATER + total["H2O"] == pytest.approx(1 / MW_WATER, rel=1e-9)
    assert all(abs(s.saturation[n]) < 1e-6 for n in s.solids)
    with pytest.raises(UnbalancedCharge):
        equilibrate({"Na+": 1.0}, 1.0, 298.15)


def test_cooling_crystallisation():
    column = ask("temperature", ("KNO3", 5), ("NaCl", 1), T=333.15, end_temperature=283.15)["columns"]["solid_0"]
    assert "Niter" in column["label"] and column["values"][0] == 0 and column["values"][-1] > 2.5
    assert column["values"] == sorted(column["values"])


def test_every_substance_works_and_is_offered():
    text = (Path(__file__).parents[2] / "web/src/analysis/ElectrolyteTool.tsx").read_text(encoding="utf-8")
    offered = re.findall(r'"([^"]+)"', re.search(r"SUBSTANCES = \[(.*?)\]", text, re.S)[1])
    assert len(offered) > 45 and set(offered) <= set(SUBSTANCES)
    for formula in offered:
        s = equilibrate({ion: 0.5 * n for ion, n in SUBSTANCES[formula].items()}, 1.0, 298.15)
        assert math.isfinite(s.pH) and s.ln_water < 0, formula


def test_messages():
    def code(**request):
        result = electrolytes({"type": "activity", "temperature": 298.15, "substances": [{"formula": "NaCl", "molality": 1}], **request})
        assert not result["ok"]
        return result["issues"][0]["code"]

    assert code(type="other") == "invalid_option"
    assert code(substances=[{"formula": "XYZ", "molality": 1}]) == "unknown_substance"
    assert code(substances=[]) == "missing_spec"
    assert code(substances=[{"formula": "NaCl", "molality": 0}]) == "out_of_range"
    assert code(temperature=600) == "out_of_range"
    assert code(substances=[{"formula": "Ca(NO3)2", "molality": 14}]) == "electrolyte_failed"  # its hydrate would bind all the water
    warm = ask("solubility", ("KNO3", 1), T=283.15, end_temperature=323.15)
    assert "electrolyte_only_25" in {i["code"] for i in warm["issues"]}
    assert json.loads(electrolytes_json(json.dumps({"type": "activity", "temperature": 298.15, "substances": [{"formula": "KCl", "molality": 1}]})))["ok"]
