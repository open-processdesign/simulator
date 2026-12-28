"""Check the mechanics of the D972 comparison at the published point."""

import runpy
from pathlib import Path

import numpy as np
import pytest


def test_cumene_cooling_comparison():
    audit = runpy.run_path(str(Path(__file__).resolve().parents[2] / "validation/t1525_cumene.py"))
    bed = audit["Bed"]()
    standalone = bed.standalone()
    native = bed.native()
    tight = bed.standalone(tight=True, constant=True)
    assert native["values"] == pytest.approx(tight["values"], abs=0.01)
    assert native["peak_C"] == pytest.approx(tight["peak_C"], abs=0.01)
    assert native["peak_m"] == pytest.approx(tight["peak_m"], abs=0.001)
    feed = np.array([107.89, 8.06, 205.27, 0.94, 0.])
    atoms = np.array([[3, 6], [3, 8], [6, 6], [9, 12], [12, 18]])
    for run in (standalone, native):
        assert np.array(run["outlet_kmol_h"]) @ atoms == pytest.approx(feed @ atoms, rel=1e-6)
        assert run["peak_C"] > max(350, run["values"][3])
    delta = abs(np.array(audit["condenser_checks"]()) - 5490)
    assert (delta <= .07 * 5490).all()
