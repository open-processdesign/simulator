"""BWRS (T329), translated Peng–Robinson (T338) and Flory–Huggins (T336) as property methods."""

import copy
import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters import translated_pr
from opd_engine.adapters.bwrs import BWRS
from opd_engine.adapters.reference import _Thermo
from opd_engine.gerg2008 import properties
from opd_engine.models import load
from test_reference_adapter import ENGINE, FLASH_DRUM

METHANE, PROPANE, BUTANE = ("methane", "74-82-8"), ("propane", "74-98-6"), ("n-butane", "106-97-8")
TOLUENE, DECANE = ("toluene", "108-88-3"), ("decane", "124-18-5")


def thermo_of(package, *components):
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": package},
                         "components": [{"id": i, "name": i, "cas": cas} for i, cas in components]}))


def reference(composition, T, P):
    found = properties({"composition": composition, "temperature": T, "pressure": P})
    assert found["ok"], found
    value = (found.get("properties") or found)["molar_density"]
    return value["value"] if isinstance(value, dict) else value


@pytest.fixture(scope="module")
def model():
    zero = np.zeros((3, 3))
    zero[0, 2] = zero[2, 0] = 0.02
    return BWRS([190.56, 369.83, 425.12], [9.86e-5, 2.0e-4, 2.55e-4], [0.011, 0.152, 0.2], zero)


@pytest.mark.parametrize("V", [2.5e-2, 4e-4, 9e-5])
def test_bwrs_derivatives(model, V):
    n, h = np.array([0.2, 0.3, 0.5]), 1e-20
    _, dV, dn, _ = model.terms(320.0, V, n)
    assert model.terms(320.0, V * (1 + 1j * h), n)[0].imag / (h * V) == pytest.approx(dV, rel=1e-10)
    for i, unit in enumerate(np.eye(3)):
        assert model.terms(320.0, V, n + 1j * h * unit)[0].imag / h == pytest.approx(dn[i], rel=1e-10)


def test_bwrs_pressure_is_the_published_form(model):
    """One component: the pressure from F against the equation as printed, with the generalised constants."""
    Tc, Vc, w, R, T, rho = 369.83, 2.0e-4, 0.152, 8.31446261815324, 330.0, 9000.0
    one = BWRS([Tc], [Vc], [w], [[0.0]])
    B0, A0, C0 = (0.443690 + 0.115449 * w) * Vc, (1.28438 - 0.920731 * w) * R * Tc * Vc, (0.356306 + 1.70871 * w) * R * Tc**3 * Vc
    gamma, b, a = (0.544979 - 0.270896 * w) * Vc**2, (0.528629 + 0.349261 * w) * Vc**2, (0.484011 + 0.754130 * w) * R * Tc * Vc**2
    alpha, c, D0 = (0.0705233 - 0.044448 * w) * Vc**3, (0.504087 + 1.32245 * w) * R * Tc**3 * Vc**2, (0.0307452 + 0.179433 * w) * R * Tc**4 * Vc
    d, E0 = (0.0732828 + 0.463492 * w) * R * Tc**2 * Vc**2, (0.006450 - 0.022143 * w * math.exp(-3.8 * w)) * R * Tc**5 * Vc
    P = (rho * R * T + (B0 * R * T - A0 - C0 / T**2 + D0 / T**3 - E0 / T**4) * rho**2 + (b * R * T - a - d / T) * rho**3
         + alpha * (a + d / T) * rho**6 + c * rho**3 / T**2 * (1 + gamma * rho**2) * math.exp(-gamma * rho**2))
    dV = one.terms(T, 1 / rho, np.array([1.0]))[1]
    assert R * T * (rho - dV) == pytest.approx(P, rel=1e-9)


@pytest.mark.parametrize("component", [METHANE, PROPANE, BUTANE])
@pytest.mark.parametrize("reduced, limit", [(0.65, 0.03), (0.8, 0.03)])
def test_bwrs_saturation(component, reduced, limit):
    """Against the data bank: one wrong constant moves these by far more."""
    th = thermo_of("BWRS", component)
    T = reduced * th.constants.Tcs[0]
    state = th.flash_raw([1.0], T=T, VF=0.5)
    assert state.P == pytest.approx(th.props.VaporPressures[0](T), rel=limit)
    assert state.gas.H() - state.liquid0.H() == pytest.approx(th.props.EnthalpyVaporizations[0](T), rel=limit)


@pytest.mark.parametrize("T, P", [(250.0, 2e6), (300.0, 5e6), (350.0, 1e7)])
def test_bwrs_natural_gas_against_gerg2008(T, P):
    gas = thermo_of("BWRS", METHANE, PROPANE).flasher.gas.to(T=T, P=P, zs=[0.95, 0.05])
    exact = reference({"methane": 0.95, "propane": 0.05}, T, P)
    assert 1 / gas.V() == pytest.approx(exact, rel=0.01)


# A constant shift cannot follow the compression to 200 bar as well as it follows the saturated liquid.
@pytest.mark.parametrize("T, P, limit", [(260.0, 2e6, 0.025), (300.0, 5e6, 0.025), (320.0, 2e7, 0.035)])
def test_translation_improves_the_liquid_density(T, P, limit):
    exact = reference({"propane": 0.4, "n-butane": 0.6}, T, P)
    ours, plain = (1 / thermo_of(p, PROPANE, BUTANE).flasher.liquid.to(T=T, P=P, zs=[0.4, 0.6]).V() for p in ("TCPR", "PR"))
    assert ours == pytest.approx(exact, rel=limit)
    assert abs(ours / exact - 1) < abs(plain / exact - 1)


def test_translation_leaves_phase_equilibrium_and_shifts_enthalpy():
    from thermo.eos_mix import PRMIXTranslatedConsistent
    base = dict(Tcs=[369.83, 425.12], Pcs=[4.25e6, 3.80e6], omegas=[0.152, 0.2], kijs=[[0, 0], [0, 0]], zs=[0.4, 0.6], T=300.0, P=3e6,
                alpha_coeffs=[translated_pr.alpha_constants(w) for w in (0.152, 0.2)])
    cs = [3e-6, 5e-6]
    plain, moved = (PRMIXTranslatedConsistent(cs=c, **base) for c in ([0.0, 0.0], cs))
    c = 0.4 * cs[0] + 0.6 * cs[1]
    assert plain.V_l - moved.V_l == pytest.approx(c, rel=1e-9)
    assert plain.H_dep_l - moved.H_dep_l == pytest.approx(c * 3e6, rel=1e-6)
    shift = [math.log(a / b) for a, b in zip(plain.phis_l, moved.phis_l)]
    assert shift == pytest.approx([ci * 3e6 / (8.31446261815324 * 300.0) for ci in cs], rel=1e-6)


def test_hydrogen_alpha_stays_bounded():
    L, M, N = translated_pr.alpha_constants(-0.219)
    assert L == 0.0
    alpha = [t ** (N * (M - 1)) * math.exp(L * (1 - t ** (N * M))) for t in (1.0, 3.0, 9.0, 20.0)]
    assert alpha == sorted(alpha, reverse=True) and alpha[-1] > 0


def test_streams_use_the_volume_of_the_method():
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "TCPR"}
    th = _Thermo(load(case))
    assert th.liquid_volume([0.5, 0.5], 330.0, 5e6) == pytest.approx(th.flasher.liquid.to(T=330.0, P=5e6, zs=[0.5, 0.5]).V())


@pytest.mark.parametrize("package", ["TCPR", "BWRS", "FLORY"])
def test_flash_drum(package):
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": package}
    result = ENGINE.simulate(case)
    assert result.converged, result.issues
    assert 0 < result.document["results"]["units"]["F-101"]["vapor_fraction"]["value"] < 1


def test_bwrs_refuses_water():
    case = copy.deepcopy(FLASH_DRUM)
    case["thermo"] = {"package": "BWRS"}
    case["components"][0]["cas"] = "7732-18-5"
    assert "unsupported_thermo" in {i.code for i in ENGINE.simulate(case).issues}


def test_flory_huggins_is_the_regular_solution_with_a_size_term():
    x = [0.7, 0.3]
    regular, flory = (thermo_of(p, TOLUENE, DECANE).flasher.liquid.GibbsExcessModel.to_T_xs(350.0, x) for p in ("REGULAR", "FLORY"))
    V = regular.Vs
    mean = sum(a * b for a, b in zip(x, V))
    size = [math.log(v / mean) + 1 - v / mean for v in V]
    assert V[1] > 1.5 * V[0]
    assert [math.log(a / b) for a, b in zip(flory.gammas(), regular.gammas())] == pytest.approx(size, rel=1e-9)
