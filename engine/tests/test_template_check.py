"""T1533 must reject a broken saved project and a growing reference gap."""

from pathlib import Path
import sys

import pytest

pytest.importorskip("thermo")
REPLAY = Path(__file__).resolve().parents[2] / "validation" / "templates"
sys.path.insert(0, str(REPLAY))

import check_templates as gate  # noqa: E402


def test_broken_template_fails_the_gate(monkeypatch, capsys):
    path = gate.ROOT / "examples" / "flash-drum.template.json"
    meta = gate.read(path)
    doc = gate.read(path.parent / meta["example"])
    monkeypatch.setattr(gate, "projects", lambda: iter([(path, meta, doc)]))
    assert gate.main() == 0
    flash = next(u for u in doc["units"] if u["type"] == "flash")
    flash["specs"]["pressure"]["value"] = -1
    assert gate.main() == 1
    output = capsys.readouterr().out
    assert "**Failure** flash-drum / saved point:" in output


def test_d961_exact_inputs_and_coupled_capacity():
    path = gate.ROOT / "examples" / "hda-benzene-plant-template.template.json"
    template = gate.Template.model_validate(gate.read(path))
    doc = gate.read(path.parent / template.example)
    points = list(gate.endpoints(template, doc))
    assert len(points) == 4
    assert all(is_open for _, _, is_open in points)
    zero = points[0][1]
    assert all(s.get("state", {}).get("molar_flow", {}).get("value", 0) == 0 for s in zero["streams"])
    assert template.variables[0].value(doc) > 0


def test_gap_requires_the_same_measurement_and_cannot_grow():
    row = {"status": "gap", "path": "units.COMP.power", "label": {"en": "Fluid compression power"},
           "unit": "kW", "reference": 0.198, "tolerance": 0.04252525252525253,
           "absolute": False, "deviation": 0.3}
    template = gate.Template.model_validate(
        gate.read(gate.ROOT / "examples/templates/r134a-biomass-loop.template.json"))
    records = gate.gap_records(template)
    assert gate.known_gap("r134a-biomass-loop", row, records)
    for changed in ({"deviation": -0.31}, {"deviation": None}, {"unit": "kJ/kg"}, {"status": "fail"},
                    {"tolerance": 0.05}, {"label": {"en": "New measurement"}}):
        assert not gate.known_gap("r134a-biomass-loop", {**row, **changed}, records)
