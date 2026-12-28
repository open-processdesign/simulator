"""Wagman et al. RP1634, Table 11. Preserve the test_val_reactors limits."""
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate
from test_val_reactors import LOG_KF


def test_reforming_equilibrium():
    file = Path(__file__).resolve().parents[2] / "examples/templates/steam-reforming-equilibrium.opd.json"
    answer = simulate(json.loads(file.read_text()))
    assert answer["converged"], answer["issues"]
    outlet = answer["document"]["results"]["streams"]["S2"]
    y = outlet["mole_fractions"]
    pressure = outlet["pressure"]["value"] / 101325
    assert pressure == 5 and outlet["temperature"]["value"] == 1000
    reforming = y["co"] * y["h2"]**3 * pressure**2 / (y["ch4"] * y["h2o"])
    shift = y["co2"] * y["h2"] / (y["co"] * y["h2o"])
    print(reforming, shift)
    assert reforming == pytest.approx(26.56, rel=.02)
    assert shift == pytest.approx(10**(LOG_KF["co2"][4]-LOG_KF["co"][4]-LOG_KF["h2o"][4]), rel=.01)
