"""A component that is only there as a rounding error must not stop a flash (T1452)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

EXAMPLE = json.loads((Path(__file__).parents[2] / "examples" / "acetone-absorber-stripper.opd.json").read_text(encoding="utf-8"))
TRACES = {"n2": 6.074290414567544e-17, "acetone": 4.461430363333079e-06, "water": 0.9999955385696366}  # the water that leaves the stripper


def cooled(T, fractions):
    doc = {k: EXAMPLE[k] for k in ("format", "version", "components", "thermo")} | {"name": "cooler", "units": [
        {"id": "F", "type": "feed"}, {"id": "H", "type": "heater", "specs": {"temperature": {"value": T, "unit": "K"}}}, {"id": "P", "type": "product"}], "streams": [
        {"id": "A", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H", "port": "in"}, "state": {
            "temperature": {"value": 377.929, "unit": "K"}, "pressure": {"value": 1.2e5, "unit": "Pa"}, "molar_flow": {"value": 200.0, "unit": "mol/s"}, "mole_fractions": fractions}},
        {"id": "B", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P", "port": "in"}}]}
    run = simulate(doc)
    assert run["converged"], (T, [i for i in run["issues"] if i["severity"] == "error"])
    return run["document"]["results"]


def test_the_water_of_the_stripper_can_be_cooled_to_any_temperature():
    without = {**TRACES, "n2": 0.0}
    for T in [313.15, *(300 + 0.5 * k for k in range(0, 141, 2)), 313.5, 330.0]:
        found = cooled(T, TRACES)
        assert found["streams"]["B"]["vapor_fraction"]["value"] == 0
        assert found["units"]["H"]["duty"]["value"] == pytest.approx(cooled(T, without)["units"]["H"]["duty"]["value"], rel=1e-6)
