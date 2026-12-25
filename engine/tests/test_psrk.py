"""PSRK (T327): exact derivatives, UNIFAC of `thermo`, and gas solubilities that nothing was fitted to."""

import copy
import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from thermo.unifac import PSRKIP, PSRKSG, UNIFAC

from opd_engine.adapters.henry import henry
from opd_engine.adapters.psrk import Psrk, Unifac, gaps, groups
from test_k_models import thermo_of
from test_reference_adapter import ENGINE, FLASH_DRUM

CAS = ["64-17-5", "7732-18-5", "124-38-9", "110-54-3"]
N = np.array([0.2, 0.3, 0.1, 0.4])
WATER = ("water", "7732-18-5")


def equation():
    return Psrk(CAS, [514.0, 647.1, 304.1, 507.6], [6.14e6, 22.06e6, 7.38e6, 3.02e6], [(1.4, -0.7, 3.7), (1.09, -0.6, 0.6), (0.83, -0.45, 1.8), (0.93, 0, 0)])


def test_group_activities_are_those_of_thermo():
    assigned = [groups(c) for c in CAS]
    known = UNIFAC.from_subgroups(T=320.0, xs=N.tolist(), chemgroups=assigned, subgroups=PSRKSG, interaction_data=PSRKIP, version=0)
    assert Unifac(assigned).ln_gammas(320.0, N) == pytest.approx(np.log(known.gammas()), rel=1e-12)
    assert gaps(assigned) == []


def test_derivatives_are_those_of_one_function():
    model, T, V, h = equation(), 320.0, 2e-4, 1e-20
    F, dV, dn, _ = model.terms(T, V, N)
    assert N @ dn + V * dV == pytest.approx(F, rel=1e-12)
    assert model.terms(T, V + 1j * h, N)[0].imag / h == pytest.approx(dV, rel=1e-12)
    assert model.isotherm(T, N)(V) == pytest.approx(dV, rel=1e-12)
    for k, row in enumerate(np.eye(4)):
        assert model.terms(T, V, N + 1j * h * row)[0].imag / h == pytest.approx(dn[k], rel=1e-10)


def test_absent_components_leave_the_others_alone():
    only = equation().terms(320.0, 2e-4, np.array([0.0, 1.0, 0.0, 0.0]))
    assert np.isfinite(only[0]) and np.isfinite(only[2]).all()


@pytest.mark.parametrize("name, cas", [("water", "7732-18-5"), ("ethanol", "64-17-5"), ("acetone", "67-64-1"), ("hexane", "110-54-3")])
def test_pure_components_boil_at_their_vapour_pressure(name, cas):
    th = thermo_of("PSRK", (name, cas))
    for reduced in (0.6, 0.75, 0.9):
        T = reduced * th.constants.Tcs[0]
        assert th.flash_raw([1.0], T=T, VF=0.5).P == pytest.approx(th.props.VaporPressures[0](T), rel=0.01)


@pytest.mark.parametrize("name, cas, limit", [("co2", "124-38-9", 0.2), ("methane", "74-82-8", 0.1), ("hydrogen", "1333-74-0", 0.1), ("nitrogen", "7727-37-9", 0.26)])
def test_gases_in_water_against_measured_henry_constants(name, cas, limit):
    """The constants are those of IAPWS since T1346, 1 % below the earlier ones for nitrogen: PSRK is 25.7 % above them at 25 °C."""
    th = thermo_of("PSRK", (name, cas), WATER)
    a, b, c, d = henry(cas, WATER[1]).coefficients
    for T in (298.15, 323.15):
        liquid = th.flasher.liquid.to(T=T, P=1e6, zs=[1e-9, 1 - 1e-9])
        assert math.exp(liquid.lnphis()[0]) * 1e6 == pytest.approx(math.exp(a + b / T + c * math.log(T) + d * T), rel=limit)


def test_flowsheet_and_components_without_groups():
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "PSRK"}
    result = ENGINE.simulate(case)
    assert result.converged and not result.issues
    case["components"][0]["cas"] = "10102-43-9"  # nitric oxide with an aromatic: no published interaction
    assert "psrk_gaps" in {i.code for i in ENGINE.simulate(case).issues}
    case["components"][0]["cas"] = "7782-50-5"  # chlorine: not in the table of assignments
    assert "psrk_component" in {i.code for i in ENGINE.simulate(case).issues}
