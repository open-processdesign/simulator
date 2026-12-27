"""Study observers must match independent calls to the existing reports."""

import pytest

from opd_engine.adapters.study import StudyError, StudyRunner
from opd_engine.economics import cash_flow
from opd_engine.models import Study, StudyVariable
from opd_engine.runtime import costing, footprint, utilities
from opd_engine.waste import waste
from test_optimize import ENGINE, HEATER_T, heater_doc, ok, q


def read(result, name, field, kind="plant"):
    runner = StudyRunner(result.document, Study())
    variable = StudyVariable(kind=kind, id=name, field=field)
    runner._check_observer(variable)
    return runner._output(result, variable)


@pytest.mark.parametrize("temperature", [290, 330])
def test_uses_trial_reports(temperature):
    doc = heater_doc({"temperature": q(temperature, "K")})
    doc["economics"] = dict(currency="USD", annual_revenue=100000, operating_years=5, discount_rate=0.1)
    result = ENGINE.simulate(doc)
    assert result.converged
    solved = result.document
    supply = utilities(solved, {})
    capital = costing(solved, {})
    assert read(result, "utilities", "power") == next(iter(supply["utilities"].values()))["consumption"]
    assert read(result, "utilities", "annual_co2") == supply["totals"]["annual_co2"]
    expected = cash_flow(dict(currency="USD", fixed_capital=capital["totals"]["total_module_cost"]["value"],
                              variable_opex=supply["totals"]["annual_cost"]["value"], annual_revenue=100000,
                              operating_years=5, discount_rate=0.1))
    assert expected["ok"] and read(result, "economics", "npv") == expected["npv"]
    assert read(result, "footprint", "product_mass") == footprint(solved, {})["totals"]["product_mass"]
    marked = waste(solved, {"outlets": {"P": {"type": "mixed"}}})
    assert read(result, "S2", "waste_mass", "stream") == marked["outlets"][0]["totals"]["annual_mass"]
    with pytest.raises(StudyError, match="product outlet"):
        read(result, "S1", "waste_mass", "stream")


def test_missing_financial_inputs_and_non_usd():
    for economics in [{}, {"currency": "TRY", "annual_revenue": 1},
                      {"currency": "USD", "annual_revenue": 1, "operating_years": 2.5, "discount_rate": .1}]:
        doc = heater_doc({"temperature": q(330, "K")})
        doc["economics"] = economics
        with pytest.raises(StudyError, match="NPV"):
            read(ENGINE.simulate(doc), "economics", "npv")


def test_power_objective_uses_the_trial_temperature():
    doc = heater_doc({"temperature": q(330, "K")})
    doc["study"] = {"optimize": {"objective": {"kind": "plant", "id": "utilities", "field": "power"},
                               "goal": "minimize", "variables": [{"variable": HEATER_T, "lower": 325,
                                                                    "upper": 330, "integer": True}]}}
    optimum = ok(ENGINE.simulate(doc))["optimum"]
    assert optimum["variables"][0]["value"] == q(325, "K")
    cold = ENGINE.simulate(heater_doc({"temperature": q(325, "K")}))
    assert optimum["objective"]["value"] == read(cold, "utilities", "power")["value"]
