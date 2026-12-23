"""Binary diffusion coefficients (T198)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import diffusion as module
from opd_engine.runtime import diffusion, diffusion_json

BASE = json.loads((Path(__file__).parents[2] / "examples" / "water-gas-shift-equilibrium.opd.json").read_text())
DOC = {**{k: v for k, v in BASE.items() if k not in ("layout",)}, "units": [], "streams": [],
       "components": [{"id": "n2", "name": "nitrogen", "cas": "7727-37-9"}, {"id": "water", "name": "water", "cas": "7732-18-5"},
                      {"id": "co2", "name": "carbon dioxide", "cas": "124-38-9"}, {"id": "ethanol", "name": "ethanol", "cas": "64-17-5"}]}


def ok(**request):
    result = diffusion(DOC, request)
    assert result["ok"], result["issues"]
    return result


def cm2(result, name):
    return result["values"][name]["value"] * 1e4


def test_gases_against_measurements():
    """Cussler, *Diffusion*, table 5.1-1 at 298 K and 1 atm: air–water 0.260 cm²/s, CO2–N2 0.165 cm²/s.
    Fuller's average error is about 5 %, Chapman–Enskog's larger for polar water."""
    water = ok(a="n2", b="water", temperature=298.15)
    assert cm2(water, "gas_fuller") == pytest.approx(0.260, rel=0.05)
    assert cm2(water, "gas_chapman_enskog") == pytest.approx(0.260, rel=0.2)
    co2 = ok(a="co2", b="n2", temperature=298.15)
    assert cm2(co2, "gas_fuller") == pytest.approx(0.165, rel=0.05)
    assert cm2(co2, "gas_chapman_enskog") == pytest.approx(0.165, rel=0.1)
    # No liquid values above a critical temperature (nitrogen, CO2 at 298 K).
    assert "liquid_a_in_b" not in water["values"] and "liquid_a_in_b" not in co2["values"]


def test_chapman_enskog_by_hand():
    """Poling eq. 11-3.2 with table B-1 parameters for N2 (71.4 K, 3.798 Å) and CO2 (195.2 K, 3.941 Å)."""
    from chemicals.lennard_jones import collision_integral_Neufeld_Janzen_Aziz

    T, P = 400.0, 2e5
    m = 2 / (1 / 28.0134 + 1 / 44.0095)
    eps, sigma = math.sqrt(71.4 * 195.2), (3.798 + 3.941) / 2
    expected = 0.00266 * T ** 1.5 / (2.0 * math.sqrt(m) * sigma ** 2 * collision_integral_Neufeld_Janzen_Aziz(T / eps, 1, 1))
    got = module.chapman_enskog(T, P, 0.0280134, 0.0440095, (71.4, 3.798), (195.2, 3.941)) * 1e4
    assert got == pytest.approx(expected)
    assert module.lennard_jones("7727-37-9", 126.2, 3.39e6)[:2] == (71.4, 3.798)
    eps_c, sigma_c, source = module.lennard_jones("0-00-0", 500.0, 4e6)
    assert source == "critical" and eps_c == pytest.approx(385.0) and sigma_c == pytest.approx(2.44 * (500 / (4e6 / 101325)) ** (1 / 3))


def test_liquid_wilke_chang_and_vignes():
    r = ok(a="ethanol", b="water", temperature=298.15, fraction_a=0.3)
    a_in_b, b_in_a = r["values"]["liquid_a_in_b"]["value"], r["values"]["liquid_b_in_a"]["value"]
    # Ethanol in water at infinite dilution: values near 1.24e-9 m²/s at 25 °C are commonly listed; a loose check.
    assert a_in_b == pytest.approx(1.24e-9, rel=0.2)
    assert r["values"]["liquid_vignes"]["value"] == pytest.approx(a_in_b ** 0.7 * b_in_a ** 0.3)
    assert not r["issues"]


def test_warnings_and_errors():
    high = ok(a="co2", b="n2", temperature=298.15, pressure=5e6)
    assert "diffusion_high_pressure" in {i["code"] for i in high["issues"]}
    for request, code in (({"a": "n2", "b": "n2", "temperature": 300}, "diffusion_pair"),
                          ({"a": "n2", "b": "xenon", "temperature": 300}, "diffusion_pair"),
                          ({"a": "n2", "b": "co2"}, "out_of_range"),
                          ({"a": "n2", "b": "co2", "temperature": 300, "fraction_a": 2}, "out_of_range")):
        result = diffusion(DOC, request)
        assert not result["ok"] and result["issues"][0]["code"] == code


def test_json():
    out = json.loads(diffusion_json(json.dumps(DOC), json.dumps({"a": "co2", "b": "water", "temperature": 350})))
    assert out["ok"] and out["values"]["gas_fuller"]["unit"] == "m2/s"
