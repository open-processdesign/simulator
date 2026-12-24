"""PRSV as a property method of the flowsheet (T326)."""

import copy
import json

import pytest

pytest.importorskip("thermo")

from chemicals.iapws import iapws95_Psat

from opd_engine.adapters.prsv_mix import fitted_kappa1
from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.diagrams import diagram
from opd_engine.models import load
from test_reference_adapter import ENGINE, FLASH_DRUM


def doc(package, *components):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": package},
            "components": [{"id": i, "name": i, "cas": cas} for i, cas in components]}


WATER, ETHANOL, METHANOL, NITROGEN = ("water", "7732-18-5"), ("ethanol", "64-17-5"), ("methanol", "67-56-1"), ("nitrogen", "7727-37-9")


@pytest.mark.parametrize("T", [330.0, 373.15, 450.0, 550.0])
def test_steam_pressure_against_iapws95(T):
    ours, plain = (_Thermo(load(doc(p, WATER))).flash_raw([1.0], T=T, VF=0.0).P for p in ("PRSV", "PR"))
    exact = iapws95_Psat(T)
    assert ours == pytest.approx(exact, rel=0.01)
    assert abs(ours / exact - 1) < abs(plain / exact - 1)


def test_kappa1_is_found_again():
    from thermo import PRSV
    Tc, Pc, omega = 512.5, 8.08e6, 0.559
    points = tuple((T, PRSV(Tc=Tc, Pc=Pc, omega=omega, kappa1=-0.12, T=T, P=1e5).Psat(T)) for T in (300.0, 350.0, 400.0, 450.0))
    assert fitted_kappa1(Tc, Pc, omega, points) == pytest.approx(-0.12, abs=1e-4)


def test_a_gas_keeps_peng_robinson():
    th = _Thermo(load(doc("PRSV", NITROGEN, METHANOL)))
    assert th.flasher.liquid.eos_kwargs["kappa1s"][0] == 0.0
    assert th.flasher.liquid.eos_kwargs["kappa1s"][1] != 0.0


def test_pairs_come_from_peng_robinson():
    tables = [binary_parameter_table(load(doc(p, METHANOL, WATER))) for p in ("PR", "PRSV")]
    assert tables[0] == tables[1] and tables[1][0]["source"] != "missing"


def test_fugacity_derivatives():
    """Gibbs–Duhem at constant T and P: Σ x_i d ln φ_i = 0."""
    liquid = _Thermo(load(doc("PRSV", ETHANOL, WATER))).flasher.liquid
    h, x = 1e-5, 0.35
    up, down = (liquid.to(T=350.0, P=2e5, zs=[z, 1 - z]).lnphis() for z in (x + h, x - h))
    slope = [(a - b) / (2 * h) for a, b in zip(up, down)]
    assert x * slope[0] + (1 - x) * slope[1] == pytest.approx(0, abs=1e-5)


def test_enthalpy_agrees_with_heat_capacity():
    phase = _Thermo(load(doc("PRSV", ETHANOL, WATER))).flasher.gas.to(T=450.0, P=5e5, zs=[0.4, 0.6])
    up, down = (phase.to(T=450.0 + d, P=5e5, zs=[0.4, 0.6]).H() for d in (0.01, -0.01))
    assert (up - down) / 0.02 == pytest.approx(phase.Cp(), rel=1e-6)


def test_flash_drum_and_diagram():
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "PRSV"}
    result = ENGINE.simulate(case)
    assert result.converged, result.issues
    answer = diagram(result.document, {"type": "txy", "i": case["components"][0]["id"], "j": case["components"][1]["id"], "pressure": 101325})
    assert answer["ok"], json.dumps(answer)[:400]
