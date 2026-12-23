"""Plate heat exchanger sizing (T209) against hand calculations and the solved exchanger."""

import json
import math
from pathlib import Path

import pytest

from opd_engine.adapters.hx_geometry import Fluid
from opd_engine.plate_exchanger import channels, plate_exchanger, side
from opd_engine.runtime import simulate

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def martin_darcy(re, angle):
    """H. Martin, Chem. Eng. Process. 35 (1996) 301, eq. 18 with b = 0.18, c = 0.36, a = 3.8 (Darcy form)."""
    phi = math.radians(angle)
    if re < 2000:
        xi0, xi1 = 64 / re, 597 / re + 3.85
    else:
        xi0, xi1 = (1.8 * math.log10(re) - 1.5) ** -2, 39 / re ** 0.289
    inverse = math.cos(phi) / math.sqrt(0.18 * math.tan(phi) + 0.36 * math.sin(phi) + xi0 / math.cos(phi))
    inverse += (1 - math.cos(phi)) / math.sqrt(3.8 * xi1)
    return inverse ** -2


SETTINGS = {"corrugation_depth": 0.003, "plate_width": 0.5, "plate_length": 1.5, "chevron_angle": 45.0,
            "port_diameter": 0.1, "d_h": 0.006 / 1.1944523009924375}


@pytest.mark.parametrize(("re", "angle"), [(500, 30), (1500, 60), (5000, 45), (9000, 65)])
def test_friction_and_film_coefficient_by_hand(re, angle):
    water = Fluid(m=1.0, rho=997.0, cp=4180.0, mu=8.9e-4, k=0.6)
    s = {**SETTINGS, "chevron_angle": angle}
    count = 1
    # Pick the number of channels' flow that gives the wanted Reynolds number.
    velocity = re * water.mu / (water.rho * s["d_h"])
    water = Fluid(m=velocity * water.rho * s["corrugation_depth"] * s["plate_width"] * count,
                  rho=water.rho, cp=water.cp, mu=water.mu, k=water.k)
    r = side(water, count, s)
    assert r["re"] == pytest.approx(re, rel=1e-12)
    assert r["friction"] == pytest.approx(martin_darcy(re, angle), rel=2e-3)
    nusselt = 0.122 * water.pr ** (1 / 3) * (r["friction"] * re ** 2 * math.sin(2 * math.radians(angle))) ** 0.374
    assert r["h"] == pytest.approx(nusselt * water.k / s["d_h"], rel=1e-12)
    assert r["channel_drop"] == pytest.approx(r["friction"] * 1.5 / s["d_h"] * water.rho * velocity ** 2 / 2, rel=1e-12)
    port = water.m / (water.rho * math.pi * 0.1 ** 2 / 4)
    assert r["port_drop"] == pytest.approx(1.4 * water.rho * port ** 2 / 2, rel=1e-12)


@pytest.mark.parametrize(("plates", "split"), [(3, (1, 1)), (4, (2, 1)), (21, (10, 10)), (22, (11, 10))])
def test_channels_alternate(plates, split):
    assert channels(plates) == split


@pytest.fixture(scope="module")
def cooler():
    doc = json.loads((EXAMPLES / "toluene-cooler-shell-and-tube.opd.json").read_text(encoding="utf-8"))
    exchanger = next(u for u in doc["units"] if u["id"] == "E-101")
    exchanger["options"] = {}
    exchanger["specs"] = {"hot_outlet_temperature": {"value": 320.0, "unit": "K"}}
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    return solved["document"]


def test_zero_fouling_is_the_default(cooler):
    """The app always sends both fouling resistances."""
    given = plate_exchanger(cooler, {"unit": "E-101", "fouling_hot": 0, "fouling_cold": 0.0})
    assert given["ok"], given["issues"]
    assert given["values"] == plate_exchanger(cooler, {"unit": "E-101"})["values"]


def test_sizing_takes_the_fewest_plates_that_meet_duty_and_pressure_drop(cooler):
    result = plate_exchanger(cooler, {"unit": "E-101"})
    assert result["ok"], result["issues"]
    values, sides = result["values"], result["sides"]
    unit = cooler["results"]["units"]["E-101"]
    assert values["duty"]["value"] == pytest.approx(abs(unit["duty"]["value"]), rel=1e-12)
    # The same zoned UA as the solver's own exchanger.
    assert values["ua_required"]["value"] == pytest.approx(unit["ua"]["value"], rel=1e-3)
    plates = int(values["plates"]["value"])
    assert values["area"]["value"] == pytest.approx((plates - 2) * 0.5 * 1.5 * values["enlargement_factor"]["value"])
    assert values["u_overall"]["value"] * values["area"]["value"] >= values["ua_required"]["value"]
    assert max(sides["hot"]["pressure_drop"]["value"], sides["cold"]["pressure_drop"]["value"]) <= 1e5
    u = 1 / (1 / sides["hot"]["coefficient"]["value"] + 0.0006 / 16 + 1 / sides["cold"]["coefficient"]["value"])
    assert values["u_overall"]["value"] == pytest.approx(u, rel=1e-12)
    # One plate fewer fails the duty or the pressure drop.
    fewer = plate_exchanger(cooler, {"unit": "E-101", "plates": plates - 1})
    codes = {i.code for i in fewer["issues"]}
    assert codes & {"plate_exchanger_undersized", "plate_exchanger_pressure_drop"}
    rated = plate_exchanger(cooler, {"unit": "E-101", "plates": plates})
    assert rated["values"] == values and not rated["issues"]
    hot_flow = cooler["results"]["streams"]["S1"]["molar_flow"]["value"] * 0.09214  # toluene kg/mol
    assert sides["hot"]["mass_flow"]["value"] == pytest.approx(hot_flow, rel=1e-3)


def test_fouling_and_a_stricter_pressure_drop_need_more_plates(cooler):
    base = plate_exchanger(cooler, {"unit": "E-101"})["values"]["plates"]["value"]
    fouled = plate_exchanger(cooler, {"unit": "E-101", "fouling_hot": 2e-4, "fouling_cold": 2e-4})["values"]
    strict = plate_exchanger(cooler, {"unit": "E-101", "max_pressure_drop": 2e4})["values"]
    assert fouled["plates"]["value"] >= base and strict["plates"]["value"] > base
    assert fouled["u_overall"]["value"] < plate_exchanger(cooler, {"unit": "E-101", "plates": int(fouled["plates"]["value"])})["values"]["u_overall"]["value"]


def test_phase_change_is_refused():
    doc = json.loads((EXAMPLES / "steam-vaporizer-zones.opd.json").read_text(encoding="utf-8"))
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    result = plate_exchanger(solved["document"], {"unit": "E-101"})
    assert not result["ok"] and result["issues"][0].code.startswith("plate_exchanger_phase_change_")


@pytest.mark.parametrize(("request_data", "code"), [
    ({"unit": "missing"}, "plate_exchanger_need_results"),
    ({"unit": "E-101", "chevron_angle": 85}, "out_of_range"),
    ({"unit": "E-101", "plates": 2}, "out_of_range"),
    ({"unit": "E-101", "plates": True}, "out_of_range"),
    ({"unit": "E-101", "gaskets": "EPDM"}, "invalid_option"),
    ({"unit": "E-101", "max_pressure_drop": 1, "fouling_hot": 0.01, "fouling_cold": 0.01}, "plate_exchanger_too_large"),
])
def test_bad_requests(cooler, request_data, code):
    result = plate_exchanger(cooler, request_data)
    assert not result["ok"] and result["issues"][0].code == code


def test_the_app_gets_json(cooler):
    from opd_engine.runtime import plate_exchanger_json

    answer = json.loads(plate_exchanger_json(json.dumps(cooler), json.dumps({"unit": "E-101"})))
    assert answer["ok"] and answer["values"]["plates"]["value"] >= 3
    assert json.loads(plate_exchanger_json(json.dumps(cooler), json.dumps({"unit": "X"})))["issues"][0]["severity"] == "error"
