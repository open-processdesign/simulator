"""Mass transfer in random packings (T159J)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import mass_transfer as m
from opd_engine.runtime import hydraulics, simulate

EXAMPLE = Path(__file__).parents[2] / "examples" / "benzene-toluene-rigorous-column.opd.json"
REQUEST = {"unit": "T-1", "internals": "packing", "specific_area": 190.0, "voidage": 0.71, "c1": 32.0, "c2": 7.0, "c3": 1.0,
           "height_from": "rates", "packing_size": 0.025, "critical_tension": 0.061}


@pytest.fixture(scope="module")
def solved():
    return simulate(json.loads(EXAMPLE.read_text()))["document"]


@pytest.mark.parametrize("smiles, rings", [
    ("C1=CC=CC=C1", 1), ("c1ccccc1", 1), ("C1=CC=NC=C1", 1), ("C1CCOC1", 1), ("C1CCCCC1", 0), ("C1CCC=CC1", 0),
    ("C1=CC=C2C=CC=CC2=C1", 2), ("C1=CC=C(C=C1)C1=CC=CC=C1", 2), ("C[C@H](O)C", 0), ("[H][H]", 0), ("O", 0)])
def test_flat_rings(smiles, rings):
    assert m.flat_rings(smiles) == rings


def test_gas_diffusion_is_near_measured_values():
    """In air at 298 K: water 0.26, ethanol 0.135, benzene 0.096 cm²/s."""
    for mass, volume, measured in ((0.018015, 13.1, 0.26), (0.04607, 51.77, 0.135), (0.07811, 90.96, 0.096)):
        assert 1e4 * m.gas_diffusion(298.15, 101325, mass, 0.02896, volume, 19.7) == pytest.approx(measured, rel=0.1)


def test_liquid_diffusion_of_oxygen_in_water():
    """2.1e-9 to 2.4e-9 m²/s at 25 °C."""
    assert m.liquid_diffusion(298.15, 0.89e-3, 0.018015, 2.6, 73.4e-6) == pytest.approx(2.3e-9, rel=0.1)


def test_onda():
    """SO2 from air into water on 38 mm ceramic saddles; every group of the correlation by hand."""
    wetted, k_l, k_v = m.onda(16.7, 0.79, 1000, 1e-3, 0.070, 1.7e-9, 1.21, 1.8e-5, 1.45e-5, 194, 0.038, 0.061)
    share = 1 - math.exp(-1.45 * 0.9019 * 1.5613 * 1.2970 * 0.4597)  # tension, Re, Fr, We
    assert wetted / 194 == pytest.approx(share, rel=1e-3)
    assert k_l == pytest.approx(2.47e-4, rel=2e-3)
    assert k_v / (0.08314 * 293) == pytest.approx(4.99e-4, rel=2e-3)  # kmol/(m² s bar)


def test_distillation_is_optimistic():
    """Rejl et al. (2006): methanol–ethanol at total reflux, 25 mm Pall rings (193 m²/m³), measured HETP 0.39–0.47 m."""
    from thermo import ChemicalConstantsPackage

    c, _ = ChemicalConstantsPackage.from_IDs(["methanol", "ethanol"])
    x, y = (0.5, 0.5), (0.63, 0.37)
    pair = [{"x": x[i], "y": y[i], "mass": c.MWs[i] / 1000, "volume": m.diffusion_volume(c.CASs[i], c.atomss[i], c.smiless[i]),
             "critical_volume": c.Vcs[i], "association": (1.9, 1.5)[i]} for i in (0, 1)]
    mass_v, mass_l = (sum(z * p["mass"] for z, p in zip(zs, pair)) for zs in (y, x))
    section, density = math.pi / 4 * 0.15**2, 1e5 * mass_v / (8.314 * 344)
    for velocity in (0.5, 1.5):
        vapor = velocity * density * section
        height = m.stage_height({"T": 344, "P": 1e5, "mu_l": 3.9e-4, "liquid": vapor / mass_v * mass_l, "vapor": vapor, "rho_l": 740,
                                 "rho_v": density, "sigma": 0.0185, "mu_v": 1.08e-5, "mass_v": mass_v, "mass_l": mass_l},
                                tuple(pair), section, 193, 0.025, 0.075)["hetp"]
        assert 0.4 < height / 0.43 < 0.6


def test_column_height(solved):
    result = hydraulics(solved, REQUEST)
    assert result["ok"] and result["keys"] == ["benzene", "toluene"]
    c = {k: v["values"] for k, v in result["columns"].items()}
    assert result["values"]["height"]["value"] == pytest.approx(sum(c["hetp"]))
    assert result["values"]["pressure_drop"]["value"] == pytest.approx(sum(g * h for g, h in zip(c["pressure_gradient"], c["hetp"])))
    for h, gas, liquid, factor, overall in zip(c["hetp"], c["gas_height"], c["liquid_height"], c["stripping_factor"], c["overall_height"]):
        assert overall == pytest.approx(gas + factor * liquid)
        assert h == pytest.approx(overall * math.log(factor) / (factor - 1))
        assert 0.1 < h < 0.6
    # A coarser packing of the same shape needs a taller bed.
    assert hydraulics(solved, {**REQUEST, "specific_area": 119.0, "packing_size": 0.040, "diameter": 2.5})["values"]["height"]["value"] > \
        hydraulics(solved, {**REQUEST, "diameter": 2.5})["values"]["height"]["value"]


@pytest.mark.parametrize("change, code", [
    ({"light": "toluene", "heavy": "benzene"}, "rate_pair"), ({"light": "toluene"}, "rate_pair"), ({"light": "nope"}, "rate_pair"),
    ({"height_from": "x"}, "invalid_option"), ({"packing_size": -1}, None), ({"critical_tension": None}, None)])
def test_refusals(solved, change, code):
    result = hydraulics(solved, {**REQUEST, **change})
    assert not result["ok"] and result["issues"]
    if code:
        assert result["issues"][0]["code"] == code


def test_missing_increment():
    assert m.diffusion_volume("x", {"Si": 1, "H": 4}, "[SiH4]") is None
