"""Density of liquids under pressure from 0.95 T_c to the critical temperature (T1326, D745).

Limits on the density: 5 %, and 12 % for water, chosen with a view to what COSTALD does just below 0.95 T_c in the same comparison (up to 2 %, water
7 %), because the rest follows from there. The method has no constant of its own that could have been fitted to these points.
"""

import pytest

pytest.importorskip("thermo")

from chemicals.vapor_pressure import Lee_Kesler  # noqa: E402

from opd_engine.adapters import lkp, transport  # noqa: E402
from opd_engine.adapters.reference import _Thermo  # noqa: E402
from opd_engine.models import load  # noqa: E402

CAS = {"propane": "74-98-6", "CO2": "124-38-9", "water": "7732-18-5", "R134a": "811-97-2", "R32": "75-10-5", "methanol": "67-56-1",
       "dodecane": "112-40-3", "hydrogen": "1333-74-0"}
MASS = {"propane": 44.0956, "R134a": 102.032, "R32": 52.024}

# Reference equations (CoolProp 8.1): 0.96, 0.98 and 0.995 T_c at 1.1, 2 and 10 P_c. K, Pa, m³/mol
EQUATION = {
    "propane": [(355.09, 4.68e6, 1.12606e-4), (355.09, 8.50e6, 1.04102e-4), (355.09, 4.251e7, 8.61242e-5), (362.49, 4.68e6, 1.20770e-4),
                (362.49, 8.50e6, 1.07879e-4), (362.49, 4.251e7, 8.72010e-5), (368.04, 4.68e6, 1.30900e-4), (368.04, 8.50e6, 1.11142e-4),
                (368.04, 4.251e7, 8.80261e-5)],
    "CO2": [(291.96, 8.12e6, 5.23952e-5), (291.96, 1.475e7, 4.84489e-5), (291.96, 7.377e7, 3.98895e-5), (298.05, 8.12e6, 5.63553e-5),
            (298.05, 1.475e7, 5.03093e-5), (298.05, 7.377e7, 4.04209e-5), (302.61, 8.12e6, 6.12879e-5), (302.61, 1.475e7, 5.19206e-5),
            (302.61, 7.377e7, 4.08278e-5)],
    "water": [(621.21, 2.427e7, 2.86558e-5), (621.21, 4.413e7, 2.62899e-5), (621.21, 2.2064e8, 2.10982e-5), (634.15, 2.427e7, 3.10390e-5),
              (634.15, 4.413e7, 2.73994e-5), (634.15, 2.2064e8, 2.13869e-5), (643.86, 2.427e7, 3.41636e-5), (643.86, 4.413e7, 2.83878e-5),
              (643.86, 2.2064e8, 2.16112e-5)],
    "R134a": [(359.24, 4.47e6, 1.09235e-4), (359.24, 8.12e6, 1.01517e-4), (359.24, 4.059e7, 8.44788e-5), (366.73, 4.47e6, 1.17732e-4),
              (366.73, 8.12e6, 1.05670e-4), (366.73, 4.059e7, 8.56846e-5), (372.34, 4.47e6, 1.28537e-4), (372.34, 8.12e6, 1.09320e-4),
              (372.34, 4.059e7, 8.66112e-5)],
}

# Measured, as printed in the NIST ThermoML archive: K, kPa, kg/m³. Every point read between 0.95 T_c and T_c.
# R134a, R32: Jia et al., J. Chem. Thermodyn. 101 (2016) 54. Propane: Kayukawa et al., J. Chem. Eng. Data 50 (2005) 556, and at 363 K
# Straty and Palavra, J. Res. NBS 89 (1984) 375.
MEASURED = {
    "R134a": [(362.73, 5000, 923.63), (362.75, 10000, 1014.58), (362.75, 20000, 1102.91), (362.75, 40000, 1198.13), (362.74, 60000, 1258.69),
              (362.74, 80000, 1304.07)],
    "R32": [(343.00, 10000, 815.42), (342.99, 15000, 866.16), (343.00, 20000, 901.33), (343.00, 25000, 928.70), (343.00, 30000, 951.59),
            (343.00, 40000, 988.88), (343.01, 60000, 1044.01), (343.01, 80000, 1085.29), (343.01, 100000, 1118.63)],
    "propane": [(360.0, 4043.5, 362.08), (360.0, 4527.8, 372.52), (360.0, 5043.0, 380.99), (360.0, 5524.7, 387.51), (360.0, 6048.5, 393.63),
                (360.0, 6529.9, 398.56), (360.0, 6953.8, 402.50), (363.141, 4180.0, 347.25)],
}


def fluid(name):
    th = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": "PR"},
                       "components": [{"id": "a", "name": name, "cas": CAS[name]}]}))
    c = th.constants
    return (lambda T, P: th.liquid_molar_volume([1.0], T, P)), th.props.VaporPressures[0], c.Tcs[0], c.Pcs[0]


@pytest.mark.parametrize("name", EQUATION)
def test_against_reference_equations(name):
    """It was 6 to 47 % too light."""
    volume, *_ = fluid(name)
    for T, P, V in EQUATION[name]:
        assert 1 / volume(T, P) == pytest.approx(1 / V, rel=0.12 if name == "water" else 0.05), (T, P)


@pytest.mark.parametrize("name", MEASURED)
def test_against_measurements(name):
    """It was 25 % (R134a), 29 % (R32) and 10 % (propane) too light on average."""
    volume, *_ = fluid(name)
    for T, P, rho in MEASURED[name]:
        assert MASS[name] / 1e3 / volume(T, P * 1e3) == pytest.approx(rho, rel=0.05), (T, P)


@pytest.mark.parametrize("name", CAS)
def test_no_step_and_no_turn(name):
    volume, vapor_pressure, Tc, Pc = fluid(name)
    for above in (0.05, 0.5, 2, 10):
        T = 0.95 * Tc
        P = vapor_pressure(T) + above * Pc
        assert volume(T * (1 - 1e-8), P) == pytest.approx(volume(T * (1 + 1e-8), P), rel=1e-6)
    for t in (0.95, 0.96, 0.97, 0.98, 0.985, 0.99, 0.995, 0.999):
        T = t * Tc
        start = max(transport.P_COMPRESSED, vapor_pressure(T))
        assert volume(T, start * (1 + 1e-9)) == pytest.approx(volume(T, start * (1 - 1e-9)), rel=1e-6)
        falling = [volume(T, start + s * Pc) for s in (0, 1e-4, 1e-3, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100)]
        assert all(b < a for a, b in zip(falling, falling[1:])), (t, falling)


def test_costald_below_and_nothing_from_the_critical_temperature():
    from chemicals.volume import COSTALD_compressed

    volume, vapor_pressure, Tc, Pc = fluid("propane")
    omega, T = 0.1521, 0.9499 * Tc
    psat = vapor_pressure(T)
    expected = COSTALD_compressed(T, 2e7, psat, Tc, Pc, omega, 1.0) / COSTALD_compressed(T, psat, psat, Tc, Pc, omega, 1.0)
    assert transport.compression(T, 2e7, Tc, Pc, omega, vapor_pressure) == pytest.approx(expected, rel=1e-12)
    assert transport.compression(Tc, 2e7, Tc, Pc, omega, vapor_pressure) == 1.0


def test_without_a_vapour_pressure_the_boiling_volume_stays():
    class Nothing:
        def T_dependent_property(self, T):
            return None

    assert transport.compression(0.97 * 370, 2e7, 370, 4.2e6, 0.15, Nothing()) == 1.0


@pytest.mark.parametrize("omega", [0.0, 0.3978])
def test_the_two_fluids_start_from_their_own_vapour_pressure(omega):
    for t in (0.95, 0.99):
        psat = Lee_Kesler(t, 1.0, 1.0, omega)
        k = int(omega > 0)
        assert lkp.liquid_volume(t, 0.4, omega) == pytest.approx(1 / lkp._density(t, psat + 0.4, k, True)[0], rel=1e-5)
    middle = [lkp.liquid_volume(0.97, 0.4, w) for w in (0.0, 0.1989, 0.3978)]
    assert middle[1] == pytest.approx((middle[0] + middle[2]) / 2, rel=1e-12)
