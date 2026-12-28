import json
from copy import deepcopy

import pytest

pytest.importorskip("thermo")

from opd_engine.templates.routes import Route, _product_rate, compare_routes, route_inventory


@pytest.fixture
def basis():
    # Synthetic prices and indices used only to check basis propagation.
    def price(value):
        return {"value": value, "source": "test price sheet"}

    return {"capacity": 20.0, "purity": 1.0, "operating_hours": 1000.0, "year": 2020,
            "cost_index": price(500.0), "feed_prices": {"water": price(0.5)},
            "utility_prices": {"electricity": price(2e-8)}}


@pytest.fixture
def synthetic_routes(tmp_path):
    """Two small, fully connected test routes, each starting at a different load."""
    def quantity(value, unit):
        return {"value": value, "unit": unit}

    routes = []
    for name, flow, pressures in (("one-pump", 40., [5e5]), ("two-pumps", 80., [3e5, 5e5])):
        units = [{"id": "feed", "type": "feed"}]
        for i, pressure in enumerate(pressures):
            units.append({"id": f"P{i}", "type": "pump", "specs": {
                "pressure": quantity(pressure, "Pa"), "efficiency": quantity(0.8, "1")}})
        units.append({"id": "product", "type": "product"})
        streams = [
            {"id": f"S{i}", "from": {"unit": a["id"], "port": "out"},
             "to": {"unit": b["id"], "port": "in"}}
            for i, (a, b) in enumerate(zip(units, units[1:]))
        ]
        streams[0]["state"] = {"molar_flow": quantity(flow, "mol/s"), "temperature": quantity(300., "K"),
                               "pressure": quantity(101325., "Pa"), "mole_fractions": {"water": 1.0}}
        example = name + ".opd.json"
        doc = {"format": "opd-flowsheet", "version": "0.1", "name": name, "units": units, "streams": streams,
               "components": [{"id": "water", "name": "Water", "cas": "7732-18-5"}],
               "thermo": {"package": "PR"}}
        meta = {"version": "1", "example": example, "category": "water", "source": "synthetic test",
                "assumptions": ["fixed topology"], "alternatives": [], "validation": "unverified", "cases": [],
                "variables": [{"kind": "stream", "id": "S0", "field": "molar_flow", "unit": "mol/s",
                               "limits": {"lower": 0., "upper": flow, "source": "synthetic test envelope"}}]}
        (tmp_path / example).write_text(json.dumps(doc), encoding="utf-8")
        (tmp_path / (name + ".template.json")).write_text(json.dumps(meta), encoding="utf-8")
        routes.append(Route(example, {"water": ("water", streams[-1]["id"])}, {"S0": "water"}, scale_load=True))
    return tmp_path, routes


def compare(basis, synthetic_routes):
    root, routes = synthetic_routes
    return compare_routes("water", basis, examples=root, routes=routes)


def test_real_inventory_and_route_counts(basis):
    inventory = route_inventory()
    assert len(inventory["benzene"]) == 3
    assert len(inventory["toluene"]) == len(inventory["p-xylene"]) == 2
    assert set(inventory["p-xylene"]) == {"patil-direct", "patil-indirect"}
    assert compare_routes("nacl", basis)["status"] == "one route only"
    assert compare_routes("methanol", basis)["status"] == "no route"
    answer = compare_routes("p-xylene", basis | {"capacity": 1e6})
    assert answer["status"] == "not comparable"
    assert [row["route"] for row in answer["rows"]] == inventory["p-xylene"]
    assert {row["refusal"]["code"] for row in answer["rows"]} == {"outside_template_range"}


def test_same_capacity_and_year_apply_to_both_routes(basis, synthetic_routes):
    initial = deepcopy(basis)
    answer = compare(basis, synthetic_routes)
    assert answer["status"] == "comparable", answer
    assert answer["basis"]["year"] == 2020
    for row, factor in zip(answer["rows"], (0.5, 0.25), strict=True):
        values = row["values"]
        assert values["scale"]["value"] == pytest.approx(factor)
        assert values["capacity"]["value"] == pytest.approx(20.)
        # Hand calculation on the pure water test feed using 18.01528 g/mol.
        assert values["annual_feed_cost"]["value"] == pytest.approx(20 * 0.01801528 * 3600 * 1000 * 0.5)
        assert values["annual_utility_cost"]["value"] > 0
        assert all(cell["source"] for cell in values.values())
    assert basis == initial
    later = compare(basis | {"year": 2030, "cost_index": {"value": 750., "source": "test index"}},
                    synthetic_routes)
    assert later["basis"]["year"] == 2030
    for old, new in zip(answer["rows"], later["rows"], strict=True):
        assert new["values"]["total_module_cost"]["value"] == pytest.approx(
            1.5 * old["values"]["total_module_cost"]["value"])
        assert new["values"]["annual_feed_cost"] == old["values"]["annual_feed_cost"]
        assert old["feed_cost_records"][0]["date"] == "2020"
        assert new["feed_cost_records"][0]["date"] == "2030"


def test_purity_and_capacity_refusals(basis, synthetic_routes):
    root, routes = synthetic_routes
    path = root / routes[0].example
    doc = json.loads(path.read_text())
    doc["components"].append({"id": "methanol", "name": "Methanol", "cas": "67-56-1"})
    doc["streams"][0]["state"]["mole_fractions"] = {"water": 0.9, "methanol": 0.1}
    path.write_text(json.dumps(doc))
    answer = compare(basis, synthetic_routes)
    assert answer["status"] == "not comparable"
    assert answer["rows"][0]["refusal"]["code"] == "purity_not_reached"
    assert "total_module_cost" not in answer["rows"][0]["values"]
    answer = compare(basis | {"capacity": 100.0}, synthetic_routes)
    assert {row["refusal"]["code"] for row in answer["rows"]} == {"outside_template_range"}


@pytest.mark.parametrize(("field", "key"), [("feed_prices", "water"), ("utility_prices", "electricity")])
def test_missing_price_is_a_refusal(basis, synthetic_routes, field, key):
    answer = compare(basis | {field: {}}, synthetic_routes)
    for row in answer["rows"]:
        assert row["refusal"] == {"code": "missing_price", "kind": field, "key": key}
        assert "total_module_cost" not in row["values"]


def test_refuses_open_boundary(basis, synthetic_routes):
    root, routes = synthetic_routes
    path = root / routes[0].example
    doc = json.loads(path.read_text())
    doc["streams"].pop()
    path.write_text(json.dumps(doc))
    assert compare(basis, synthetic_routes)["rows"][0]["refusal"]["code"] == "open_loop"


def test_refuses_uncosted_process_unit(basis, synthetic_routes):
    root, routes = synthetic_routes
    path = root / routes[0].example
    doc = json.loads(path.read_text())
    outlet = doc["streams"][-1]
    doc["units"].append({"id": "V", "type": "valve", "specs": {"pressure": {"value": 4e5, "unit": "Pa"}}})
    doc["streams"].append({"id": "valve-in", "from": outlet["from"], "to": {"unit": "V", "port": "in"}})
    outlet["from"] = {"unit": "V", "port": "out"}
    path.write_text(json.dumps(doc))
    row = compare(basis, synthetic_routes)["rows"][0]
    assert row["refusal"]["code"] == "unit_without_cost", row
    assert row["refusal"]["units"] == ["V"]
    assert "total_module_cost" not in row["values"]


def test_filter_cake_purity_counts_crystals_and_entrained_liquor():
    # A synthetic cake with about one mole per second of Na2SO4:10H2O
    # and two moles per second of liquor. Round the molecular weight
    # from the stoichiometric formula to 322.2 g/mol for this check.
    doc = {"components": [{"id": "glauber", "cas": "7727-73-3"}],
           "results": {"streams": {"cake": {"molar_flow": {"value": 2.0, "unit": "mol/s"},
                                           "mole_fractions": {"glauber": 0.0},
                                           "solids": {"glauber": {"mass_flow": 0.3222}}}}}}
    capacity, purity = _product_rate(doc, "cake", "glauber")
    assert capacity == pytest.approx(1.0, rel=1e-4)
    assert purity == pytest.approx(1 / 3, rel=1e-4)
