"""What the engine asks of an empty unit, as the input windows of the site are tested with (T1459).

`web/src/flowsheet/window/required.json` holds the answers for every type of the catalogue; the site
checks that each window has a place for them in its first section. After a change of what a unit needs:
`python engine/tests/test_window_inputs.py` writes the file anew.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from opd_engine.adapters.reference import ReferenceAdapter

FILE = Path(__file__).parents[2] / "web/src/flowsheet/window/required.json"
REQUIRED = json.loads(FILE.read_text(encoding="utf-8"))


def asked(unit_type: str, inlets: list[str], outlets: list[str]) -> list[dict]:
    """Codes and names of the errors of one unit without values, with every port connected."""
    units = [{"id": "U", "type": unit_type}]
    streams = []
    for port in inlets:
        units.append({"id": f"F-{port}", "type": "feed"})
        streams.append({"id": f"I-{port}", "from": {"unit": f"F-{port}", "port": "out"}, "to": {"unit": "U", "port": port}})
    for port in outlets:
        units.append({"id": f"P-{port}", "type": "product"})
        streams.append({"id": f"O-{port}", "from": {"unit": "U", "port": port}, "to": {"unit": f"P-{port}", "port": "in"}})
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "window", "components": [{"id": "ethanol", "name": "ethanol", "cas": "64-17-5"}, {"id": "water", "name": "water", "cas": "7732-18-5"}],
           "thermo": {"package": "PR"}, "units": units, "streams": streams}
    issues = ReferenceAdapter().validate(doc)
    assert "invalid_document" not in [i.code for i in issues], issues
    return [{"code": i.code, "params": i.params} for i in issues
            if i.severity == "error" and i.target and i.target.id == "U"]


TYPES = REQUIRED["types"]


@pytest.mark.parametrize("unit_type", TYPES)
def test_the_file_of_the_site_says_what_the_engine_asks(unit_type: str) -> None:
    row = TYPES[unit_type]
    assert asked(unit_type, row["inlets"], row["outlets"]) == row["asks"]


if __name__ == "__main__":
    for name, entry in TYPES.items():
        entry["asks"] = asked(name, entry["inlets"], entry["outlets"])
    FILE.write_text(json.dumps(REQUIRED, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
