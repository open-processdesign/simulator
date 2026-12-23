import json
import math

import pytest

from opd_engine.agitator import agitator


REQUEST = {
    "density": 1000, "viscosity": 1, "speed": 2, "liquid_volume": 2,
    "impellers": [{"diameter": 0.5, "power_number": 4, "laminar_constant": 125, "laminar_reynolds_max": 150},
                  {"diameter": 0.25, "power_number": 4, "laminar_constant": 125, "laminar_reynolds_max": 150}],
    "gear_efficiency": 0.9, "motor_efficiency": 0.8, "margin": 0.2, "motor_sizes": [2000, 1000, 1500],
}


def test_two_impellers_and_motor_rating():
    result = agitator(REQUEST)
    assert result["ok"], result
    # Re = 2000 D²: 500 and 125. Np = 4 and 125/125 = 1.
    # Powers = 4*8000/32 = 1000 W and 8000/1024 = 7.8125 W.
    large, small = result["impellers"]
    assert large == pytest.approx({"reynolds": 500, "power_number": 4, "power": 1000,
                                  "tip_speed": math.pi, "torque": 250 / math.pi})
    assert small == pytest.approx({"reynolds": 125, "power_number": 1, "power": 7.8125,
                                  "tip_speed": math.pi / 2, "torque": 7.8125 / (4 * math.pi)})
    # Total 1007.8125 W over 2 m³. At 20% reserve and 90% gearbox efficiency,
    # motor shaft needs 1343.75 W; 80% motor efficiency gives 1679.6875 W input.
    assert result["shaft_power"] == pytest.approx(1007.8125)
    assert result["shaft_torque"] == pytest.approx(large["torque"] + small["torque"])
    assert result["power_per_volume"] == pytest.approx(503.90625)
    assert result["motor_output_required"] == pytest.approx(1343.75)
    assert result["motor_electrical_input"] == pytest.approx(1679.6875)
    assert result["motor_size"] == 1500
    json.dumps(result, allow_nan=False)


def test_laminar_power_scales_with_speed_squared():
    request = {**REQUEST, "impellers": [{"diameter": 0.25, "laminar_constant": 125}]}
    base = agitator(request)
    faster = agitator({**request, "speed": 4})
    assert faster["shaft_power"] == pytest.approx(4 * base["shaft_power"])


@pytest.mark.parametrize("changes,code", [
    ({"viscosity": float("nan")}, "out_of_range"),
    ({"speed": 0}, "out_of_range"),
    ({"motor_sizes": [1000]}, "out_of_range"),
    ({"motor_efficiency": 1.2}, "out_of_range"),
    ({"impellers": [{"diameter": 0.5}]}, "invalid_option"),
])
def test_bad_request(changes, code):
    result = agitator({**REQUEST, **changes})
    assert not result["ok"]
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)
