import numpy as np
import pytest

from opd_engine.adapters.lkp import LKP
from test_reference_adapter import FLASH_DRUM, ENGINE
from copy import deepcopy


MIXTURE = ([190.564, 126.192], [4.5992e6, 3.3958e6], [.011, .037], [[0, .023], [.023, 0]])


@pytest.mark.parametrize("T, P, x, liquid", [(300., 2e7, [.8, .2], False), (150., 3e6, [.9, .1], True), (165., 1e6, [.6, .4], False),
                                             (120., 5e4, [.5, .5], True)])
def test_derivatives_of_the_gibbs_energy(T, P, x, liquid):
    """ln φ_i, V and H_dep are the derivatives of n ln φ to n_i, ln P and ln T; the last two states lack the phase in one or both of the fluids."""
    model, n, h = LKP(*MIXTURE), np.array(x), 1e-5

    def g(T=T, P=P, n=n):
        return n.sum() * model.state(T, P, n, liquid)[0]
    lnphi, Z, H, parts = model.state(T, P, n, liquid)
    assert parts @ n == pytest.approx(lnphi, abs=1e-10)
    assert parts == pytest.approx([(g(n=n + h * e) - g(n=n - h * e)) / (2 * h) for e in np.eye(2)], abs=1e-7)
    assert Z - 1 == pytest.approx((g(P=P * (1 + h)) - g(P=P * (1 - h))) / (2 * h), abs=1e-7)
    assert H == pytest.approx(-(g(T=T * (1 + h)) - g(T=T * (1 - h))) / (2 * h), abs=1e-6)


def test_a_missing_phase_of_one_fluid_is_continued_from_its_spinodal():
    from opd_engine.adapters import lkp
    t = .8
    for k in (0, 1):
        gas, liquid = lkp._spinodals(t, k)
        end = t * liquid * float(lkp._z(lkp._coefficients(t, k), liquid))
        assert lkp._density(t, end - .05, k, True) == (liquid, False)
        values = [lkp._fluid(t, p, k, *lkp._density(t, p, k, True), True)[0] for p in (end - 1e-7, end + 1e-7)] if end > 1e-7 else [0, 0]
        assert values[0] == pytest.approx(values[1], abs=1e-3)
        assert gas < liquid


def test_volume_derivatives_agree_with_each_other():
    from opd_engine.adapters.lkp import LkpPhase
    phase = LkpPhase(LKP(*MIXTURE), [None, None], liquid=False, T=300., P=2e7, zs=[.8, .2])
    again = phase.to(phase.zs, T=300., V=phase.V())
    assert again.P == pytest.approx(2e7, rel=1e-9)
    assert phase.to(phase.zs, P=2e7, V=phase.V()).T == pytest.approx(300., rel=1e-8)
    near = [phase.to(phase.zs, T=300., V=phase.V() * f).P for f in (.999, 1.001)]
    assert phase.dP_dV() == pytest.approx((near[1] - near[0]) / (.002 * phase.V()), rel=1e-4)
    near = [phase.to(phase.zs, T=T, V=phase.V()).P for T in (299.9, 300.1)]
    assert phase.dP_dT() == pytest.approx((near[1] - near[0]) / .2, rel=1e-4)
    at = {(i, k): phase.to(phase.zs, T=300. + i, V=phase.V() * (1 + .01 * k)) for i in (-1, 0, 1) for k in (-1, 0, 1)}
    h = .01 * phase.V()
    assert phase.d2P_dV2() == pytest.approx((at[0, 1].dP_dV() - at[0, -1].dP_dV()) / (2 * h), rel=2e-3)
    assert phase.d2P_dTdV() == pytest.approx((at[0, 1].dP_dT() - at[0, -1].dP_dT()) / (2 * h), rel=2e-3)
    assert phase.d2P_dT2() == pytest.approx((at[1, 0].dP_dT() - at[-1, 0].dP_dT()) / 2, rel=2e-2)
    assert phase.dS_dep_dP_T() == pytest.approx((phase.to_TP_zs(300., 2.001e7, phase.zs).S_dep() - phase.to_TP_zs(300., 1.999e7, phase.zs).S_dep()) / 2e4, rel=1e-4)
    assert phase.dH_dep_dP_T() == pytest.approx((phase.to_TP_zs(300., 2.001e7, phase.zs).H_dep() - phase.to_TP_zs(300., 1.999e7, phase.zs).H_dep()) / 2e4, rel=1e-4)


def test_flash():
    doc = deepcopy(FLASH_DRUM)
    doc["thermo"] = {"package": "LKP"}
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    assert 0 <= result.document["results"]["units"]["F-101"]["vapor_fraction"]["value"] <= 1


def test_helmholtz_identity():
    from test_saft import thermo
    th = thermo("LKP", "methane", "propane")
    phase = th.flasher.gas.to_TP_zs(350., 5e4, [.4, .6])
    assert phase.H_dep() - 350*phase.S_dep() == pytest.approx(8.31446261815324*350*phase.lnphi())


@pytest.mark.parametrize("temp,p_limit,y_limit", [(273, .014, .06), (313, .013, .02)])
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
    from opd_engine.adapters.lkp import LkpPhase
    model = LKP([647.096, 512.6], [22.064e6, 8.096e6], [.344, .565], np.zeros((2, 2)))
    phase = LkpPhase(model, [None, None], liquid=liquid, T=350., P=5e4, zs=[.4, .6])
    slope = np.dot(phase.zs, phase.dlnphis_dT())
    assert phase.H_dep() == pytest.approx(-8.31446261815324*350**2*slope, rel=1e-6)


@pytest.mark.parametrize("name", ["water", "methanol", "ethanol"])
def test_associating_components_fail_explicitly(name):
    from test_saft import document
    result = ENGINE.validate(document("LKP", name, "benzene"))
    assert "unsupported_thermo" in [i.code for i in result]


# x of hydrogen at 303.15 K, doi:10.1016/j.fluid.2004.07.013 (NIST ThermoML); one pressure of each solvent
@pytest.mark.parametrize("solvent, cas, P, x", [("benzene", "71-43-2", 3.544e6, .009835), ("toluene", "108-88-3", 3.638e6, .012066),
                                                ("cyclohexane", "110-82-7", 3.547e6, .014731), ("methylcyclohexane", "108-87-2", 3.54e6, .017807)])
def test_measured_solubility_of_hydrogen(solvent, cas, P, x):
    from opd_engine.adapters import saft
    from thermo import ChemicalConstantsPackage
    constants, _ = ChemicalConstantsPackage.from_IDs(["1333-74-0", cas])
    value, source, reference = saft.interaction("LKP", "1333-74-0", cas)
    assert source == "database" and "j.fluid.2004" in reference
    model = saft.model("LKP", ["1333-74-0", cas], constants, [[0, value], [value, 0]])
    found = x
    for _ in range(20):  # the gas is hydrogen to more than 99 %
        found = 1 / float(np.exp(model.state(303.15, P, [found, 1 - found], True)[3][0]))
    assert found == pytest.approx(x, rel=.08)


def test_pair_parameters_and_their_source():
    from opd_engine.adapters.saft import interaction
    assert interaction("LKP", "74-82-8", "71-43-2")[:2] == (pytest.approx(-.234), "database")
    assert interaction("LKP", "71-43-2", "74-82-8") == interaction("LKP", "74-82-8", "71-43-2")
    value, source, _ = interaction("LKP", "108-88-3", "74-82-8")  # toluene is not in the table; benzene has -0.234 and hexane -0.304
    assert source == "estimated" and -.35 < value < -.25
    assert interaction("LKP", "74-82-8", "67-64-1") is None  # acetone is no hydrocarbon


def test_hydrogen_gas_against_gerg():
    from opd_engine.adapters.association_eos import HelmholtzPhase
    from opd_engine.adapters.gerg_mixture import Gerg
    from opd_engine.data.lkp_pairs import HYDROGEN_CONSTANTS
    Tc, Pc, w = HYDROGEN_CONSTANTS
    model = LKP([Tc], [Pc], [w], [[0.]])
    for T in (200., 300., 500., 700.):
        reference = HelmholtzPhase(Gerg(["1333-74-0"]), [None], liquid=False, T=T, P=1e7, zs=[1.])
        assert model.state(T, 1e7, [1.], False)[0] == pytest.approx(reference.lnphi(), abs=.01)
