"""`opd compare`: the stream table of another program against the engine (T542)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.__main__ import main
from opd_engine.compare_table import TableError, compare, markdown, read_table

ROOT = Path(__file__).resolve().parents[2]
DRUM = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
# DWSIM solved it with k_ij = 0, ours is fitted to measurements (D430): the engines are compared with the same parameters.
DRUM["thermo"]["binary_parameters"] = [{"i": "benzene", "j": "toluene", "name": "kij", "value": 0.0, "source": "user"}]
RECORD = json.loads((Path(__file__).parent / "data" / "dwsim_shadow.json").read_text(encoding="utf-8"))
DRUM_FLOW = 0.02 * 100 / 45  # 0.02 of the feed in the vapour fraction, the limit of test_val_plants.py, as a share of the vapour
HDA = json.loads((Path(__file__).parent / "data" / "hda_chemcad_case.json").read_text(encoding="utf-8"))["streams"]


@pytest.fixture(scope="module")
def drum():
    return runtime.simulate(DRUM)["document"]


def table(streams, method="PR", names=None):
    """What a user would write, from {stream: {quantity: (value, unit)}}."""
    quantities = list(dict.fromkeys((q, u) for s in streams.values() for q, (_, u) in s.items()))
    lines = ["# program: DWSIM 10.3.0", f"# method: {method}", "stream,unit," + ",".join(streams)]
    lines += ["here,," + ",".join(names)] if names else []
    lines += [f"{q},{u}," + ",".join(str(s[q][0]) if q in s else "" for s in streams.values()) for q, u in quantities]
    return "\n".join(lines)


def dwsim(degrees=0.0):
    streams = {}
    for sid, s in RECORD["cases"]["flash drum (example)"]["streams"].items():
        streams[sid] = {"temperature": (round(s["temperature"] - 273.15 + degrees * (sid != "S1"), 4), "degC"), "pressure": (s["pressure"] / 1e5, "bar"),
                        "molar_flow": (s["molar_flow"] * 3.6, "kmol/h"), "mole_fractions.benzene": (s["x benzene"], "1")}
    return streams


def test_the_record_of_dwsim_as_a_table(drum):
    found = compare(drum, read_table(table(dwsim())), {"relative": DRUM_FLOW})
    assert found["same_problem"] and found["outside"] == 0 and len(found["rows"]) == 12
    assert [r["stream"] for r in found["rows"] if r["input"]] == ["S1"] * 4
    # The difference is that of the SI numbers, whatever the units of the table.
    row = next(r for r in found["rows"] if (r["stream"], r["quantity"]) == ("S2", "molar_flow"))
    ours = drum["results"]["streams"]["S2"]["molar_flow"]["value"]
    assert row["reference"] == pytest.approx(45.0) and row["deviation"] == pytest.approx((ours - 45.0) / 45.0)


def test_a_wrong_result_is_outside_and_a_wrong_feed_is_another_problem(drum):
    found = compare(drum, read_table(table(dwsim(degrees=1.5))))
    assert found["same_problem"] and {(r["stream"], r["quantity"]) for r in found["rows"] if r["quantity"] == "temperature" and r["status"] == "outside"} == {("S2", "temperature"), ("S3", "temperature")}
    streams = dwsim()
    streams["S1"]["temperature"] = (77.4, "degC")
    found = compare(drum, read_table(table(streams)))
    assert not found["same_problem"] and "Not the same problem" in markdown(found) and "a feed of the flowsheet" in markdown(found)
    assert not compare(drum, read_table(table(dwsim(), method="SRK")))["same_problem"]


def test_names_empty_cells_and_unknown_results(drum):
    streams = {str(k): s for k, s in enumerate(dwsim().values(), 1)}
    del streams["2"]["temperature"]
    streams["3"]["dielectric_constant"] = (2.0, "1")
    found = compare(drum, read_table(table(streams, names=["S1", "S2", "S3"])))
    assert not any((r["stream"], r["quantity"]) == ("S2", "temperature") for r in found["rows"]) and len(found["rows"]) == 11
    assert found["left_out"] == {"the engine gives no value": ["S3 dielectric_constant"]}


def test_enthalpies_are_compared_as_changes_only():
    solved = runtime.simulate(json.loads((ROOT / "examples" / "hda-chemcad-validation.opd.json").read_text(encoding="utf-8")))["document"]
    text = (ROOT / "validation" / "programs" / "hda-chemcad.csv").read_text(encoding="utf-8")
    found = compare(solved, read_table(text))
    assert found["same_problem"]
    changes = {r["stream"]: r for r in found["rows"] if r["quantity"] == "enthalpy_flow"}
    assert set(changes) == {"S2", "S4", "S7", "S10", "S24"}
    # Heater 5 of CHEMCAD: the difference of two printed enthalpies.
    assert changes["S7"]["reference"] == pytest.approx((HDA["7"]["enthalpy_MMBtu_h"] - HDA["6"]["enthalpy_MMBtu_h"]) * 1055.05585262e6 / 3600)
    assert changes["S7"]["value"] == pytest.approx(solved["results"]["units"]["E-5"]["duty"]["value"], rel=1e-6)
    moved = text.replace("enthalpy_from,,,1,", "enthalpy_from,,3,1,")
    assert moved != text and any("another content" in why and where == ["S1 enthalpy_flow"] for why, where in compare(solved, read_table(moved))["left_out"].items())


def test_the_kept_table_is_the_table_of_the_tests():
    streams = read_table((ROOT / "validation" / "programs" / "hda-chemcad.csv").read_text(encoding="utf-8"))["streams"]
    assert set(streams) == {f"S{k}" for k in HDA if k != "8"}
    for sid, s in streams.items():
        theirs = HDA[sid[1:]]
        assert s["temperature"] == pytest.approx(theirs["temperature_C"] + 273.15) and s["pressure"] == pytest.approx(theirs["pressure_bar"] * 1e5)
        assert s["molar_flow"] * 3.6 == pytest.approx(theirs["molar_flow_kmol_h"]) and s["vapor_fraction"] == theirs["vapor_fraction"]
        assert all(s[f"mass_flow.{c}"] * 3600 == pytest.approx(m) for c, m in theirs["component_flows_kg_h"].items())


@pytest.mark.parametrize("text, message", [
    ("", "first row"), ("stream,unit\n", "first row"),
    ("stream,unit,S1,S1\n", "same stream"), ("stream,unit,S1,S2\nhere,,S1,S1\n", "same stream"),
    ("stream,unit,S1\ntemperature,furlong,3\n", "unknown unit 'furlong'"), ("stream,unit,S1\ntemperature,K,\"3,5\"\n", "not a number"),
    ("stream,unit,S1\ntemperature,K,nan\n", "not a number"), ("stream,unit,S1\ntemperature,K,3,4\n", "more values"),
    ("stream,unit,S1\ntemperature,K,3\ntemperature,degC,3\n", "two rows"), ("stream,unit,S1\nenthalpy_from,,S9\n", "no stream 'S9'")])
def test_a_table_that_cannot_be_read_says_why(text, message):
    with pytest.raises(TableError, match=message):
        read_table(text)


def test_command_line(tmp_path, capsys):
    path, drum = tmp_path / "table.csv", tmp_path / "drum.opd.json"
    drum.write_text(json.dumps(DRUM), encoding="utf-8")
    path.write_text(table(dwsim()), encoding="utf-8")
    assert main(["compare", str(drum), str(path), "--relative", str(DRUM_FLOW)]) == 0
    assert "| temperature | 2 | 2 |" in capsys.readouterr().out
    path.write_text(table(dwsim(degrees=5)), encoding="utf-8")
    assert main(["compare", str(drum), str(path)]) == 1
    path.write_text("stream,unit,X9\ntemperature,K,3\n", encoding="utf-8")
    assert main(["compare", str(drum), str(path)]) == 2 and "no such stream in the flowsheet: X9" in capsys.readouterr().err
