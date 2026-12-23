"""Units written by the user in Python (T159K2)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.__main__ import main
from opd_engine.own_units import Stream
from opd_engine.runtime import simulate, validate

EXAMPLES = Path(__file__).parents[2] / "examples"
FLASH = EXAMPLES / "flash-drum.opd.json"


def flash_doc():
    return json.loads(FLASH.read_text(encoding="utf-8"))


def codes(result):
    return [i["code"] for i in result["issues"]]


def split(inlets, inputs):
    feed = inlets["in"]
    top = {"benzene": 0.6 * feed.flows["benzene"], "toluene": 0.1 * feed.flows["toluene"]}
    rest = {c: n - top[c] for c, n in feed.flows.items()}
    return ({"vapor": Stream(top, feed.pressure, vapor_fraction=1.0), "liquid": Stream(rest, feed.pressure, enthalpy=feed.enthalpy)},
            {"seen_temperature": (inputs["temperature"], "K")})


def test_a_function_replaces_the_unit():
    result = simulate(flash_doc(), own_units={"F-101": split})
    assert result["converged"], result["issues"]
    found = result["document"]["results"]
    streams = found["streams"]
    assert streams["S2"]["molar_flow"]["value"] == pytest.approx(35)
    assert streams["S2"]["mole_fractions"]["benzene"] == pytest.approx(30 / 35)
    assert streams["S2"]["vapor_fraction"]["value"] == pytest.approx(1)
    assert streams["S3"]["molar_flow"]["value"] == pytest.approx(65)
    assert found["units"]["F-101"]["seen_temperature"] == {"value": 368.15, "unit": "K"}
    assert codes(result) == []
    flow = lambda s: streams[s]["enthalpy_flow"]["value"]
    assert found["units"]["F-101"]["duty"]["value"] == pytest.approx(flow("S2") + flow("S3") - flow("S1"))


def test_heat_named_by_the_user_is_kept():
    def heated(inlets, inputs):
        streams, _ = split(inlets, inputs)
        return streams, {"duty": (5.0, "W")}

    result = simulate(flash_doc(), own_units={"F-101": heated})
    assert result["document"]["results"]["units"]["F-101"]["duty"]["value"] == 5.0
    assert "energy_balance_open" in codes(result)


def test_the_normal_engine_is_not_changed():
    before = simulate(flash_doc())
    simulate(flash_doc(), own_units={"F-101": split})
    assert simulate(flash_doc())["document"]["results"]["streams"] == before["document"]["results"]["streams"]


def test_the_same_equations_give_the_same_answer_in_a_recycle():
    """The mixer of the recycle loop written by hand equals the engine's own mixer."""
    doc = json.loads((EXAMPLES / "hda-recycle-loop.opd.json").read_text(encoding="utf-8"))
    mixer = next(u["id"] for u in doc["units"] if u["type"] == "mixer")

    def mix(inlets, inputs):
        total = sum(s.molar_flow for s in inlets.values())
        flows = {c: sum(s.flows[c] for s in inlets.values()) for c in next(iter(inlets.values())).flows}
        enthalpy = sum(s.molar_flow * (s.enthalpy or 0.0) for s in inlets.values()) / total
        return {"out": Stream(flows, min(s.pressure for s in inlets.values()), enthalpy=enthalpy)}

    own, engine = simulate(doc, own_units={mixer: mix}), simulate(doc)
    assert own["converged"] and engine["converged"], own["issues"]
    for sid, stream in engine["document"]["results"]["streams"].items():
        for name in ("temperature", "molar_flow"):
            assert own["document"]["results"]["streams"][sid][name]["value"] == pytest.approx(stream[name]["value"], rel=1e-4)


def test_a_unit_that_makes_matter_is_reported():
    def doubled(inlets, inputs):
        s = inlets["in"]
        return {"vapor": Stream(s.flows, s.pressure, 370.0), "liquid": Stream(s.flows, s.pressure, 350.0)}

    result = simulate(flash_doc(), own_units={"F-101": doubled})
    warning = next(i for i in result["issues"] if i["code"] == "own_unit_mass")
    assert warning["params"]["difference"] == pytest.approx(1.0)


@pytest.mark.parametrize("answer, text", [
    ({"vapor": Stream({"benzene": 1.0}, 1e5, 370.0)}, "liquid, vapor"),
    ({"vapor": Stream({"water": 1.0}, 1e5, 370.0), "liquid": Stream({}, 1e5, 300.0)}, "unknown components water"),
    ({"vapor": Stream({"benzene": -1.0}, 1e5, 370.0), "liquid": Stream({}, 1e5, 300.0)}, "negative"),
    ({"vapor": Stream({"benzene": 1.0}, 1e5), "liquid": Stream({}, 1e5, 300.0)}, "needs one of"),
    ({"vapor": Stream({"benzene": 1.0}, temperature=370.0), "liquid": Stream({}, 1e5, 300.0)}, "needs a pressure"),
    ({"vapor": 1, "liquid": 2}, "not a Stream"),
])
def test_wrong_answers_are_explained(answer, text):
    result = simulate(flash_doc(), own_units={"F-101": lambda inlets, inputs: answer})
    assert not result["converged"]
    issue = next(i for i in result["issues"] if i["code"] == "calculation_failed")
    assert text in issue["params"]["detail"] and issue["target"]["id"] == "F-101"


def test_an_unknown_id_is_an_error():
    with pytest.raises(ValueError, match="X-1"):
        simulate(flash_doc(), own_units={"X-1": split})
    with pytest.raises(ValueError, match="FEED"):
        simulate(flash_doc(), own_units={"FEED": split})


def test_command_line_with_the_example(capsys):
    assert main(["solve", str(FLASH), "--units", str(EXAMPLES / "own_units.py")]) == 0
    assert "S2" in capsys.readouterr().out


def test_command_line_reports_a_bad_file(tmp_path, capsys):
    path = tmp_path / "u.py"
    for code, text in (("x = 1", "needs UNITS"), ("1/0", "ZeroDivisionError"), ("UNITS = {'X-1': print}", "X-1")):
        path.write_text(code, encoding="utf-8")
        assert main(["solve", str(FLASH), "--units", str(path)]) == 2
        assert text in capsys.readouterr().err


def test_a_flowsheet_cannot_carry_code():
    """Code comes only from the caller: a file that holds some is refused."""
    doc = flash_doc()
    doc["own_units"] = {"F-101": "import os"}
    assert any(i["severity"] == "error" for i in (validate(doc)["issues"] if isinstance(validate(doc), dict) else validate(doc)))
