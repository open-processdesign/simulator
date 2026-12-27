"""Formulas and the optimiser in studies (T155A)."""

import copy

import pytest

from opd_engine.adapters.formula import FormulaError, compile_formula

from test_reference_adapter import ENGINE, heater_doc, q


def ref(kind, id_, field="value"):
    return {"kind": kind, "id": id_, "field": field}


T_OUT, DUTY = ref("stream", "S2", "temperature"), ref("unit", "H-1", "duty")
HEATER_T, HEATER_P = ref("unit", "H-1", "temperature"), ref("unit", "H-1", "pressure")


def study(doc, **parts):
    doc["study"] = parts
    return ENGINE.simulate(doc)


def ok(result):
    assert result.converged, result.issues
    return result.document["results"]["study"]


def detail(result):
    assert not result.converged
    return next(i.params["detail"] for i in result.issues if i.code == "invalid_study")


@pytest.mark.parametrize("text,value", [
    ("2 + 3*x**2", 14.0), ("-x + +1", -1.0), ("sqrt(4) * exp(0) + ln(1) + log10(100)", 4.0),
    ("min(x, 5) + max(1, x, 3)", 5.0), ("abs(-x) / 4", 0.5), ("2**-1", 0.5),
])
def test_formula_values(text, value):
    evaluate, names = compile_formula(text)
    assert evaluate({n: 2.0 for n in names}) == pytest.approx(value)


@pytest.mark.parametrize("text", [
    "__import__('os')", "x.real", "x[0]", "lambda: 1", "open(1)", "x if x else 1", "'a'", "True", "x < 1", "f(x)",
    "sqrt(1, 2)", "min(1)", "1 +", "", "x := 1", "1j", "exp(x=1)", "x" * 501,
])
def test_formula_refuses_anything_but_arithmetic(text):
    with pytest.raises(FormulaError):
        compile_formula(text)


@pytest.mark.parametrize("text", ["1/x", "ln(x)", "(x-1)**0.5", "10**400", "9**9**9**9"])
def test_formula_without_a_value(text):
    evaluate, _ = compile_formula(text)
    with pytest.raises(FormulaError):
        evaluate({"x": 0.0})


def test_input_and_result_formulas():
    r = study(heater_doc({"temperature": q(300, "K"), "pressure": q(1e5, "Pa")}), formulas=[
        {"id": "hotter", "expression": "T + 20", "variables": {"T": ref("stream", "S1", "temperature")}, "destination": HEATER_T},
        {"id": "kilowatt", "expression": "Q / 1000", "variables": {"Q": DUTY}, "unit": "kW"},
        {"id": "double", "expression": "2 * k", "variables": {"k": ref("formula", "kilowatt")}, "unit": "kW"},
    ])
    values = {f["id"]: f["value"] for f in ok(r)["formulas"]}
    results = r.document["results"]
    T_in = next(s for s in r.document["streams"] if s["id"] == "S1")["state"]["temperature"]["value"]
    assert results["streams"]["S2"]["temperature"]["value"] == pytest.approx(T_in + 20)
    assert values["kilowatt"]["value"] == pytest.approx(results["units"]["H-1"]["duty"]["value"] / 1000)
    assert values["double"] == {"value": pytest.approx(2 * values["kilowatt"]["value"]), "unit": "kW"}


def miss(target):
    return {"id": "miss", "expression": f"(T - {target})**2", "variables": {"T": T_OUT}, "unit": "K2"}


def test_one_input_is_optimised():
    doc = heater_doc({"duty": q(1000, "W")})
    original = copy.deepcopy(doc)
    optimum = ok(study(doc, formulas=[miss(325)], optimize={
        "goal": "minimize", "objective": ref("formula", "miss"), "variables": [{"variable": DUTY, "lower": 0, "upper": 1e6}]}))["optimum"]
    # The same answer as the direct specification of that temperature.
    direct = ENGINE.simulate(heater_doc({"temperature": q(325, "K")})).document["results"]["units"]["H-1"]["duty"]["value"]
    assert optimum["variables"][0]["value"]["value"] == pytest.approx(direct, rel=1e-3)
    assert optimum["variables"][0]["at_bound"] is None and optimum["objective"]["value"] == pytest.approx(0, abs=0.05)
    assert doc["units"] == original["units"]


def test_maximum_at_a_bound_and_at_a_constraint():
    problem = {"goal": "maximize", "objective": T_OUT, "variables": [{"variable": HEATER_T, "lower": 310, "upper": 340}]}
    free = ok(study(heater_doc({"temperature": q(320, "K")}), optimize=problem))["optimum"]
    assert free["objective"]["value"] == pytest.approx(340) and free["variables"][0]["at_bound"] == "upper"
    limit = ENGINE.simulate(heater_doc({"temperature": q(327, "K")})).document["results"]["units"]["H-1"]["duty"]["value"]
    held = ok(study(heater_doc({"temperature": q(320, "K")}), optimize={
        **problem, "constraints": [{"observe": DUTY, "upper": limit}]}))["optimum"]
    assert held["objective"]["value"] == pytest.approx(327, abs=0.01) and held["active_constraints"] == 1


def test_two_inputs_with_a_constraint():
    # Minimise (T−330)² + (P−1.5)² subject to T/10 + P... scaled so that the optimum is on the line t + p = 1.
    formula = {"id": "f", "expression": "((T-300)/40 - 0.8)**2 + ((P/100000) - 1.8)**2", "variables": {"T": T_OUT, "P": ref("stream", "S2", "pressure")}}
    line = {"id": "g", "expression": "(T-300)/40 + P/100000 - 1", "variables": formula["variables"]}
    r = ok(study(heater_doc({"temperature": q(310, "K"), "pressure": q(110000, "Pa")}), formulas=[formula, line], optimize={
        "goal": "minimize", "objective": ref("formula", "f"),
        "variables": [{"variable": HEATER_T, "lower": 300, "upper": 340}, {"variable": HEATER_P, "lower": 100000, "upper": 200000}],
        "constraints": [{"observe": ref("formula", "g"), "upper": 1.0}]}))["optimum"]
    # By symmetry: t = p = 0.5, i.e. 320 K and 1.5 bar, objective 2·0.3².
    T, P = (v["value"]["value"] for v in r["variables"])
    assert T == pytest.approx(320, abs=0.2) and P == pytest.approx(150000, abs=500)
    assert r["objective"]["value"] == pytest.approx(0.18, abs=1e-4)


def test_utility_cost_as_objective():
    r = ok(study(heater_doc({"temperature": q(330, "K")}), optimize={
        "goal": "minimize", "objective": ref("plant", "utilities", "annual_cost"),
        "variables": [{"variable": HEATER_T, "lower": 315, "upper": 340}]}))["optimum"]
    assert r["variables"][0]["at_bound"] == "lower" and r["objective"]["value"] > 0


def test_sensitivity_starts_from_the_optimum():
    r = ok(study(heater_doc({"temperature": q(320, "K"), "pressure": q(1e5, "Pa")}), formulas=[miss(325)], optimize={
        "goal": "minimize", "objective": ref("formula", "miss"), "variables": [{"variable": HEATER_T, "lower": 310, "upper": 340}]},
        sensitivity={"variable": HEATER_P, "values": [9e4, 1e5], "observe": [ref("formula", "miss"), T_OUT]}))
    assert [row["outputs"][1]["value"] for row in r["sensitivity"]["rows"]] == pytest.approx([325, 325], abs=0.1)


BOUNDS = [{"variable": HEATER_T, "lower": 310, "upper": 340}]


@pytest.mark.parametrize("parts,text", [
    ({"formulas": [{"id": "a", "expression": "x", "variables": {}}]}, "do not match"),
    ({"formulas": [{"id": "a", "expression": "b", "variables": {"b": ref("formula", "a")}}]}, "cycle"),
    ({"formulas": [{"id": "a", "expression": "1"}, {"id": "a", "expression": "2"}]}, "used twice"),
    ({"formulas": [{"id": "a", "expression": "x", "variables": {"x": DUTY}, "destination": HEATER_T}]}, "existing quantity"),
    ({"optimize": {"goal": "minimize", "objective": ref("formula", "none"), "variables": BOUNDS}}, "unknown formula"),
    ({"optimize": {"goal": "minimize", "objective": ref("plant", "utilities", "happiness"), "variables": BOUNDS}}, "unknown plant total"),
    ({"optimize": {"goal": "minimize", "objective": T_OUT, "variables": BOUNDS * 2}}, "no other writer"),
    ({"optimize": {"goal": "minimize", "objective": T_OUT, "variables": BOUNDS, "constraints": [{"observe": T_OUT, "lower": 400}]}}, "meets the constraints"),
    ({"optimize": {"goal": "minimize", "objective": ref("unit", "H-1", "nothing"), "variables": BOUNDS}}, "no trial"),
])
def test_invalid_studies(parts, text):
    assert text in detail(study(heater_doc({"temperature": q(320, "K")}), **parts))


def column_search(purity=0.99, recovery=0.952, feed_bounds=(9, 11)):
    from test_unit_models import stage_column

    doc = stage_column(number_of_stages=q(20, "1"), feed_stage=q(10, "1"),
                       reflux_ratio=q(2, "1"), top_rate=q(48, "mol/s"))
    return study(doc, optimize={
        "goal": "minimize", "objective": ref("unit", "U", "reboiler_duty"),
        "variables": [{"variable": ref("unit", "U", name), "lower": lo, "upper": hi, "integer": True}
                      for name, (lo, hi) in [("number_of_stages", (19, 21)), ("feed_stage", feed_bounds)]],
        "constraints": [{"observe": ref("stream", "OUT0", "mole_fraction.benzene"), "lower": purity},
                        {"observe": ref("stream", "OUT0", "recovery.benzene"), "lower": recovery}],
    })


def test_integer_column_with_purity_and_recovery():
    result = column_search()
    optimum = ok(result)["optimum"]
    assert optimum["evaluations"] == 9
    assert optimum["failed"] == 0
    assert all(type(v["value"]["value"]) is int for v in optimum["variables"])
    top = result.document["results"]["streams"]["OUT0"]
    purity = top["mole_fractions"]["benzene"]
    assert purity >= 0.99
    assert purity * top["molar_flow"]["value"] / 50 >= 0.952


@pytest.mark.parametrize("kwargs,reason,field", [
    ({"recovery": 0.97}, "infeasible", "recovery.benzene"),
    ({"purity": 1.0, "recovery": 0}, "infeasible", "mole_fraction.benzene"),
    ({"feed_bounds": (22, 23)}, "no_solved_trial", "did not converge"),
])
def test_column_search_failures(kwargs, reason, field):
    result = column_search(**kwargs)
    assert field in detail(result)
    assert next(i for i in result.issues if i.code == "invalid_study").params["reason"] == reason


def test_mixed_search_uses_integer_trials_and_continuous_inputs():
    result = study(heater_doc({"temperature": q(310, "K"), "pressure": q(110000, "Pa")}), optimize={
        "goal": "maximize", "objective": T_OUT,
        "variables": [{"variable": HEATER_T, "lower": 300, "upper": 340, "integer": True},
                      {"variable": HEATER_P, "lower": 100000, "upper": 200000}],
        "constraints": [{"observe": T_OUT, "upper": 326.5}]})
    optimum = ok(result)["optimum"]
    assert optimum["objective"]["value"] == 326
    assert type(optimum["variables"][0]["value"]["value"]) is int


def test_unknown_component_is_not_zero_purity():
    result = study(heater_doc({"temperature": q(310, "K")}), optimize={
        "goal": "maximize", "objective": ref("stream", "S2", "mole_fraction.unknown"),
        "variables": [{"variable": HEATER_T, "lower": 300, "upper": 340}]})
    assert "unknown component" in detail(result)
