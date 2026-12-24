"""Equations of state against reference equations and a second calculation (T588 to T593, T600, T604).

`PURE`, `GAS` and `HYDROGEN` come from CoolProp 8.1.0 (reference equations of the pure fluids; mixtures with the GERG-2008 rules),
`GERG` and `LKP_STATES` from NIST's teqp 0.23.2. Neither program is used by the engine. The cubic equations are written out again.
"""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc, omega
from pydantic import ValidationError
from test_k_models import thermo_of
from test_val_phases import CAS as NAMES
from test_val_phases import Cubic, R

from opd_engine.adapters.association_eos import HelmholtzPhase
from opd_engine.adapters.gerg_mixture import Gerg
from opd_engine.adapters.lkp import LKP
from opd_engine.adapters.psrk import groups

CAS = {**NAMES, "hydrogen": "1333-74-0", "cyclohexane": "110-82-7", "decane": "124-18-5", "nonane": "111-84-2"}


def method(package, *names, **options):
    return thermo_of(package, *((n, CAS[n]) for n in names), **options)


# T in K: vapour pressure (Pa), heat of vaporisation (J/mol), density of liquid and vapour (mol/m³), at 0.7, 0.8 and 0.9 of Tc
PURE = {
    "methane": {133.4: (448118, 7434.77, 24208.1, 449.564), 152.5: (1162470, 6470.73, 21990.7, 1139.18), 171.5: (2456800, 4990.17, 19078.8, 2592.8)},
    "propane": {258.9: (299241, 17361, 12410.2, 151.08), 295.9: (898688, 14977.1, 11245.1, 440.907), 332.9: (2105890, 11461.2, 9718.23, 1115.4)},
    "hexane": {355.5: (152569, 27965.5, 6957.89, 55.1995), 406.3: (534383, 23981.2, 6295.43, 186.926), 457.0: (1388890, 18310.8, 5427.53, 525.142)},
    "toluene": {414.2: (223658, 31299.1, 8106.13, 69.8625), 473.4: (753464, 26766.9, 7336.25, 228.935), 532.6: (1913380, 20212.5, 6319.23, 637.721)},
    "nitrogen": {88.3: (310729, 5135.52, 26905.8, 467.564), 101.0: (833584, 4445.71, 24390.1, 1223.11), 113.6: (1795430, 3412.24, 21117.6, 2835.32)},
    "water": {453.0: (999356, 36295.2, 49244.9, 285.418), 517.7: (3622950, 31399.3, 44788.4, 1007.63), 582.4: (9764480, 23994.8, 38431.2, 2989.65)},
    "acetone": {355.7: (231938, 27343.1, 12337.8, 85.7647), 406.5: (812498, 23267.5, 11123.8, 294.86), 457.3: (2126170, 17501.7, 9536.78, 855.06)},
    "methanol": {359.4: (225259, 33813, 22657.6, 81.6459), 410.7: (1024540, 29089, 20730.6, 362.408), 462.0: (3248310, 21786.8, 17969.5, 1267.41)},
}
# Limits of vapour pressure and heat of vaporisation. Three per cent is the usual scatter of BWRS and of the caloric side of a cubic equation.
BOILING = [("PRSV", "propane", .015, .03), ("PRSV", "hexane", .015, .03), ("PRSV", "toluene", .015, .03), ("PRSV", "water", .015, .03),
           ("PRSV", "nitrogen", .015, .03), ("TCPR", "methane", .015, .03), ("TCPR", "propane", .015, .03), ("TCPR", "hexane", .015, .03),
           ("TCPR", "toluene", .015, .03), ("TCPR", "nitrogen", .015, .03), ("BWRS", "propane", .03, .03), ("BWRS", "hexane", .03, .03),
           ("SRK", "propane", .03, .03), ("SRK", "hexane", .03, .03), ("SRK", "toluene", .03, .03), ("SRK", "nitrogen", .03, .03),
           ("PSRK", "methane", .01, .03), ("PSRK", "propane", .01, .03), ("PSRK", "hexane", .01, .03)]


@pytest.mark.parametrize("package, name, pressure, heat", BOILING, ids=[f"{p}-{n}" for p, n, *_ in BOILING])
def test_boiling_against_the_reference_equation(package, name, pressure, heat):
    th = method(package, name)
    for T, (P, H, _, _) in PURE[name].items():
        state = th.flash_raw([1.0], T=T, VF=0.5)
        assert state.P == pytest.approx(P, rel=pressure)
        assert state.gas.H() - state.liquid0.H() == pytest.approx(H, rel=heat)


@pytest.mark.parametrize("name", ["methane", "propane", "hexane", "toluene", "nitrogen"])
def test_translated_volumes_of_the_boiling_liquid(name):
    """The shift is set at 0.8 Tc. Near the critical point no constant shift is enough: 4 to 5 % too light at 0.9 Tc, a known limit."""
    ours, plain = method("TCPR", name), method("PR", name)
    for (T, (P, _, liquid, vapour)), limit in zip(PURE[name].items(), (.025, .005, .06)):
        state = ours.flash_raw([1.0], T=T, VF=0.5)
        assert 1 / state.liquid0.V() == pytest.approx(liquid, rel=limit)
        assert 1 / state.gas.V() == pytest.approx(vapour, rel=0.03)
    T, (P, _, liquid, _) = list(PURE[name].items())[1]
    assert abs(1 / ours.flasher.liquid.to(T=T, P=1.01 * P, zs=[1.0]).V() / liquid - 1) < 0.005
    assert abs(plain.flash_raw([1.0], T=T, VF=0.0).liquid0.H_dep() - ours.flash_raw([1.0], T=T, VF=0.0).liquid0.H_dep()) < 0.03 * plain.props.EnthalpyVaporizations[0](T)


def test_bwrs_volumes_on_the_boiling_curve():
    for name in ("propane", "hexane"):
        th = method("BWRS", name)
        for T, (_, _, liquid, vapour) in PURE[name].items():
            state = th.flash_raw([1.0], T=T, VF=0.5)
            assert (1 / state.liquid0.V(), 1 / state.gas.V()) == pytest.approx((liquid, vapour), rel=0.03)


@pytest.mark.parametrize("name", ["water", "acetone", "methanol"])
def test_a_constant_of_its_own_serves_polar_components(name):
    """D405: modified SRK is not added, because PRSV and PSRK already bend the alpha function of a polar component."""
    miss = {}
    for package in ("SRK", "PRSV", "PSRK"):
        th = method(package, name)
        miss[package] = max(abs(th.flash_raw([1.0], T=T, VF=0.5).P / P - 1) for T, (P, *_) in PURE[name].items())
    assert miss["PRSV"] < 0.02 and miss["PSRK"] < 0.01
    assert miss["PSRK"] < miss["SRK"] and miss["PRSV"] < miss["SRK"]


# ------------------------------------------------------------------ gases under pressure

G1, G2 = (("methane", "ethane", "propane"), (.8, .1, .1)), (("nitrogen", "methane", "co2"), (.1, .8, .1))
# T, P: density (mol/m³) and residual enthalpy (J/mol)
GAS = {G1: [(350., 1e5, 34.4213, -18.4823), (300., 3e6, 1320.3, -778.921), (350., 8e6, 3127.58, -1533.54), (450., 2e7, 5514.54, -1953.32)],
       G2: [(350., 1e5, 34.3946, -11.7906), (300., 3e6, 1265.23, -478.604), (350., 8e6, 2921.82, -927.497), (450., 2e7, 5271.76, -1174.98)]}


@pytest.mark.parametrize("package", ["PRSV", "TCPR", "BWRS", "LKP", "SRK", "PSRK"])
def test_natural_gas_density_to_200_bar(package):
    """Three per cent is usual for cubic equations; SRK, and so PSRK, reaches 3.4 % at 450 K and 200 bar."""
    for (names, z), rows in GAS.items():
        gas = method(package, *names).flasher.gas
        for T, P, density, _ in rows:
            assert 1 / gas.to(T=T, P=P, zs=list(z)).V() == pytest.approx(density, rel=.04 if package in ("PSRK", "SRK") and P > 1e7 else .03)


def test_bwrs_enthalpy_of_natural_gas_to_200_bar():
    for (names, z), rows in GAS.items():
        gas = method("BWRS", *names).flasher.gas
        for T, P, _, enthalpy in rows:
            assert gas.to(T=T, P=P, zs=list(z)).H_dep() == pytest.approx(enthalpy, rel=0.05)


def test_dense_hydrogen_with_srk():
    """API-SRK has an alpha function of its own for hydrogen. Above 250 K the term hardly matters: SRK is within 1 % to 200 bar."""
    gas = method("SRK", "hydrogen").flasher.gas
    for T, P, density in ((250.0, 5e6, 2329.08), (300.0, 1e7, 3782.69), (500.0, 2e7, 4460.45)):
        assert 1 / gas.to(T=T, P=P, zs=[1.0]).V() == pytest.approx(density, rel=0.01)


# ------------------------------------------------------------------ the equations, written out again


class Alpha(Cubic):
    """A cubic equation with another alpha function; `alpha(T)` gives one value per component."""

    def __init__(self, package, names, alpha, kij=0.0):
        super().__init__(package, names, kij)
        self.alpha = alpha

    def pairs(self, T):
        a = self.ac * self.alpha(T)
        return np.sqrt(np.outer(a, a)) * self.k


def prsv(names, kappa1, kij=0.0):
    """Stryjek and Vera, Can. J. Chem. Eng. 64 (1986) 323."""
    T_c, w, k1 = np.array([Tc(CAS[n]) for n in names]), np.array([omega(CAS[n]) for n in names]), np.array(kappa1)
    k0 = 0.378893 + 1.4897153 * w - 0.17131848 * w**2 + 0.0196554 * w**3

    def alpha(T):
        r = np.sqrt(T / T_c)
        return (1 + (k0 + k1 * (1 + r) * (0.7 - r**2)) * (1 - r)) ** 2
    return Alpha("PR", names, alpha, kij)


def twu(names, kij=0.0):
    """tc-PR: Le Guennec, Privat and Jaubert, Fluid Phase Equilib. 429 (2016) 301, without its volume shift."""
    T_c, w = np.array([Tc(CAS[n]) for n in names]), np.array([omega(CAS[n]) for n in names])
    L, M, N = 0.1290 * w**2 + 0.6039 * w + 0.0877, 0.1760 * w**2 - 0.2600 * w + 0.8884, 2.0

    def alpha(T):
        r = T / T_c
        return r ** (N * (M - 1)) * np.exp(L * (1 - r ** (N * M)))
    return Alpha("PR", names, alpha, kij)


def kij(names, value):
    return [{"i": a, "j": b, "name": "kij", "value": value, "source": "user"} for k, a in enumerate(names) for b in names[k + 1:]]


POLAR = [(("methanol", "water"), (.4, .6), 350.0, 1e5, 0.0), (("methanol", "water"), (.4, .6), 350.0, 1e5, -0.08), (("acetone", "hexane"), (.5, .5), 400.0, 8e5, 0.05),
         (("ethanol", "water"), (.1, .9), 500.0, 3e6, 0.0)]


@pytest.mark.parametrize("names, z, T, P, k", POLAR)
def test_prsv_agrees_with_a_second_calculation(names, z, T, P, k):
    th = method("PRSV", *names, binary_parameters=kij(names, k))
    own = prsv(names, th.flasher.liquid.eos_kwargs["kappa1s"], k)
    for phase, kind in ((th.flasher.gas, "g"), (th.flasher.liquid, "l")):
        state = phase.to(T=T, P=P, zs=list(z))
        Z, lnphi, departure = own.solve(T, P, z, kind)
        assert state.Z() == pytest.approx(Z, rel=1e-4)
        assert state.lnphis() == pytest.approx(list(lnphi), abs=3e-4)
        assert state.H_dep() == pytest.approx(departure, rel=1e-3)


@pytest.mark.parametrize("names, z, T, P, k", [(("propane", "butane"), (.4, .6), 320.0, 1e6, 0.0), (("methane", "hexane"), (.3, .7), 350.0, 6e6, 0.04),
                                               (("methane", "propane"), (.8, .2), 250.0, 5e4, 0.0)])
def test_translated_equation_agrees_with_a_second_calculation(names, z, T, P, k):
    th = method("TCPR", *names, binary_parameters=kij(names, k))
    own, c = twu(names, k), np.array(th.flasher.liquid.eos_kwargs["cs"])
    for phase, kind in ((th.flasher.gas, "g"), (th.flasher.liquid, "l")):
        state = phase.to(T=T, P=P, zs=list(z))
        Z, lnphi, departure = own.solve(T, P, z, kind)
        assert state.V() == pytest.approx(Z * R * T / P - np.dot(z, c), rel=1e-4)
        assert state.lnphis() == pytest.approx(list(lnphi - c * P / (R * T)), abs=3e-4)
        assert state.H_dep() == pytest.approx(departure - np.dot(z, c) * P, rel=1e-3)


def test_api_srk_would_give_nearly_the_numbers_of_srk():
    """D405. API-SRK of Graboski and Daubert differs from SRK in the slope m = 0.48508 + 1.55171 ω − 0.15613 ω² (documentation of `thermo`)."""
    from scipy.optimize import brentq
    for name in ("propane", "hexane", "toluene"):
        own, w = Cubic("SRK", [name]), omega(CAS[name])
        own.m = np.array([0.48508 + 1.55171 * w - 0.15613 * w**2])
        srk = method("SRK", name)
        for T, (P, *_) in PURE[name].items():
            def gap(p):
                return own.solve(T, p, [1.0], "l")[1][0] - own.solve(T, p, [1.0], "g")[1][0]
            assert srk.flash_raw([1.0], T=T, VF=0.5).P == pytest.approx(brentq(gap, 0.93 * P, 1.07 * P), rel=0.01)


@pytest.mark.parametrize("package", ["APISRK", "MSRK"])
def test_a_method_that_is_not_there_is_refused(package):
    with pytest.raises(ValidationError):
        method(package, "propane", "butane")


# ------------------------------------------------------------------ PSRK


@pytest.mark.parametrize("names, z, T, V", [(("ethanol", "water"), (.3, .7), 350.0, 4e-5), (("ethanol", "water"), (.3, .7), 450.0, 5e-3),
                                            (("co2", "water", "hexane"), (.2, .3, .5), 350.0, 2e-4)])
def test_psrk_agrees_with_a_second_calculation(names, z, T, V):
    """Holderbaum and Gmehling, Fluid Phase Equilib. 70 (1991) 251: a/(bRT) = Σ x a_i/(b_i RT) + (gE/RT + Σ x ln(b/b_i))/A1, A1 = −0.64663.
    The excess Gibbs energy is that of `thermo`'s own UNIFAC; the fugacities are differences of the Helmholtz energy."""
    from thermo.unifac import PSRKIP, PSRKSG, UNIFAC

    model = method("PSRK", *names).flasher.liquid.model
    T_c, P_c = (np.array([f(CAS[n]) for n in names]) for f in (Tc, Pc))
    y = 1 - np.sqrt(T / T_c)
    c1, c2, c3 = model.c
    alpha = np.where(y > 0, 1 + c1 * y + c2 * y**2 + c3 * y**3, 1 + c1 * y) ** 2
    b, a = 0.0866403499650 * R * T_c / P_c, 0.427480233540 * (R * T_c) ** 2 / P_c * alpha

    def energy(n):  # n A_res / RT at constant volume V
        x = n / n.sum()
        excess = UNIFAC.from_subgroups(T=T, xs=x.tolist(), chemgroups=[groups(CAS[m]) for m in names], subgroups=PSRKSG, interaction_data=PSRKIP, version=0).GE()
        mean = x @ b
        q = x @ (a / b) / (R * T) + (excess / (R * T) + x @ np.log(mean / b)) / -0.64663
        return n.sum() * (-math.log(1 - n.sum() * mean / V) - q * math.log(1 + n.sum() * mean / V))

    z = np.array(z)
    F, _, dn, _ = model.terms(T, V, z)
    assert F == pytest.approx(energy(z), rel=1e-6)
    h = 1e-6
    assert list(dn) == pytest.approx([(energy(z + h * e) - energy(z - h * e)) / (2 * h) for e in np.eye(len(z))], rel=1e-5, abs=1e-6)


# ------------------------------------------------------------------ Lee–Kesler–Plöcker

CRITICAL = ([190.564, 305.32, 369.83], [4.5992e6, 4.872e6, 4.248e6], [.0115, .0995, .1523])
LKP_PAIRS = np.array([[0, 0, -.01], [0, 0, 0], [-.01, 0, 0]])
# teqp: T, density, pressure, ln φ and residual enthalpy of methane, ethane and propane (0.5, 0.3, 0.2), one pair corrected
LKP_STATES = [(250.0, 500.0, 954528.33, (-.008046852, -.1202335, -.1949528), -533.4035), (320.0, 4000.0, 7435482.2, (.01797949, -.468491, -.7819177), -3052.684),
              (230.0, 14500.0, 1663060.0, (1.362944, -.793533, -2.117555), -9273.417), (500.0, 8000.0, 35577551.0, (.1172904, -.1990316, -.3528468), -3310.339)]


@pytest.mark.parametrize("T, density, P, lnphi, enthalpy", LKP_STATES, ids=["thin", "dense gas", "liquid", "above critical"])
def test_lkp_mixture_states_of_teqp(T, density, P, lnphi, enthalpy):
    phase = HelmholtzPhase(LKP(*CRITICAL, LKP_PAIRS), [None] * 3, liquid=T == 230.0, T=T, P=P, zs=[.5, .3, .2])
    assert 1 / phase.V() == pytest.approx(density, rel=1e-6)
    assert phase.lnphis() == pytest.approx(lnphi, abs=2e-6)
    assert phase.H_dep() == pytest.approx(enthalpy, rel=1e-6)


def lee_kesler(T, P, name, liquid):
    """ln φ after Lee and Kesler, AIChE J. 21 (1975) 510: simple and reference fluid each at the same reduced temperature and pressure."""
    from scipy.optimize import brentq
    simple = ((.1181193, .265728, .154790, .030323), (.0236744, .0186984, 0.0, .042724), (.155488e-4, .623689e-4), .65392, .060167)
    heavy = ((.2026579, .331511, .027655, .203488), (.0313385, .0503618, .016901, .041577), (.48736e-4, .0740336e-4), 1.226, .03754)
    t, p, out = T / Tc(CAS[name]), P / Pc(CAS[name]), []
    for b, c, d, beta, gamma in (simple, heavy):
        B, C, D = b[0] - b[1] / t - b[2] / t**2 - b[3] / t**3, c[0] - c[1] / t + c[2] / t**3, d[0] + d[1] / t

        def excess(v):
            Z = 1 + B / v + C / v**2 + D / v**5 + c[3] / (t**3 * v**2) * (beta + gamma / v**2) * math.exp(-gamma / v**2)
            return Z * t / v - p
        grid = [.09 * 1.005**k for k in range(3000)]
        k = next(k for k in range(1, 3000) if excess(grid[k]) < 0) if liquid else next(k for k in range(2999, 0, -1) if excess(grid[k - 1]) > 0)
        v = brentq(excess, grid[k - 1], grid[k])
        Z = p * v / t
        E = c[3] / (2 * t**3 * gamma) * (beta + 1 - (beta + 1 + gamma / v**2) * math.exp(-gamma / v**2))
        out.append(Z - 1 - math.log(Z) + B / v + C / (2 * v**2) + D / (5 * v**5) + E)
    return out[0] + omega(CAS[name]) / .3978 * (out[1] - out[0])


@pytest.mark.parametrize("name", ["propane", "hexane"])
def test_known_gap_of_lkp_vapour_pressures(name):
    """T1310. The engine, like teqp, takes both fluids at one reduced volume, Lee and Kesler at one reduced pressure. The original boils within 1.5 % of
    the reference equation; ours is up to 7 % high at 0.7 Tc and gets better towards the critical point. The gap must not grow."""
    from scipy.optimize import brentq
    th = method("LKP", name)
    for (T, (P, *_)), limit in zip(PURE[name].items(), (.07, .03, .01)):
        original = brentq(lambda p: lee_kesler(T, p, name, True) - lee_kesler(T, p, name, False), .97 * P, 1.03 * P)
        assert original == pytest.approx(P, rel=0.015)
        assert th.flash_raw([1.0], T=T, VF=0.5).P == pytest.approx(P, rel=limit)


def test_known_gap_of_lkp_without_pair_parameters():
    """T1311. Seader and Henley, Separation Process Principles, example 2.6: K = 17.40, 0.01507 and 0.00575 for methane, benzene and toluene at 120 °F
    and 485 psia. Without the pair parameters of Plöcker the engine gives methane 333 and says that they are missing; the heavy ones agree."""
    names, feed = ("methane", "benzene", "toluene"), [.5894, .0715, .0214]
    z = [v / sum(feed) for v in feed]

    def flash(**options):
        th = method("LKP", *names, **options)
        state = th.flash_raw(z, T=322.04, P=3.344e6)
        return th, [y / x for y, x in zip(state.gas.zs, state.liquid0.zs)]
    th, K = flash()
    assert "missing_binary_parameter" in {i.code for i in th.issues}
    assert K[0] > 100 and K[1:] == pytest.approx([.01507, .00575], rel=0.25)
    _, K = flash(binary_parameters=[{"i": "methane", "j": j, "name": "kij", "value": -.25, "source": "user"} for j in names[1:]])
    assert 10 < K[0] < 30  # a correction of the usual size brings the published value back


# ------------------------------------------------------------------ GERG-2008

GERG_NAMES = ["methane", "ethane", "propane", "nitrogen", "co2"]
GERG = [(200.0, 300.0, 476534.72, (-.02844815, -.1021556, -.1684575, .002423731, -.06607673), -225.3521),
        (300.0, 2500.0, 5394454.3, (-.08315907, -.3478448, -.5609138, .05032837, -.2073175), -1257.378),
        (300.0, 9000.0, 16178365.0, (-.220857, -1.002416, -1.592841, .2094627, -.6158774), -3697.977)]


@pytest.mark.parametrize("T, density, P, lnphi, enthalpy", GERG, ids=["thin", "dense gas", "above critical"])
def test_gerg_mixture_states_of_teqp(T, density, P, lnphi, enthalpy):
    phase = HelmholtzPhase(Gerg([CAS[n] for n in GERG_NAMES]), [None] * 5, liquid=False, T=T, P=P, zs=[.75, .1, .05, .04, .06])
    assert 1 / phase.V() == pytest.approx(density, rel=1e-5)
    assert phase.lnphis() == pytest.approx(lnphi, abs=1e-5)
    assert phase.H_dep() == pytest.approx(enthalpy, rel=1e-5)


@pytest.mark.parametrize("name", ["methane", "propane", "hexane", "nitrogen"])
def test_gerg_boils_like_the_reference_equation(name):
    """The short equations of GERG-2008 for pure fluids; Kunz and Wagner give 0.05 to 0.2 % against the long ones."""
    th = method("GERG2008", name)
    for T, (P, H, liquid, vapour) in PURE[name].items():
        state = th.flash_raw([1.0], T=T, VF=0.5)
        assert (state.P, state.gas.H() - state.liquid0.H()) == pytest.approx((P, H), rel=.005)
        assert (1 / state.liquid0.V(), 1 / state.gas.V()) == pytest.approx((liquid, vapour), rel=.005)


def test_gerg_with_the_ideal_gas_heat_of_the_data_bank():
    """Enthalpy differences of a gas: residual part of the equation, ideal part of the data bank."""
    gas = method("GERG2008", "methane", "ethane", "propane").flasher.gas
    for T, P, density, enthalpy in GAS[G1]:
        state = gas.to(T=T, P=P, zs=list(G1[1]))
        assert 1 / state.V() == pytest.approx(density, rel=1e-3)
        assert state.H_dep() == pytest.approx(enthalpy, rel=5e-3)


def test_estimated_translation_without_a_liquid_volume():
    """c = (0.0198 ω − 0.0065) R Tc / Pc, the paper's correlation; a volume far from the equation's own is not trusted either."""
    from opd_engine.adapters.translated_pr import translation
    T_c, P_c, w = 500.0, 3e6, .3
    expected = (.0198 * .3 - .0065) * 8.31446261815324 * 500.0 / 3e6
    assert translation(T_c, P_c, w, None, None) == pytest.approx(expected, rel=1e-9)
    assert translation(T_c, P_c, w, 1e-2, 5e5) == pytest.approx(expected, rel=1e-9)
