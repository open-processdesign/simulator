"""Command line of the engine (T159K)."""

import csv
import io
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.__main__ import main

FLASH = Path(__file__).parents[2] / "examples" / "flash-drum.opd.json"


def test_solve_writes_the_document_and_the_table(tmp_path, capsys):
    out, table = tmp_path / "solved.opd.json", tmp_path / "streams.csv"
    assert main(["solve", str(FLASH), "-o", str(out), "--csv", str(table)]) == 0
    streams = json.loads(out.read_text(encoding="utf-8"))["results"]["streams"]
    rows = {row[0]: row for row in csv.reader(table.open(encoding="utf-8"))}
    assert rows["stream"][2:] == list(streams)
    assert float(rows["temperature"][2]) == streams["S1"]["temperature"]["value"]
    assert float(rows["mole_fractions.benzene"][3]) == pytest.approx(streams["S2"]["mole_fractions"]["benzene"])
    printed = capsys.readouterr().out.splitlines()
    assert printed[0].split() == ["stream", "unit", *streams] and any(line.startswith("molar_flow") for line in printed)


def test_inputs_can_be_changed(tmp_path, capsys):
    out = tmp_path / "solved.json"
    assert main(["solve", str(FLASH), "-q", "-o", str(out), "--set", "F-101.temperature=366", "--set", "S1.molar_flow=50"]) == 0
    streams = json.loads(out.read_text(encoding="utf-8"))["results"]["streams"]
    assert streams["S2"]["temperature"]["value"] == 366
    assert streams["S2"]["molar_flow"]["value"] + streams["S3"]["molar_flow"]["value"] == pytest.approx(50)
    assert capsys.readouterr().out == ""


def test_check_reads_standard_input(monkeypatch, capsys):
    doc = json.loads(FLASH.read_text(encoding="utf-8"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(doc)))
    assert main(["check", "-"]) == 0
    next(u for u in doc["units"] if u["id"] == "F-101").pop("specs")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(doc)))
    assert main(["check", "-"]) == 1
    assert "error: F-101" in capsys.readouterr().err


@pytest.mark.parametrize("args,text", [
    (["solve", "missing.json"], "cannot read"),
    (["solve", str(FLASH), "--set", "F-9.temperature=1"], "no unit or stream"),
    (["solve", str(FLASH), "--set", "F-101.volume=1"], "it has: temperature, pressure"),
])
def test_wrong_requests_are_explained(args, text, capsys):
    assert main(args) == 2
    assert text in capsys.readouterr().err


@pytest.mark.parametrize("change", ["F-101.temperature", "F-101.temperature=hot", "temperature=3", "F-101.temperature=nan"])
def test_malformed_change_is_refused(change):
    with pytest.raises(SystemExit) as stop:
        main(["solve", str(FLASH), "--set", change])
    assert stop.value.code == 2


def test_a_flowsheet_that_does_not_solve_has_an_exit_code(capsys):
    assert main(["solve", str(FLASH), "--set", "F-101.pressure=-5"]) == 1
    assert "not converged" in capsys.readouterr().err
