import json
import pytest
from opd_engine.hydrate import methane_water, POINTS
from opd_engine.runtime import methane_hydrate_json


@pytest.mark.parametrize("t,p", POINTS)
def test_boundary(t,p):
    assert methane_water(temperature=t)["pressure_Pa"] == pytest.approx(p)
    assert methane_water(pressure=p)["temperature_K"] == pytest.approx(t)


def test_interpolation():
    r = json.loads(methane_hydrate_json('{"temperature":280,"pressure":7000000}'))
    assert 4.32e6 < r["pressure_Pa"] < 6.95e6
    assert r["delta_pressure_Pa"] == 7e6-r["pressure_Pa"]
    assert methane_water(pressure=r["pressure_Pa"])["temperature_K"] == pytest.approx(280)


@pytest.mark.parametrize("request_data", [{}, {"temperature":270}, {"temperature":294},
                                           {"pressure":1e5}, {"pressure":24e6}, {"pressure":-1}])
def test_bounds(request_data):
    with pytest.raises(ValueError):
        methane_water(**request_data)
