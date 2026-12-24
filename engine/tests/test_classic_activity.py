"""Margules, van Laar and regular solutions (T334, T335, T337)."""

import copy
import math

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters import classic_activity as ca
from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.models import load
from opd_engine.regression import regress
from test_flowsheet_solids import SCHEMA
from test_reference_adapter import ENGINE, FLASH_DRUM, q

ETHANOL_WATER = [{"id": "ethanol", "name": "Ethanol", "cas": "64-17-5"}, {"id": "water", "name": "Water", "cas": "7732-18-5"}]


def doc(package, components=ETHANOL_WATER, parameters=()):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": components, "units": [], "streams": [],
            "thermo": {"package": package, "binary_parameters": list(parameters)}}


def constants(name, a12, a21):
    i, j = (c["id"] for c in ETHANOL_WATER)
    return [{"i": i, "j": j, "name": name, "value": a12, "source": "user"}, {"i": j, "j": i, "name": name, "value": a21, "source": "user"}]


@pytest.mark.parametrize("model", [ca.Margules, ca.VanLaar])
def test_infinite_dilution_and_textbook_equations(model):
    a12, a21 = 1.6, 0.9
    assert [math.log(g) for g in model(330.0, [0.0, 1.0], a12, a21).gammas()][0] == pytest.approx(a12)
    assert [math.log(g) for g in model(330.0, [1.0, 0.0], a12, a21).gammas()][1] == pytest.approx(a21)
    x1, x2 = 0.3, 0.7
    if model is ca.Margules:
        expected = (x2**2 * (a12 + 2 * (a21 - a12) * x1), x1**2 * (a21 + 2 * (a12 - a21) * x2))
    else:
        expected = (a12 * (1 + a12 * x1 / (a21 * x2)) ** -2, a21 * (1 + a21 * x2 / (a12 * x1)) ** -2)
    assert [math.log(g) for g in model(330.0, [x1, x2], a12, a21).gammas()] == pytest.approx(expected)


@pytest.mark.parametrize("model", [ca.Margules, ca.VanLaar])
def test_derivatives(model):
    def at(x1, x2, T=330.0):
        return model(T, [x1, x2], 1.6, 0.9)

    h = 1e-6
    here = at(0.3, 0.7)
    second = here.d2GE_dxixjs()
    for k, (dx, dy) in enumerate(((h, 0), (0, h))):
        up, down = at(0.3 + dx, 0.7 + dy), at(0.3 - dx, 0.7 - dy)
        assert here.dGE_dxs()[k] == pytest.approx((up.GE() - down.GE()) / (2 * h), rel=1e-6)
        assert second[k] == pytest.approx([(a - b) / (2 * h) for a, b in zip(up.dGE_dxs(), down.dGE_dxs())], rel=1e-6)
    assert here.dGE_dT() == pytest.approx(here.GE() / 330.0)
    assert here.HE() == pytest.approx(0, abs=1e-9)  # athermal: the constants do not depend on temperature


def test_van_laar_refuses_opposite_signs():
    with pytest.raises(ValueError):
        ca.VanLaar(300.0, [0.5, 0.5], 1.0, -1.0)
    assert ca.VanLaar(300.0, [0.5, 0.5], 0.0, 0.0).gammas() == [1.0, 1.0]


def test_regular_solution_equation():
    benzene_cyclohexane = [{"id": "b", "name": "Benzene", "cas": "71-43-2"}, {"id": "c", "name": "Cyclohexane", "cas": "110-82-7"}]
    th = _Thermo(load(doc("REGULAR", benzene_cyclohexane)))
    model = th.flasher.liquid.GibbsExcessModel.to_T_xs(350.0, [0.4, 0.6])
    (v1, v2), (d1, d2) = model.Vs, model.SPs
    # Solubility parameters at 25 °C in Prausnitz et al.: 18.8 and 16.8 MPa^0.5; volumes 89 and 109 cm3/mol.
    assert (d1 / 1e3, d2 / 1e3) == (pytest.approx(18.8, abs=0.2), pytest.approx(16.8, abs=0.2))
    assert (v1 * 1e6, v2 * 1e6) == (pytest.approx(89, abs=1), pytest.approx(109, abs=1))
    phi1 = 0.4 * v1 / (0.4 * v1 + 0.6 * v2)
    expected = [v1 * (1 - phi1) ** 2 * (d1 - d2) ** 2, v2 * phi1**2 * (d1 - d2) ** 2]
    assert [ca.R * 350.0 * math.log(g) for g in model.gammas()] == pytest.approx(expected)
    assert model.HE() == pytest.approx(model.GE())


@pytest.mark.parametrize("package", ["MARGULES", "VANLAAR"])
def test_estimates_follow_the_table_of_the_pair(package):
    fs = load(doc(package))
    rows = binary_parameter_table(fs)
    assert {r["source"] for r in rows} == {"estimated"} and rows[0]["reference"].startswith("ChemSep")
    ours = _Thermo(fs).flasher.liquid.to(T=355.0, P=1e5, zs=[0.3, 0.7]).gammas()
    nrtl = _Thermo(load(doc("NRTL"))).flasher.liquid.to(T=355.0, P=1e5, zs=[0.3, 0.7]).gammas()
    assert ours == pytest.approx(nrtl, rel=0.1)


@pytest.mark.parametrize("package, name", [("MARGULES", "margules_a"), ("VANLAAR", "vanlaar_a")])
def test_regression_finds_the_constants_again(package, name):
    source = _Thermo(load(doc(package, parameters=constants(name, 1.65, 0.92))))
    data = []
    for x in (0.05, 0.2, 0.4, 0.6, 0.8, 0.95):
        liquid = source.flasher.liquid.to(T=330.0, P=1e5, zs=[x, 1 - x])
        partial = [z * g * p for z, g, p in zip((x, 1 - x), liquid.gammas(), liquid.Psats())]
        data.append({"temperature": 330.0, "pressure": sum(partial), "x": x, "y": partial[0] / sum(partial)})
    answer = regress(doc(package), {"i": "ethanol", "j": "water", "data": data})
    assert answer["ok"], answer
    assert [p["value"] for p in answer["parameters"]] == pytest.approx([1.65, 0.92], rel=1e-3)


@pytest.mark.parametrize("package", ["MARGULES", "VANLAAR", "REGULAR"])
def test_flash_drum(package):
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": package}
    result = ENGINE.simulate(case)
    assert result.converged, result.issues
    jsonschema.validate(result.document, SCHEMA)
    assert not any("closure" in i.code for i in result.issues)


def test_three_components():
    three = ETHANOL_WATER + [{"id": "m", "name": "Methanol", "cas": "67-56-1"}]
    with pytest.raises(ValueError, match="two components"):
        _Thermo(load(doc("MARGULES", three)))
    assert len(_Thermo(load(doc("REGULAR", three))).flasher.liquid.GibbsExcessModel.Vs) == 3
