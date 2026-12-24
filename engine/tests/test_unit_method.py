"""A property method and parameters of one unit (T344, T345)."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from test_reference_adapter import ENGINE, FLASH_DRUM

Q = lambda value, unit: {"value": value, "unit": unit}  # noqa: E731


def drum(own=None, flowsheet="PR"):
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": flowsheet}
    if own:
        case["units"][1]["thermo"] = own
    return case


def solved(case):
    result = ENGINE.simulate(case)
    assert result.converged, result.issues
    return result.document["results"], {i.code for i in result.issues}


def test_the_same_method_changes_nothing():
    (a, _), (b, codes) = solved(drum()), solved(drum({"package": "PR"}))
    assert not codes
    for sid, stream in a["streams"].items():
        assert b["streams"][sid]["mole_fractions"] == pytest.approx(stream["mole_fractions"], rel=1e-9)
        assert b["streams"][sid]["vapor_fraction"]["value"] == pytest.approx(stream["vapor_fraction"]["value"], abs=1e-9)
    assert b["units"]["F-101"]["duty"]["value"] == pytest.approx(a["units"]["F-101"]["duty"]["value"], rel=1e-9)
    assert abs(b["units"]["F-101"]["method_change"]["value"]) < 1


@pytest.mark.parametrize("own", ["IDEAL", "SRK"])
def test_the_unit_is_solved_as_if_the_flowsheet_had_its_method(own):
    (mixed, _), (whole, _) = solved(drum({"package": own})), solved(drum(flowsheet=own))
    for name in ("duty", "vapor_fraction"):
        assert mixed["units"]["F-101"][name]["value"] == pytest.approx(whole["units"]["F-101"][name]["value"], rel=1e-9)
    assert mixed["streams"]["S2"]["mole_fractions"] == pytest.approx(whole["streams"]["S2"]["mole_fractions"], rel=1e-9)
    assert abs(mixed["units"]["F-101"]["method_change"]["value"]) > 1e3
    for entry in (mixed["balance"]["units"]["F-101"], mixed["balance"]["overall"]):
        assert abs(entry["energy_error"]["value"]) < 1e-9


def test_two_parameter_sets_in_one_flowsheet():
    """The drum with its own k_ij, the rest of the flowsheet with another one (T345)."""
    def kij(value):
        return [{"i": "benzene", "j": "toluene", "name": "kij", "value": value, "source": "user"}]
    case = drum({"package": "PR", "binary_parameters": kij(0.02)})
    case["thermo"]["binary_parameters"] = kij(0.0)
    alone = drum()
    alone["thermo"]["binary_parameters"] = kij(0.02)
    mixed, whole = solved(case)[0], solved(alone)[0]
    assert mixed["units"]["F-101"]["vapor_fraction"]["value"] == pytest.approx(whole["units"]["F-101"]["vapor_fraction"]["value"], rel=1e-9)


def test_a_stream_that_changes_phase_is_reported():
    # At the bubble point a small difference in k_ij decides; these values keep the stream next to it.
    kij = [{"i": "benzene", "j": "toluene", "name": "kij", "value": 0.0, "source": "user"}]
    case = drum({"package": "SRK", "binary_parameters": kij})
    case["thermo"]["binary_parameters"] = kij
    results, codes = solved(case)
    assert "method_phase_change" in codes
    assert results["streams"]["S3"]["vapor_fraction"]["value"] > 0.01


def test_boiling_water_keeps_its_vapour_fraction():
    """T and P do not fix a pure two-phase stream; steam tables in the heater, Peng–Robinson around it."""
    case = drum({"package": "IAPWS97"})
    case["components"] = [{"id": "water", "name": "Water", "cas": "7732-18-5"}]
    case["units"][1] = {"id": "F-101", "type": "heater", "specs": {"vapor_fraction": Q(0.4, "1"), "pressure": Q(2e5, "Pa")}, "thermo": {"package": "IAPWS97"}}
    case["units"] = [u for u in case["units"] if u["id"] != "VAP"]
    case["streams"] = [case["streams"][0], {"id": "S2", "from": {"unit": "F-101", "port": "out"}, "to": {"unit": "LIQ", "port": "in"}}]
    case["streams"][0]["state"]["mole_fractions"] = {"water": 1.0}
    results, _ = solved(case)
    assert results["streams"]["S2"]["vapor_fraction"]["value"] == pytest.approx(0.4, abs=1e-6)
    assert results["units"]["F-101"]["temperature"]["value"] == pytest.approx(393.36, abs=0.01)  # IAPWS-IF97 at 2 bar
    assert abs(results["balance"]["overall"]["energy_error"]["value"]) < 1e-9


@pytest.mark.parametrize("own, code", [({"package": "PITZER"}, "unsupported_thermo"), ({"package": "GERG2008"}, "gerg_component"),
                                       ({"package": "PR", "binary_parameters": [{"i": "benzene", "j": "nobody", "name": "kij", "value": 0.0, "source": "user"}]}, "unknown_component")])
def test_errors_point_to_the_unit(own, code):
    found = [i for i in ENGINE.simulate(drum(own)).issues if i.code == code]
    assert found and all(i.target.kind == "unit" and i.target.id == "F-101" for i in found)


def test_inside_a_recycle():
    case = json.loads((Path(__file__).parents[2] / "examples" / "hda-recycle-loop.opd.json").read_text())
    next(u for u in case["units"] if u["id"] == "F-1")["thermo"] = {"package": "SRK"}
    results, codes = solved(case)
    assert "recycle_converged" in codes
    assert abs(results["balance"]["overall"]["energy_error"]["value"]) < 1e-6
