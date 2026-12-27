"""Tray and packing hydraulics of a solved column (T156A)."""

import copy
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import hydraulics as module
from opd_engine.runtime import hydraulics, hydraulics_json, simulate

EXAMPLE = Path(__file__).parents[2] / "examples" / "benzene-toluene-rigorous-column.opd.json"
PACKING = {"unit": "T-1", "internals": "packing", "specific_area": 260.0, "voidage": 0.68, "c1": 32.0, "c2": 7.0, "c3": 1.0}


@pytest.fixture(scope="module")
def solved():
    result = simulate(json.loads(EXAMPLE.read_text()))
    assert result["document"]["results"]["converged"]
    return result["document"]


def ask(doc, **request):
    result = hydraulics(doc, {"unit": "T-1", **request})
    assert result["ok"], result["issues"]
    return result


def values(result, name):
    return result["columns"][name]["values"]


def codes(result):
    return {issue["code"] for issue in result["issues"]}


def test_flooding_coefficient_reads_like_the_chart():
    # A published worked example (University of Trieste, staged columns) reads 0.36 ft/s from Fair's chart
    # for 24 in spacing and a flow parameter of 0.055. The fitted equation is 7 % lower there.
    fit = module.flooding_coefficient(0.6096, 0.055, 0.020)
    assert 0.90 < fit / (0.36 * 0.3048) < 1.0
    assert module.flooding_coefficient(0.6, 0.1, 0.040) == pytest.approx(2 ** 0.2 * module.flooding_coefficient(0.6, 0.1, 0.020))


def test_weir_length():
    # Sinnott: a downcomer of 12 % of the section has a weir of about 0.76–0.77 diameters.
    assert module.weir_length(0.12) == pytest.approx(0.765, abs=0.01)
    assert module.weir_length(0.5) == pytest.approx(1.0, abs=1e-6)


def test_tray_constants_match_an_open_worked_example():
    """NPTEL course 103103027, module 7: chart readings of an acetone–water sieve tray column."""
    assert module.weep_constant(0.0615) == pytest.approx(30.3, abs=0.1)
    assert module.weep_constant(0.0547) == pytest.approx(30.2, abs=0.1)
    assert module.orifice_coefficient(0.489 / 3.26) == pytest.approx(0.88)
    weep = (module.weep_constant(0.0615) - 0.9 * (25.4 - 12)) / math.sqrt(2.08)
    assert weep == pytest.approx(12.6, abs=0.1)


def test_few_holes_lower_the_flooding_limit(solved):
    full, few = ask(solved, diameter=2.5), ask(solved, diameter=2.5, hole_area_fraction=0.08)
    assert values(few, "flooding") == pytest.approx([f / 0.9 for f in values(full, "flooding")])


def test_one_stage_by_hand():
    stage = {"stage": 2.0, "liquid": 10.0, "vapor": 10.0, "rho_l": 800.0, "rho_v": 4.0, "sigma": 0.020, "mu_v": 1e-5}
    settings = {name: default for name, (default, _, _) in module._TRAYS.items()}
    diameter, columns, totals, warnings = module._trays([stage], settings, 2.0)
    area = math.pi
    hole_velocity = 2.5 / (0.1 * 0.76 * area)
    crest = 0.75 * (10 / (800 * module.weir_length(0.12) * 2)) ** (2 / 3)
    loss = 0.051 * (hole_velocity / 0.84115) ** 2 * 4 / 800 + 0.05 + crest + 12.5 / 800
    assert diameter == 2.0 and not warnings
    assert columns["pressure_drop"]["values"][0] == pytest.approx(loss * 800 * 9.80665)
    assert columns["weeping"]["values"][0] == pytest.approx(
        (23.48 + 1.66 * math.log(1000 * (0.05 + crest)) - 0.9 * 20.4) / 2 / hole_velocity)
    parameter = math.sqrt(4 / 800)
    limit = module.flooding_coefficient(0.6, parameter, 0.020) * math.sqrt(796 / 4)
    assert columns["flooding"]["values"][0] == pytest.approx(2.5 / (0.88 * area) / limit)
    assert totals["actual_trays"][0] == 2


def test_diameter_meets_the_target(solved):
    result = ask(solved)
    assert result["sized"] and not result["issues"]
    assert max(values(result, "flooding")) == pytest.approx(0.8)
    # One row for each stage between condenser and reboiler.
    stages = len(solved["results"]["profiles"]["T-1"]["series"]["temperature"]["values"])
    assert values(result, "stage") == [float(n) for n in range(2, stages)]
    again = ask(solved, diameter=result["values"]["diameter"]["value"])
    assert values(again, "flooding") == pytest.approx(values(result, "flooding"))
    assert 600 < min(values(result, "pressure_drop")) and max(values(result, "pressure_drop")) < 1500


def test_small_columns_flood_and_large_ones_weep(solved):
    assert "tray_flooding" in codes(ask(solved, diameter=1.6))
    assert codes(ask(solved, diameter=3.2)) == {"tray_weeping"}
    assert "downcomer_backup" in codes(ask(solved, tray_spacing=0.3, diameter=2.1))


def test_stage_flows_balance(solved):
    """Liquid and vapour flows on the rows are the solver's, converted to mass."""
    from opd_engine.models import load

    rows = module._stages(load({k: v for k, v in solved.items() if k != "results"}), solved["results"], "T-1")
    top = [s for s in solved["streams"] if s["from"]["unit"] == "T-1"]
    flows = [solved["results"]["streams"][s["id"]]["mass_flow"]["value"] for s in top]
    # Above the feed, vapour minus liquid of the same envelope is the distillate: V(j+1) − L(j).
    assert min(abs(rows[1]["vapor"] - rows[0]["liquid"] - f) for f in flows) < 1e-3 * max(flows)


def test_packing(solved):
    result = hydraulics(solved, PACKING)
    assert result["ok"] and not result["issues"]
    assert max(values(result, "flooding")) == pytest.approx(0.7, rel=1e-6)
    gradient = values(result, "pressure_gradient")
    assert all(100 < g < 1000 for g in gradient)
    assert result["values"]["pressure_drop"]["value"] == pytest.approx(0.5 * sum(gradient))
    flooded = hydraulics(solved, {**PACKING, "diameter": 1.5})
    assert codes(flooded) == {"packing_flooding"}
    assert values(flooded, "pressure_gradient")[-1] is None and "pressure_drop" not in flooded["values"]


def test_packing_matches_the_published_example():
    """Stichlmair et al. (1989): 0.4 m/s gas and 5 mm/s liquid give 540 Pa/m; flooding at 0.639 m/s."""
    stage = {"stage": 2.0, "liquid": 6.0, "vapor": 2.0, "rho_l": 1200.0, "rho_v": 5.0, "sigma": 0.05, "mu_v": 5e-5}
    settings = {"hetp": 1.0, "flooding_target": 0.7, **{k: PACKING[k] for k in ("specific_area", "voidage", "c1", "c2", "c3")}}
    _, columns, totals, _ = module._packing([stage], settings, math.sqrt(4 / math.pi))
    assert totals["pressure_drop"][0] == pytest.approx(539.8768, rel=1e-4)
    assert columns["flooding"]["values"][0] == pytest.approx(0.4 / 0.6394323542746928, rel=1e-6)


@pytest.mark.parametrize("request_, code", [
    ({"unit": "nope"}, "hydraulics_column"), ({"internals": "bubble"}, "invalid_option"),
    ({"tray_spacing": 0.01}, "out_of_range"), ({"weir_height": "x"}, None), ({"hole_area_fraction": 0}, None),
    ({"diameter": -1}, None), ({"internals": "packing"}, None)])
def test_invalid_requests(solved, request_, code):
    result = hydraulics(solved, {"unit": "T-1", **request_})
    assert not result["ok"] and codes(result)
    if code:
        assert codes(result) == {code}


def test_needs_a_solved_column(solved):
    draft = {k: v for k, v in copy.deepcopy(solved).items() if k != "results"}
    assert codes(hydraulics(draft, {"unit": "T-1"})) == {"hydraulics_need_results"}


def test_json_call(solved):
    assert json.loads(hydraulics_json(json.dumps(solved), '{"unit": "T-1"}'))["ok"]


def test_tray_layout_by_hand():
    """Sinnott ch. 11: chord geometry, calming zones, triangular hole pitch and downcomer residence (T211)."""
    settings = {name: default for name, (default, _, _) in module._TRAYS.items()}
    layout, warnings = module.tray_layout(2.0, settings, [0.01, 0.02], [0.30, 0.25])
    v = {k: value for k, (value, _) in layout.items()}
    area = math.pi
    assert v["column_area"] == pytest.approx(area)
    assert v["downcomer_area"] == pytest.approx(0.12 * area) and v["active_area"] == pytest.approx(0.76 * area)
    # A segment of 12 % of the circle: its chord and height obey (θ − sin θ)/2π = 0.12.
    theta = 2 * math.asin(v["weir_ratio"])
    assert (theta - math.sin(theta)) / (2 * math.pi) == pytest.approx(0.12, rel=1e-9)
    assert v["downcomer_width"] == pytest.approx(1.0 - math.cos(theta / 2))
    segment = 0.5 * 1.0 ** 2 * (theta - math.sin(theta))
    assert segment == pytest.approx(v["downcomer_area"], rel=1e-9)
    weir = 2.0 * v["weir_ratio"]
    assert v["perforated_area"] == pytest.approx(0.76 * area - 2 * 0.05 * weir)
    assert v["hole_area"] / v["perforated_area"] == pytest.approx(0.907 * (0.005 / v["hole_pitch"]) ** 2)
    assert v["hole_count"] == math.floor(0.1 * 0.76 * area / (math.pi / 4 * 0.005 ** 2))
    assert v["downcomer_residence"] == pytest.approx(min(0.12 * area * 0.30 / 0.01, 0.12 * area * 0.25 / 0.02))
    assert v["liquid_load"] == pytest.approx(0.02 / weir)
    assert not warnings
    _, few = module.tray_layout(2.0, {**settings, "hole_area_fraction": 0.02}, [0.01], [0.3])
    assert few == {"tray_hole_pitch"}
    _, short = module.tray_layout(2.0, settings, [1.0], [0.3])
    assert short == {"downcomer_residence"}


def test_layout_values_come_with_the_tray_answer(solved):
    result = ask(solved, diameter=2.4)
    v = result["values"]
    assert v["weir_length"]["value"] == pytest.approx(2.4 * v["weir_ratio"]["value"])
    assert v["flow_path_length"]["value"] == pytest.approx(2.4 - 2 * v["downcomer_width"]["value"])
    assert v["hole_count"]["value"] > 1000 and v["downcomer_residence"]["unit"] == "s"
    assert "column_area" not in ask(solved, **{k: v for k, v in PACKING.items() if k != "unit"})["values"]


def test_surface_tension_leaves_out_a_little_dissolved_gas():
    """Propane has no surface tension above 370 K; a trace of it must not stop the sizing of a hot pentane bottom."""
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.models import Flowsheet
    from opd_engine.synthesis.sequences import generate

    feed = json.loads((Path(__file__).parent / "data" / "screening_feeds.json").read_text())[5]
    assert "propane" in feed["document"]["name"]
    document = generate(feed["document"], feed["request"]).candidates[0].document
    thermo = _Thermo(Flowsheet.model_validate(document))
    T, P = 392.0, 9e5

    def sigma(*x, T=T):
        return module.surface_tension(thermo, T, P, list(x))

    pure = sigma(0, 0.01, 0.99)
    # A trace changes nothing, and much gas stops the calculation instead of a guess.
    assert sigma(1e-9, 0.01, 0.99) == pytest.approx(pure, rel=1e-6)
    assert sigma(0.05, 0.0095, 0.9405) == pytest.approx(pure, rel=1e-6)
    assert sigma(0.2, 0.01, 0.79) is None
    # Below 0.95 of the critical temperature every component counts.
    assert sigma(0.05, 0.0095, 0.9405, T=330.0) != pytest.approx(sigma(0, 0.01, 0.99, T=330.0), rel=1e-3)
