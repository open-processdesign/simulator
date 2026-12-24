import json
import math

import pytest

from opd_engine.fluidised_bed import fluidised_bed


BED = dict(superficial_velocity=0.005, bed_height=3, bed_area=2, particle_diameter=0.001,
           bubble_diameter=0.01, particle_density=101, gas_density=1, gas_viscosity=0.001,
           minimum_voidage=0.5, rate_constant=0.00002, gas_diffusivity=1e-5)


def test_bypassing_bubbles_and_pressure_drop_by_hand():
    result = fluidised_bed({**BED, "exchange_coefficient": 0})
    assert result["ok"], result
    # Ergun: 14000 u_mf² + 600000 u_mf = 980.665 gives u_mf = 0.00163438.
    # u_b = 0.00336562 + 0.711 sqrt(9.80665*0.01) = 0.226019.
    # Bubble holdup = 0.00336562/0.226019 = 0.0148909, giving 298.488 kg catalyst.
    # Only the 0.00163438/0.005 share in the emulsion reacts: Da=0.00002*298.488/
    # (2*0.00163438)=1.82631. X is then 0.274247, and the bubbles stay at feed composition.
    assert result["minimum_fluidisation_velocity"] == pytest.approx(0.00163437934)
    assert result["bubble_fraction"] == pytest.approx(0.0148908531)
    assert result["bubble_outlet_ratio"] == pytest.approx(1)
    assert result["conversion"] == pytest.approx(0.274246616)
    expected_weight = 298.4880715 * (100 / 101) * 9.80665 / 2
    assert result["pressure_drop"] == pytest.approx(expected_weight)
    json.dumps(result, allow_nan=False)


def test_exchange_limit_is_one_plug_flow_reactor():
    normal = fluidised_bed(BED)
    fast = fluidised_bed({**BED, "exchange_coefficient": 1e6})
    assert normal["ok"] and fast["ok"], (normal, fast)
    assert normal["exchange_coefficient"] > 0
    # A common concentration sees all the catalyst and the full gas throughput.
    damkohler = BED["rate_constant"] * fast["catalyst_mass"] / (BED["bed_area"] * BED["superficial_velocity"])
    assert fast["conversion"] == pytest.approx(-math.expm1(-damkohler), abs=1e-7)
    assert fast["bubble_outlet_ratio"] == pytest.approx(fast["emulsion_outlet_ratio"], abs=1e-7)
    assert normal["conversion"] < fast["conversion"]


def test_zero_rate_and_velocity_limits():
    stationary = fluidised_bed({**BED, "rate_constant": 0})
    assert stationary["ok"] and stationary["conversion"] == 0
    for velocity, regime in [(0, "below_minimum_fluidisation"),
                             (stationary["terminal_velocity"], "at_or_above_terminal_velocity")]:
        result = fluidised_bed({**BED, "superficial_velocity": velocity})
        assert not result["ok"] and result["regime"] == regime
        assert result["issues"][0]["code"] == "out_of_range"
        json.dumps(result, allow_nan=False)
    incipient = fluidised_bed({**BED, "superficial_velocity": stationary["minimum_fluidisation_velocity"]})
    assert incipient["ok"] and incipient["bubble_fraction"] == 0


@pytest.mark.parametrize("change", [{"minimum_voidage": 1.0}, {"particle_density": 0.5},
                                    {"exchange_coefficient": float("inf")}, {"gas_viscosity": True}])
def test_bad_inputs(change):
    result = fluidised_bed({**BED, **change})
    assert not result["ok"] and result["issues"]
    json.dumps(result, allow_nan=False)
