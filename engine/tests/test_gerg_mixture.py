"""GERG-2008 with phase equilibrium (T342), against NIST's `teqp` 0.23.2 (GERG2008resid, `mix_VLE_Tx`)."""

import copy

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine import gerg2008
from opd_engine.adapters.association_eos import HelmholtzPhase
from opd_engine.adapters.gerg_mixture import Gerg
from test_k_models import thermo_of
from test_reference_adapter import ENGINE, FLASH_DRUM

METHANE, ETHANE = ("methane", "74-82-8"), ("ethane", "74-84-0")
NITROGEN, CO2 = ("nitrogen", "7727-37-9"), ("co2", "124-38-9")
CAS = ["74-98-6", "74-82-8", "7727-37-9", "124-38-9", "7732-18-5"]  # not in the order of the equation
N = np.array([0.1, 0.7, 0.05, 0.1, 0.05])


def test_derivatives_are_those_of_one_function():
    model, T, V, h = Gerg(CAS), 250.0, 3e-4, 1e-20
    F, dV, dn, _ = model.terms(T, V, N)
    assert N @ dn + V * dV == pytest.approx(F, rel=1e-12)  # F is homogeneous in n and V
    assert model.terms(T, V + 1j * h, N)[0].imag / h == pytest.approx(dV, rel=1e-12)
    assert model.isotherm(T, N)(V) == pytest.approx(dV, rel=1e-12)
    for k, row in enumerate(np.eye(5)):
        assert model.terms(T, V, N + 1j * h * row)[0].imag / h == pytest.approx(dn[k], rel=1e-12)


def test_absent_components_leave_the_others_alone():
    pure = Gerg(["74-82-8"]).terms(250.0, 3e-4, np.array([1.0]))
    mixed = Gerg(CAS).terms(250.0, 3e-4, np.array([0.0, 1.0, 0.0, 0.0, 0.0]))
    assert mixed[0] == pytest.approx(pure[0], rel=1e-12)
    assert np.isfinite(mixed[2]).all()


@pytest.mark.parametrize("P", [1e5, 5e6, 3e7])
def test_density_of_the_single_phase_tool(P):
    known = gerg2008.properties({"temperature": 300.0, "pressure": P, "composition": dict(zip(CAS, N.tolist()))})
    phase = HelmholtzPhase(Gerg(CAS), [None] * 5, liquid=False, T=300.0, P=P, zs=N.tolist())
    assert 1 / phase.V() == pytest.approx(known["molar_density"], rel=3e-6)  # the two use slightly different R


@pytest.mark.parametrize("pair, T, x, P, y, liquid, gas", [
    ((METHANE, ETHANE), 200.0, 0.4, 2161063.36, 0.89388660, 18224.1445, 1610.0530),
    ((METHANE, NITROGEN), 130.0, 0.8, 1178249.19, 0.31799714, 23763.0944, 1308.1026),
    ((METHANE, CO2), 230.0, 0.2, 4714048.86, 0.72524514, 23134.5232, 3617.6363),
])
def test_bubble_points_of_teqp(pair, T, x, P, y, liquid, gas):
    th = thermo_of("GERG2008", *pair)
    state = th.flash_raw([x, 1 - x], T=T, VF=0.0)
    assert (state.P, state.gas.zs[0]) == pytest.approx((P, y), rel=2e-5)
    assert (1 / state.liquid0.V(), 1 / state.gas.V()) == pytest.approx((liquid, gas), rel=2e-5)
    half = th.flash_raw([x, 1 - x], P=2e6, VF=0.3)
    assert th.flash_raw([x, 1 - x], P=2e6, H=half.H()).T == pytest.approx(half.T, abs=1e-6)


def natural_gas():
    case = copy.deepcopy(FLASH_DRUM)
    case["components"] = [{"id": i, "name": i, "cas": cas} for i, cas in (METHANE, ETHANE)]
    case["thermo"] = {"package": "GERG2008"}
    at = {"temperature": {"value": 200.0, "unit": "K"}, "pressure": {"value": 2e6, "unit": "Pa"}}
    case["units"][1]["specs"] = copy.deepcopy(at)
    case["streams"][0]["state"].update(copy.deepcopy(at), mole_fractions={"methane": 0.6, "ethane": 0.4})
    return case


def test_flash_drum_and_the_range_of_the_equation():
    case = natural_gas()
    result = ENGINE.simulate(case)
    assert result.converged and not {"gerg_range", "kij_missing"} & {i.code for i in result.issues}
    case["streams"][0]["state"]["temperature"]["value"] = 500.0
    assert "gerg_range" in {i.code for i in ENGINE.simulate(case).issues}


def test_other_substances_are_refused():
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "GERG2008"}
    assert "gerg_component" in {i.code for i in ENGINE.simulate(case).issues}
