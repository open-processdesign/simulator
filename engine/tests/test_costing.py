"""Equipment costs from the results of a flowsheet (T154A)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.costing import _DATA, _base_cost, _tray_factor, vessel_pressure_factor
from opd_engine.runtime import costing, costing_json, simulate

EXAMPLES = Path(__file__).parents[2] / "examples"


def solved(kind, results, specs=None, pressure=101325.0, T_in=300.0, T_out=300.0):
    ends = [("A", "out", "U", "in", T_in), ("U", "out", "B", "in", T_out)]
    return {
        "units": [{"id": "U", "type": kind, "specs": specs or {}}],
        "streams": [{"id": f"S{i}", "from": {"unit": a, "port": p}, "to": {"unit": b, "port": q}}
                    for i, (a, p, b, q, _) in enumerate(ends)],
        "results": {"converged": True, "units": {"U": {k: {"value": v, "unit": ""} for k, v in results.items()}},
                    "streams": {f"S{i}": {"temperature": {"value": e[4]}, "pressure": {"value": pressure}} for i, e in enumerate(ends)}}}


def rows(result):
    assert result["ok"], result["issues"]
    return {r["equipment"]: r for r in result["equipment"]}


def cost(row, key="purchase_cost"):
    return row[key]["value"]


def test_exchanger_by_hand():
    # 100 m²: log Cp = 4.3247 − 0.3030·2 + 0.1634·4 = 4.3723; below 5 bar gauge the factor is 1.
    r = costing(solved("heat_exchanger", {"area": 100.0}), {})
    row = rows(r)["fixed_tube_sheet"]
    assert cost(row) == pytest.approx(10 ** 4.3723, rel=1e-9)
    assert cost(row, "bare_module_cost") == pytest.approx(10 ** 4.3723 * 3.29, rel=1e-9)
    assert r["totals"]["total_module_cost"]["value"] == pytest.approx(1.18 * 3.29 * 10 ** 4.3723)
    assert r["totals"]["grassroots_cost"]["value"] == pytest.approx(1.68 * 3.29 * 10 ** 4.3723)
    assert r["complete"] and r["issues"] == []


def test_pressure_material_and_index():
    P = (20 + 1.01325) * 1e5
    s = math.log10(20)
    factor = 10 ** (0.03881 - 0.11272 * s + 0.08183 * s * s)
    row = rows(costing(solved("heat_exchanger", {"area": 100.0}, pressure=P), {"cepci": 794, "materials": {"U": "SS"}}))["fixed_tube_sheet"]
    assert row["pressure_factor"]["value"] == pytest.approx(factor)
    assert cost(row, "bare_module_cost") == pytest.approx(2 * 10 ** 4.3723 * (1.63 + 1.66 * 2.7 * factor))
    assert cost(row, "base_module_cost") == pytest.approx(2 * 10 ** 4.3723 * 3.29)


def test_range_limits():
    big = rows(costing(solved("heat_exchanger", {"area": 2500.0}), {}))["fixed_tube_sheet"]
    third = rows(costing(solved("heat_exchanger", {"area": 2500 / 3}), {}))["fixed_tube_sheet"]
    assert big["items"] == 3 and cost(big) == pytest.approx(3 * cost(third))
    r = costing(solved("heat_exchanger", {"area": 5.0}), {})
    edge = rows(costing(solved("heat_exchanger", {"area": 10.0}), {}))["fixed_tube_sheet"]
    assert cost(rows(r)["fixed_tube_sheet"]) == pytest.approx(cost(edge) * 0.5 ** 0.6)
    assert [i["code"] for i in r["issues"]] == ["cost_extrapolated"]
    # Above the pressure range there is no number at all.
    r = costing(solved("heat_exchanger", {"area": 100.0}, pressure=2e7), {})
    assert r["equipment"] == [] and not r["complete"]


def test_vessel_and_tray_factors():
    # 2 m, 10 barg: (11·2/(2(850 − 6.6)) + 0.00315)/0.0063
    assert vessel_pressure_factor(10, 2) == pytest.approx((22 / 1686.8 + 0.00315) / 0.0063)
    assert vessel_pressure_factor(0, 1) == 1 and vessel_pressure_factor(-0.9, 1) == 1.25
    assert _tray_factor(19.999) == pytest.approx(1, abs=0.01) and _tray_factor(5) > 1


def test_every_correlation_rises_with_size():
    # Exchanger-type fits are flat at their small end; a sign error in a coefficient would show.
    for name, data in _DATA.items():
        low, high = data["range"]
        assert _base_cost(data, high) > 1.5 * _base_cost(data, low), name
        assert 1 < _base_cost(data, low) < _base_cost(data, high) < 5e7, name


def test_heater_is_sized_with_its_utility():
    # 1 MW from 300 to 420 K with low-pressure steam at 433.2 K, U = 500 W/m²/K.
    r = costing(solved("heater", {"duty": 1e6}, T_in=300.0, T_out=420.0), {})
    a, b = 433.17 - 420, 433.17 - 300
    assert rows(r)["fixed_tube_sheet"]["size"]["value"] == pytest.approx(1e6 / 500 / ((b - a) / math.log(b / a)), rel=2e-3)
    fired = rows(costing(solved("heater", {"duty": 1e7}, T_in=300.0, T_out=800.0), {}))
    assert set(fired) == {"fired_heater"} and fired["fired_heater"]["size"]["value"] == pytest.approx(1e4)


def test_machines_and_reactor():
    assert set(rows(costing(solved("compressor", {"power": 1e6}), {}))) == {"centrifugal_compressor", "electric_drive"}
    assert set(rows(costing(solved("expander", {"power": 1e6}), {}))) == {"axial_gas_turbine"}
    vessel = rows(costing(solved("cstr", {}, {"volume": {"value": 10.0, "unit": "m3"}}), {}))["vertical_vessel"]
    assert cost(vessel) == pytest.approx(10 ** (3.4974 + 0.4485 + 0.1074))
    assert cost(vessel, "bare_module_cost") == pytest.approx(4.07 * cost(vessel))


def test_column_with_trays():
    column = {"column_diameter": 1.5, "column_active_height": 12.0, "column_actual_trays": 24.0}
    r = rows(costing(solved("distillation_column", column), {}))
    area = math.pi / 4 * 1.5 ** 2
    assert r["sieve_trays"]["items"] == 24
    assert cost(r["sieve_trays"]) == pytest.approx(24 * _base_cost(_DATA["sieve_trays"], area))
    assert r["vertical_vessel"]["size"]["value"] == pytest.approx(area * 16)
    packed = rows(costing(solved("distillation_column", {k: v for k, v in column.items() if "trays" not in k}), {}))
    assert packed["loose_packing"]["size"]["value"] == pytest.approx(area * 12)


def test_solved_example():
    doc = json.loads((EXAMPLES / "benzene-toluene-rigorous-column.opd.json").read_text(encoding="utf-8"))
    r = json.loads(costing_json(json.dumps(simulate(doc)["document"]), "{}"))
    found = {(x["unit"], x["equipment"]) for x in r["equipment"]}
    assert {("P-1", "centrifugal_pump"), ("T-1", "fixed_tube_sheet"), ("T-1", "kettle_reboiler")} <= found
    # The column has no internals in this file, so its shell cannot be costed.
    assert "cost_size_missing" in {i["code"] for i in r["issues"]} and not r["complete"]


@pytest.mark.parametrize("doc,request_,code", [
    ({"units": []}, {}, "costing_needs_results"),
    (solved("pump", {"power": 1e4}), {"materials": {"U": "gold"}}, "cost_material"),
    (solved("pump", {"power": 1e4}), {"materials": {"X": "SS"}}, "cost_material"),
    (solved("pump", {"power": 1e4}), {"cepci": -5}, "out_of_range"),
    (solved("pump", {"power": 1e4}), {"heat_transfer_coefficient": 0}, "out_of_range"),
])
def test_invalid_requests(doc, request_, code):
    r = costing(doc, request_)
    assert not r["ok"] and [i["code"] for i in r["issues"]] == [code]


def test_table_a1_against_an_open_transcription():
    """K1–K3 and size ranges as printed in OpenPyTEA 3.2.3, cost_correlations.csv, after Turton table A.1."""
    table = {
        "centrifugal_pump": ((3.3892, 0.0536, 0.1538), (1, 300)),
        "centrifugal_compressor": ((2.2897, 1.3604, -0.1027), (450, 3000)),
        "electric_drive": ((1.956, 1.7142, -0.2282), (75, 2600)),
        "axial_gas_turbine": ((2.7051, 1.4398, -0.1776), (100, 4000)),
        "fixed_tube_sheet": ((4.3247, -0.303, 0.1634), (10, 1000)),
        "kettle_reboiler": ((4.4646, -0.5277, 0.3955), (10, 100)),
        "fired_heater": ((7.3488, -1.1666, 0.2028), (1000, 100000)),
        "vertical_vessel": ((3.4974, 0.4485, 0.1074), (0.3, 520)),
        "sieve_trays": ((2.9949, 0.4465, 0.3961), (0.07, 12.3)),
        "loose_packing": ((2.4493, 0.9744, 0.0055), (0.03, 628)),
    }
    assert {name: (row["K"], row["range"]) for name, row in _DATA.items()} == table
