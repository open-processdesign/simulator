import numpy as np
import pytest

from opd_engine.adapters.lkp import LKP
from test_reference_adapter import FLASH_DRUM, ENGINE
from copy import deepcopy


def test_trend_methane_nitrogen():
    # NIST teqp LKP example, multiplier 0.977.
    model = LKP([190.564, 126.192], [4.5992e6, 3.3958e6], [.011, .037],
                [[0, .023], [.023, 0]], 8.3144598)
    n = np.array([.8, .2])
    v = 1/8000.1
    f, dv, dn, _ = model.terms(300, v, n)
    assert f == pytest.approx(-.18568096994998817, abs=1e-13)
    assert dn @ n + v*dv == pytest.approx(f, abs=1e-11)
    assert dv == pytest.approx((model._energy(300, v*1.00001, n)[0]
                                - model._energy(300, v*.99999, n)[0])/(2e-5*v))


def test_flash():
    doc = deepcopy(FLASH_DRUM)
    doc["thermo"] = {"package": "LKP"}
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    assert 0 <= result.document["results"]["units"]["F-101"]["vapor_fraction"]["value"] <= 1
