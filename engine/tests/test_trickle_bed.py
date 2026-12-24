import json
import math

import pytest

from opd_engine.trickle_bed import trickle_bed


BED = dict(length=1, bed_area=1, gas_flow=1, liquid_flow=1, gas_concentration=1,
           liquid_concentration=0, temperature=300, henry_constant=2494.3387854,
           k_gl_a=2, k_ls_a=12, catalyst_density=2, rate_constant=12,
           wetting_efficiency=0.5, effectiveness_factor=0.5)


def test_flows_and_conversion_by_hand():
    result = trickle_bed(BED)
    assert result["ok"], result
    # RT/H=1 and wetted film and effective reaction coefficients are both 6,
    # giving 3 in series. G'=-2G+2L, L'=2G-5L. The modes are -1 and -6.
    # With G(0)=1 and L(0)=0, G=0.8 e^-z+0.2 e^-6z and L=0.4(e^-z-e^-6z).
    for point in result["profile"]:
        z = point["distance"]
        assert point["gas_reactant_flow"] == pytest.approx(0.8 * math.exp(-z) + 0.2 * math.exp(-6*z))
        assert point["liquid_reactant_flow"] == pytest.approx(0.4 * (math.exp(-z) - math.exp(-6*z)))
    assert result["conversion"] == pytest.approx(1 - 1.2 * math.exp(-1) + 0.2 * math.exp(-6))
    assert result["resistance_shares"] == pytest.approx(dict(gas_liquid=0.6, liquid_solid=0.2, reaction=0.2))
    assert result["component_balance_residual"] == pytest.approx(0, abs=1e-12)
    json.dumps(result, allow_nan=False)


def test_fast_transfer_intrinsic_limit():
    result = trickle_bed({**BED, "liquid_concentration": 1, "k_gl_a": 1e7, "k_ls_a": 1e7})
    assert result["ok"], result
    # Both phase concentrations coincide, so the first-order sink of 6 acts on
    # a combined volumetric flow of 2: X = 1 - exp(-3).
    assert result["conversion"] == pytest.approx(1 - math.exp(-3), abs=1e-6)
    assert result["component_balance_residual"] == pytest.approx(0, abs=1e-8)


def test_slow_transfer_and_unwetted_bed():
    slow = trickle_bed({**BED, "k_gl_a": 0.001, "k_ls_a": 1e5, "rate_constant": 1e5})
    assert slow["ok"], slow
    assert slow["conversion"] == pytest.approx(-math.expm1(-0.001), rel=1e-4)
    assert slow["resistance_shares"]["gas_liquid"] > 0.999
    dry = trickle_bed({**BED, "wetting_efficiency": 0})
    assert dry["ok"] and dry["conversion"] == 0
    assert dry["component_balance_residual"] == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize("change", [{"henry_constant": 0}, {"gas_flow": -1}, {"effectiveness_factor": 2},
                                    {"liquid_concentration": float("nan")}, {"gas_concentration": 0}])
def test_bad_inputs(change):
    result = trickle_bed({**BED, **change})
    assert not result["ok"] and result["issues"]
    json.dumps(result, allow_nan=False)
