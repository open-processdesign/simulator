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


def test_partial_derivatives_at_fixed_volume():
    model = LKP([190.564, 126.192], [4.5992e6, 3.3958e6], [.011, .037],
                [[0, .023], [.023, 0]])
    for v in (1/8000.1, .002):
        n = np.array([.8, .2])
        _, _, derivatives, _ = model.terms(300, v, n)
        for i, step in enumerate(np.eye(2)*1e-5):
            delta = model._energy(300, v, n+step)[0] - model._energy(300, v, n-step)[0]
            assert derivatives[i] == pytest.approx(delta/2e-5, rel=1e-6)


def test_helmholtz_identity():
    from test_saft import thermo
    th = thermo("LKP", "methane", "propane")
    phase = th.flasher.gas.to_TP_zs(350., 5e4, [.4, .6])
    assert phase.H_dep() - 350*phase.S_dep() == pytest.approx(8.31446261815324*350*phase.lnphi())


@pytest.mark.parametrize("temp,p_limit,y_limit", [(273, .093, .056), (313, .065, .02)])
def test_propane_butane_regression_ceiling(temp, p_limit, y_limit):
    """Keep known deviations bounded even when the validation center flags a gap."""
    import json
    from pathlib import Path
    from opd_engine.runtime import benchmark

    path = Path(__file__).resolve().parents[2] / "validation" / f"propane-butane-{temp}k.case.json"
    case = json.loads(path.read_text(encoding="utf8"))
    rows = [row for row in benchmark(None, case)["rows"] if row["model"] == "LKP"]
    assert len(rows) == 10
    for row in rows:
        assert abs(row["deviation"]) <= {"pressure": p_limit, "y": y_limit}[row["quantity"]]


@pytest.mark.parametrize("liquid", [False, True])
def test_constant_pressure_fugacity_derivative(liquid):
    from opd_engine.adapters.association_eos import HelmholtzPhase
    model = LKP([647.096, 512.6], [22.064e6, 8.096e6], [.344, .565], np.zeros((2, 2)))
    phase = HelmholtzPhase(model, [None, None], liquid=liquid, T=350., P=5e4, zs=[.4, .6])
    slope = np.dot(phase.zs, phase.dlnphis_dT())
    assert phase.H_dep() == pytest.approx(-8.31446261815324*350**2*slope, rel=1e-6)


@pytest.mark.parametrize("name", ["water", "methanol", "ethanol"])
def test_associating_components_fail_explicitly(name):
    from test_saft import document
    result = ENGINE.validate(document("LKP", name, "benzene"))
    assert "unsupported_thermo" in [i.code for i in result]
