"""Hand balances and atom economies for solved-document green metrics."""

import json

import pytest

pytest.importorskip("thermo")

from opd_engine.green_metrics import green_metrics

DME = {"methanol": -2, "dme": 1, "water": 1}
FATES = {"W": "waste", "A": "water"}


def plant():
    components = [{"id": i, "name": i, "cas": cas} for i, cas in (
        ("methanol", "67-56-1"), ("dme", "115-10-6"), ("water", "7732-18-5"),
        ("benzene", "71-43-2"), ("hydrogen", "1333-74-0"), ("cyclohexane", "110-82-7"))]
    units = [{"id": uid, "type": kind} for uid, kind in (
        ("F", "feed"), ("R", "conversion_reactor"), ("S", "component_splitter"),
        ("P", "product"), ("W", "product"), ("A", "product"))]
    units[1]["options"] = {"reactions": [{"stoichiometry": DME, "desired_product": "dme"}]}
    streams, states = [], {}
    for start, end, flow, fractions in (
            ("F", "R", 3, {"methanol": 1}), ("R", "S", 3, {"methanol": 1/3, "water": 1/3, "dme": 1/3}),
            ("S", "P", 1, {"dme": 1}), ("S", "W", 1.25, {"methanol": .8, "water": .2}),
            ("S", "A", .75, {"water": 1})):
        sid = start + end
        streams.append({"id": sid, "from": {"unit": start, "port": "out"}, "to": {"unit": end, "port": "in"}})
        states[sid] = {"molar_flow": {"value": flow, "unit": "mol/s"}, "mole_fractions": fractions}
    return {"format": "opd-flowsheet", "version": "0.1", "name": "methanol dehydration",
            "thermo": {"package": "IDEAL"}, "components": components, "units": units, "streams": streams,
            "results": {"converged": True, "streams": states}}


def test_reactor_boundary_by_hand():
    r = green_metrics(plant(), {"feeds": ["F"], "outlets": FATES})
    assert r["ok"] and not r["issues"], r
    # Integer atomic masses give 32, 46 and 18 g/mol for methanol, DME and water.
    # 3 mol/s methanol gives 1 DME, 1 water and 1 unreacted, i.e. 96 = 46+18+32.
    assert r["mass_in"] == pytest.approx(.096, rel=.002)
    assert r["product_mass"] == pytest.approx(.046, rel=.002)
    assert r["mass_balance_residual"] == pytest.approx(0, abs=1e-8)
    assert r["water_waste_mass"] == pytest.approx(.018, rel=.002)
    assert r["e_factor_with_water"] == pytest.approx(50/46, rel=.002)
    assert r["e_factor_without_water"] == pytest.approx(32/46, rel=.002)
    assert r["pmi"] == pytest.approx(96/46, rel=.002)
    assert r["pmi"] == pytest.approx(1 + r["e_factor_with_water"], abs=1e-7)
    assert r["reactions"][0]["atom_economy"] == pytest.approx(46/64, rel=.002)
    assert r["reaction_mass_efficiency"] == pytest.approx(46/96, rel=.002)
    assert r["carbon_efficiency"] == pytest.approx(2/3)
    assert [b["stream"] for b in r["boundary"]["feeds"]] == ["FR"]
    assert {b["stream"]: b["fate"] for b in r["boundary"]["outlets"]} == {
        "SP": "product", "SW": "waste", "SA": "water"}
    json.dumps(r, allow_nan=False)


def test_atom_economy_from_request_and_document_reference():
    r = green_metrics(plant(), {"outlets": FATES, "reactions": [
        {"unit": "R", "reaction": 1, "desired_product": "dme"},
        {"stoichiometry": {"benzene": -1, "hydrogen": -3, "cyclohexane": 1},
         "desired_product": "cyclohexane"}]})
    assert r["ok"], r
    # Dehydration: 2 CH3OH -> CH3OCH3 + H2O gives 46/(2*32).
    # Hydrogenation: C6H6 + 3 H2 -> C6H12 gives 84/(78+6), all atoms in product.
    assert [row["atom_economy"] for row in r["reactions"]] == pytest.approx([46/64, 1], rel=.002)
    assert r["reaction_mass_efficiency"] is None


def test_recovered_outlet_and_open_balance():
    doc = plant()
    r = green_metrics(doc, {"outlets": {**FATES, "W": "recovered"}})
    assert r["ok"] and not r["issues"]
    assert r["e_factor_without_water"] == 0
    assert r["recovered_mass"] == pytest.approx(.032 + .25 * .018, rel=.002)
    assert r["pmi"] == pytest.approx(1 + r["e_factor_with_water"] + r["recovered_mass"] / r["product_mass"])
    r = green_metrics(doc, {"outlets": {**FATES, "A": "exclude"}})
    assert r["ok"] and r["issues"][0]["code"] == "mass_balance_open"
    assert r["mass_balance_residual"] == pytest.approx(.75 * .018, rel=.002)
    assert r["pmi"] == pytest.approx(
        1 + r["e_factor_with_water"] + r["mass_balance_residual"] / r["product_mass"])


@pytest.mark.parametrize("request_, code", [
    ({"outlets": {"P": "x"}}, "invalid_option"),
    ({"feeds": ["P"]}, "invalid_option"),
    ({"outlets": {**FATES, "P": "waste"}}, "footprint_no_product"),
    ({"reactions": [{"stoichiometry": DME, "desired_product": "methanol"}]}, "invalid_reaction"),
    ({"reactions": [{"stoichiometry": {"methanol": -1, "dme": 1}, "desired_product": "dme"}]},
     "unbalanced_reaction"),
])
def test_bad_input(request_, code):
    r = green_metrics(plant(), request_)
    assert not r["ok"] and r["issues"][0]["code"] == code
    json.dumps(r, allow_nan=False)


def test_no_solved_boundary():
    doc = plant()
    del doc["results"]["streams"]["FR"]
    r = green_metrics(doc, {})
    assert not r["ok"] and r["issues"][0]["code"] == "utilities_need_results"


def test_product_component_makes_the_rest_of_the_product_stream_waste():
    fates = {"P": "waste", "W": "product", "A": "water"}
    r = green_metrics(plant(), {"outlets": fates, "product_components": ["methanol"]})
    # W carries 32 g/s of methanol and 4.5 g/s of water; the waste is 46 (DME) + 13.5 + 4.5 g/s.
    assert r["product_mass"] == pytest.approx(.032, rel=.002)
    assert r["e_factor_with_water"] == pytest.approx(64/32, rel=.002)
    assert r["e_factor_without_water"] == pytest.approx(46/32, rel=.002)
    assert r["pmi"] == pytest.approx(1 + r["e_factor_with_water"], abs=1e-7)
    assert r["carbon_efficiency"] == pytest.approx(1/3, rel=1e-6)
    row = next(o for o in r["boundary"]["outlets"] if o["unit"] == "W")
    assert row["impurities"] == pytest.approx(.0045, rel=.002)
    for wrong in ([], ["ethanol"], "methanol"):
        assert not green_metrics(plant(), {"outlets": fates, "product_components": wrong})["ok"]


def test_runtime_entry_answers_in_json():
    from opd_engine.runtime import green_metrics_json

    r = json.loads(green_metrics_json(json.dumps(plant()), json.dumps({"outlets": FATES})))
    assert r["ok"] and r["pmi"] > 1
