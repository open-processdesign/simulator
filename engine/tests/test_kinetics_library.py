import json
import math

import pytest

from opd_engine.adapters.kinetics import R_GAS, parse_rate_laws, rates
from opd_engine.adapters.reference import _check_kinetics
from opd_engine.kinetics_library import kinetics_library
from opd_engine.models import Unit


def test_kinetics_records():
    result = kinetics_library({})
    json.dumps(result, allow_nan=False)
    assert result["ok"] and result["records"]
    records = result["records"]
    assert len(records) == 4
    assert len({r["id"] for r in records}) == len(records)
    for record in records:
        for source in (record["source"], record["cas_source"]):
            assert all(source[k] for k in ("publisher", "title", "year", "url", "attribution", "location"))
            assert source["license"] in {"CC BY 4.0", "US government public domain"}
        assert record["components"].keys() == record["stoichiometry"].keys()
        assert set(record["validity"]) == {"temperature", "pressure", "concentration"}
        assert all(record[k] for k in ("catalyst", "solvent", "published_units", "si_units", "conditions"))
        assert "uncertainty" in record
        reaction = record["reaction"]
        unit = Unit(id="reactor", type="pfr", options={"phase": record["phase"], "reactions": [reaction]})
        assert not _check_kinetics(unit, list(record["components"]))


def test_additional_ester_units():
    record, = kinetics_library({"component": "methyl palmitate"})["records"]
    # 4.22 m^6/(kmol s kg) = 0.00422 m^6/(mol s kg); 45,400 kJ/kmol = 45,400 J/mol.
    assert record["reaction"]["k0"] == pytest.approx(0.00422)
    assert record["reaction"]["Ea"] == 45400


def test_kinetics_units_and_reactor():
    ids = {"143-07-7": "acid", "67-56-1": "alcohol", "111-82-0": "ester", "7732-18-5": "water"}
    result = kinetics_library({"component": "LAURIC ACID", "phase": "liquid", "catalyst": "amberlyst-15",
                               "temperature": 350, "component_ids": ids})
    reaction = result["records"][0]["reaction"]
    # Table 1: 0.164/1000 and 0.134/1000 m^6/(mol s kg); 36,500 kJ/kmol = 36,500 J/mol.
    assert reaction["k0"] == pytest.approx(0.000164)
    assert reaction["reverse"]["k0"] == pytest.approx(0.000134)
    assert reaction["Ea"] == 36500 and reaction["reverse"]["Ea"] == 36600
    assert reaction["stoichiometry"] == {"acid": -1, "alcohol": -1, "ester": 1, "water": 1}
    unit = Unit(id="reactor", type="pfr", options={"phase": "liquid", "reactions": [reaction]})
    assert not _check_kinetics(unit, list(ids.values()))
    laws = parse_rate_laws([reaction], list(ids.values()))
    # 0.5 / 0.001 = 500 mol/m³ of each reactant; catalyst density = 2 kg/m³.
    expected = 82 * math.exp(-36500 / (R_GAS * 350))
    assert rates(laws, 350, 100000, [0.5, 0.5, 0, 0], 0.001, 2) == pytest.approx([expected])
    assert rates(laws, 350, 100000, [0, 0, 0.5, 0.5], 0.001, 2)[0] < 0


def test_kinetics_range():
    assert kinetics_library({"temperature": 343.15})["records"][0]["reaction"]
    result = kinetics_library({"component": "111-82-0", "temperature": 400})
    assert result["ok"] and result["records"][0]["reaction"] is None
    assert result["issues"][0]["severity"] == "warning"
    assert result["issues"][0]["code"] == "out_of_range"


@pytest.mark.parametrize("request_data", [None, {"temperature": float("nan")}, {"phase": "gas"},
                                           {"component_ids": {"143-07-7": "only_one"}}])
def test_kinetics_bad_input(request_data):
    result = kinetics_library(request_data)
    json.dumps(result, allow_nan=False)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    if request_data and "phase" in request_data:
        assert "liquid" in result["issues"][0]["params"]["option"]
