"""Thermodynamic checks for aqueous electrolyte NRTL."""

import json
from math import exp, log

import numpy as np
import pytest
from scipy.integrate import quad

from opd_engine.adapters.pitzer import MW_WATER, Pitzer, charge, debye_huckel_slope
from opd_engine.electrolyte_nrtl import electrolyte_nrtl


def _run(*salts, **request):
    result = electrolyte_nrtl({
        "substances": [{"formula": formula, "molality": m} for formula, m in salts],
        **request,
    })
    json.dumps(result, allow_nan=False)
    assert result["ok"], result
    return result


def test_dilution_and_basis():
    m = 1e-9
    r = _run(("NaCl", m))
    gamma = r["mean_activity_coefficients"]["NaCl"]
    # For NaCl, I=m and z²=1, so ln gamma_m -> -3 A_phi sqrt(m).
    assert log(gamma["molality"]) == pytest.approx(-3 * debye_huckel_slope(298.15) * m**0.5, rel=0.001)
    assert gamma["molality"] == pytest.approx(gamma["mole_fraction"] / (1 + 2 * MW_WATER * m))
    assert _run(("NaCl", 0))["water_activity"] == 1


@pytest.mark.parametrize("start,end", [((0, 0), (4, 0)), ((0.2, 2), (3, 0.4))])
def test_gibbs_duhem(start, end):
    def state(t):
        return _run(*((salt, a + t * (b - a))
                      for salt, a, b in zip(("NaCl", "KCl"), start, end) if a or b))

    def logs(result):
        means = result["mean_activity_coefficients"]
        return [log(means[s]["molality"]) if s in means else 0.0 for s in ("NaCl", "KCl")]

    lo, hi = state(0), state(1)
    # Integrate d ln aw = -2 Mw sum(dm + m d ln gamma).
    # Integration by parts avoids differentiating sampled activity coefficients.
    dm = [b - a for a, b in zip(start, end)]
    integral = quad(lambda t: sum(d * g for d, g in zip(dm, logs(state(t)))),
                    0, 1, epsabs=1e-12, epsrel=1e-12)[0]
    boundary = sum(m * g for m, g in zip(end, logs(hi))) - sum(m * g for m, g in zip(start, logs(lo)))
    expected = -2 * MW_WATER * (sum(dm) + boundary - integral)
    assert hi["log_water_activity"] - lo["log_water_activity"] == pytest.approx(expected, abs=2e-12)


def test_split_and_balance():
    r = _run(("NaCl", 1), ("NaCl", 0.5), ("CaCl2", 0.25), tau={"CaCl2": [0, 0]})
    assert r == _run(("NaCl", 1.5), ("CaCl2", 0.25), tau={"CaCl2": [0, 0]})
    # 1.5 mol NaCl and 0.25 mol CaCl2 give 2 mol of chloride on 1 kg water.
    assert r["ion_molalities"] == {"Na+": 1.5, "Ca+2": 0.25, "Cl-": 2.0}
    assert sum(charge(i) * m for i, m in r["ion_molalities"].items()) == 0


def test_water_activity_with_zero_local_energy():
    r = _run(("NaCl", 1), tau={"NaCl": [0, 0]})
    # With 1 mol of each ion and W mol of water, I_x=1/(W+2).
    # At fixed ions the n*I_x prefactor is constant. Differentiating
    # the PDH logarithm in W gives +2 A_x I_x^(3/2)/(1+14.9 sqrt(I_x)).
    ix = 1 / (1 / MW_WATER + 2)
    ax = debye_huckel_slope(298.15) / MW_WATER**0.5
    expected = log(1 - 2 * ix) + 2 * ax * ix**1.5 / (1 + 14.9 * ix**0.5)
    assert r["log_water_activity"] == pytest.approx(expected, abs=1e-15)


@pytest.mark.parametrize("m", [0.1, 0.5, 1, 2, 3, 4])
def test_pitzer_nacl(m):
    r = _run(("NaCl", m))
    gamma, ln_water = Pitzer(["Na+", "Cl-"], 298.15).ln_gamma(np.array([m, m]))
    # Distinct fits to aqueous NaCl. Compare both quantities within 4%.
    assert r["mean_activity_coefficients"]["NaCl"]["molality"] == pytest.approx(exp(gamma.mean()), rel=0.04)
    assert r["osmotic_coefficient"] == pytest.approx(-ln_water / (2 * MW_WATER * m), rel=0.04)


def test_bad_input_and_temperature():
    for request in (None, {}, {"temperature": float("nan")},
                    {"substances": [{"formula": "NaCl", "molality": -1}]},
                    {"substances": [{"formula": "NaCl", "molality": 1}], "temperature": 310}):
        r = electrolyte_nrtl(request)
        assert not r["ok"] and r["issues"]
        json.dumps(r, allow_nan=False)
    assert _run(("NaCl", 1), temperature=310, tau={"NaCl": [9, -4]})["water_activity"] < 1
