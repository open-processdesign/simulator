import json
import math

import pytest
from thermo import PRSV
from fluids.constants import R

from opd_engine.adapters.correlations import property_data
from opd_engine.models import Component
from opd_engine.prsv import prsv


ETHANE = {"id": "e", "name": "Ethane", "cas": "74-84-0"}
PROPANE = {"id": "p", "name": "Propane", "cas": "74-98-6"}


def test_zero_kappa1_pressure_and_equal_fugacities():
    constants, _ = property_data([Component.model_validate(ETHANE)])
    Tc, Pc, omega = constants.Tcs[0], constants.Pcs[0], constants.omegas[0]
    T = 220.0
    result = prsv({"components": [ETHANE], "compounds": {"e": {"kappa1": 0, "temperatures": [T]}}})
    assert result["ok"], result
    row = result["compounds"]["e"]["saturation"][0]
    state = row["prsv"]
    # Stryjek and Vera (1986), kappa0 polynomial and alpha at Tr = T/Tc.
    kappa = 0.378893 + 1.4897153 * omega - 0.17131848 * omega**2 + 0.0196554 * omega**3
    alpha = (1 + kappa * (1 - math.sqrt(T / Tc)))**2
    a = PRSV.c1 * (R * Tc)**2 * alpha / Pc
    b = PRSV.c2 * R * Tc / Pc
    P = state["pressure"]
    log_phis = []
    for V in (state["liquid_volume"], state["vapor_volume"]):
        # PR pressure equation and its fugacity integral at the reported roots.
        assert R * T / (V - b) - a / (V**2 + 2 * b * V - b**2) == pytest.approx(P)
        Z, B, s = P * V / (R * T), P * b / (R * T), math.sqrt(2)
        log_phis.append(Z - 1 - math.log(Z - B)
                        - a / (2 * s * b * R * T) * math.log((Z + (1 + s) * B) / (Z + (1 - s) * B)))
    assert log_phis[0] == pytest.approx(log_phis[1], abs=1e-9)
    assert row["reference_source"] == "engine"
    assert row["pr"]["relative_deviation"] == pytest.approx(row["pr"]["pressure"] / row["reference_pressure"] - 1)
    json.dumps(result, allow_nan=False)


def test_fit_synthetic_pressures_and_mixture():
    constants, _ = property_data([Component.model_validate(ETHANE)])
    Tc, Pc, omega = constants.Tcs[0], constants.Pcs[0], constants.omegas[0]
    synthetic = PRSV(Tc, Pc, omega, T=200, P=1e5, kappa1=0.075)
    reference = [{"temperature": T, "pressure": synthetic.Psat(T, polish=True)} for T in (175, 190, 205, 230)]
    result = prsv({"components": [ETHANE, PROPANE], "prsv": {
        "compounds": {"e": {"kappa1": 0, "fit": True, "reference": reference}, "p": {"kappa1": 0}},
        "mixture": {"mole_fractions": {"e": 0.5, "p": 0.5}, "temperatures": [230]},
        "kijs": [[0, 0.01], [0.01, 0]],
    }})
    assert result["ok"], result
    ethane = result["compounds"]["e"]
    assert ethane["kappa1"] == pytest.approx(0.075, abs=1e-8)
    assert ethane["fit"]["standard_error"] < 1e-8
    assert all(row["reference_source"] == "entered" for row in ethane["saturation"])
    for method in ("pr", "prsv"):
        points = result["mixture"][0][method]
        assert 0 < points["dew"]["pressure"] < points["bubble"]["pressure"]
        assert all(point["residual"] < 1e-6 for point in points.values())
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("spec", "code"), [
    ({"kappa1": 0, "temperatures": [1000]}, "out_of_range"),
    ({"kappa1": float("nan")}, "out_of_range"),
    ({}, "missing_spec"),
    ({"kappa1": 0, "fit": True}, "missing_spec"),
])
def test_bad_input(spec, code):
    result = prsv({"components": [ETHANE], "compounds": {"e": spec}})
    assert not result["ok"]
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)
