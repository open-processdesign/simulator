"""Transport properties, compressed liquids and surface tension of water with organics (T374, T375, T376).

Pure fluids: reference equations read from Wolfram ThermodynamicData on 24 December 2026, chosen by a rule: the common
fluids at 300 K (or just above their critical temperature) at 1 bar, near 50 bar and at 200 to 500 bar. Limits were set
from the usual scatter of the methods: density 1 % (3 % for alcohols and for gases of a cubic equation), viscosity 3 % for a
gas and 10 % for a liquid under pressure, conductivity 5 % for a gas and 5 % for a liquid. Points outside are listed by size.
"""

import math
import random

import pytest

pytest.importorskip("thermo")

from chemicals import viscosity as mu_module
from chemicals.thermal_conductivity import k_air_lemmon

from test_units_t09 import one_unit, q, st

from opd_engine.adapters import transport
from opd_engine.adapters.reference import _side_fluid, _Thermo, stream_properties
from opd_engine.models import load

CAS = {"water": "7732-18-5", "toluene": "108-88-3", "n-heptane": "142-82-5", "benzene": "71-43-2", "ethanol": "64-17-5", "methanol": "67-56-1",
       "propane": "74-98-6", "methane": "74-82-8", "nitrogen": "7727-37-9", "CO2": "124-38-9", "hydrogen": "1333-74-0", "ammonia": "7664-41-7",
       "ethane": "74-84-0", "oxygen": "7782-44-7", "argon": "7440-37-1", "decane": "124-18-5", "cyclohexane": "110-82-7", "acetone": "67-64-1",
       "glycol": "107-21-1"}

# fluid, T, P, density kg/m³, viscosity Pa s, conductivity W/(m K)
LIQUID = [
    ("water", 300, 1e5, 996.5563, 8.53743e-4, 0.609499), ("water", 300, 5e7, 1017.846, 8.52905e-4, 0.635413), ("water", 450, 2e6, 891.0412, 1.534865e-4, 0.673513),
    ("toluene", 300, 1e5, 860.5122, 5.406095e-4, 0.129841), ("toluene", 300, 5e7, 893.8635, 7.756758e-4, 0.144636), ("toluene", 400, 1e6, 763.5392, 2.212931e-4, 0.103669),
    ("n-heptane", 300, 1e5, 678.0317, 3.805080e-4, 0.121616), ("n-heptane", 300, 5e7, 716.3705, 6.349975e-4, 0.141606), ("benzene", 320, 1e5, 850.4223, 4.542455e-4, 0.134081),
    ("ethanol", 300, 1e5, 783.5391, 1.044518e-3, 0.163135), ("ethanol", 300, 5e7, 820.1893, 1.344475e-3, 0.186463), ("methanol", 300, 1e5, 784.5887, 5.293878e-4, 0.200230),
    ("propane", 300, 2e6, 492.6205, 9.733077e-5, 0.0939900), ("propane", 300, 3e7, 544.6718, 1.410641e-4, 0.116847), ("ammonia", 300, 2e6, 600.8841, 1.300939e-4, 0.482023),
    ("decane", 330, 1e5, 701.7237, 5.62579e-4, 0.121360), ("decane", 330, 2e7, 719.1065, 7.02781e-4, 0.129619),
    ("cyclohexane", 330, 1e5, 743.3251, 5.54341e-4, 0.109890), ("cyclohexane", 330, 2e7, 762.6923, 7.19085e-4, 0.117564),
]
GAS = [
    ("water", 600, 1e6, 3.687072, 2.134860e-5, 0.0478020), ("propane", 400, 1e5, 1.334199, 1.081914e-5, 0.0309945), ("propane", 400, 3e6, 50.55111, 1.198389e-5, 0.0349591),
    ("methane", 300, 1e5, 0.6442543, 1.113552e-5, 0.0342140), ("methane", 300, 5e6, 34.97171, 1.206716e-5, 0.0381442), ("methane", 300, 2e7, 155.2765, 1.906802e-5, 0.0614275),
    ("nitrogen", 300, 1e5, 1.123279, 1.788992e-5, 0.0259682), ("nitrogen", 300, 1e7, 111.7254, 1.996129e-5, 0.0311413), ("nitrogen", 300, 3e7, 294.7812, 2.680416e-5, 0.0442605),
    ("CO2", 320, 1e5, 1.660637, 1.598347e-5, 0.0184238), ("CO2", 320, 5e6, 107.2157, 1.724045e-5, 0.0226938), ("CO2", 350, 1.5e7, 449.2035, 3.385186e-5, 0.0521323),
    ("hydrogen", 300, 1e5, 0.0807709, 8.938462e-6, 0.186697), ("hydrogen", 300, 1e7, 7.625442, 9.057605e-6, 0.195623), ("ethane", 320, 3e6, 42.77039, 1.113477e-5, 0.0277292),
    ("oxygen", 300, 1e7, 134.5739, 2.315345e-5, 0.0314664), ("argon", 300, 1e7, 167.6026, 2.558307e-5, 0.0221917),
]
# Points outside the limits above, with the size of their deviation: density, viscosity, conductivity
WIDER = {("methane", 2e7): (0.03, 0.06, 0.085), ("nitrogen", 3e7): (0.05, 0.065, 0.05), ("CO2", 1.5e7): (0.05, 0.03, 0.075), ("CO2", 5e6): (0.03, 0.055, 0.05),
         ("propane", 3e7): (0.01, 0.10, 0.105), ("water", 5e7): (0.015, 0.03, 0.05)}


def thermo_of(package, *names):
    comps = [{"id": f"c{k}", "name": n, "cas": CAS[n]} for k, n in enumerate(names)]
    return _Thermo(load(one_unit({"id": "U", "type": "valve", "specs": {"pressure_drop": q(0.0, "Pa")}}, comps,
                                 {"in": st(300.0, 1e5, 1.0, {c["id"]: 1 / len(comps) for c in comps})}, ["out"], package)))


@pytest.mark.parametrize("row", LIQUID + GAS, ids=lambda r: f"{r[0]}-{r[1]}K-{r[2]:.0e}")
def test_pure_fluids(row):
    """The stream table and the exchanger rating against the reference equations."""
    name, T, P, rho, mu, k = row
    th, gas = thermo_of("PR", name), row in GAS
    state = th.flash([1.0], T=T, P=P)
    state.F = 1.0
    stream, side = stream_properties(th, state), _side_fluid(th, state, T, P)[0]
    limits = WIDER.get((name, P), (0.03 if gas or name == "ethanol" else 0.01, 0.03 if gas else 0.10 if P > 1e6 else 0.02, 0.05 if P > 1e6 else 0.01))
    assert stream["density"]["value"] == pytest.approx(rho, rel=limits[0]) and side.rho == pytest.approx(rho, rel=limits[0])
    assert stream["viscosity"]["value"] == pytest.approx(mu, rel=limits[1]) and side.mu == pytest.approx(mu, rel=limits[1])
    assert side.k == pytest.approx(k, rel=limits[2])


@pytest.mark.parametrize(("T", "P"), [(300.0, 1e5), (400.0, 1e5), (600.0, 1e5), (300.0, 5e6), (400.0, 1e7), (300.0, 2e7)])
def test_air(T, P):
    """A mixture under pressure: air of Lemmon and Jacobsen (2004), whose parameters none of our methods use."""
    zs = [0.7812, 0.2096, 0.0092]
    th = thermo_of("PR", "nitrogen", "oxygen", "argon")
    ws = [z * m for z, m in zip(zs, th.constants.MWs)]
    ws = [w / sum(ws) for w in ws]
    rho = 1 / th.flasher.gas.to(T=T, P=P, zs=zs).V()
    assert th.props.ViscosityGasMixture.mixture_property(T, P, zs, ws) == pytest.approx(mu_module.mu_air_lemmon(T, rho), rel=0.03)
    assert th.props.ThermalConductivityGasMixture.mixture_property(T, P, zs, ws) == pytest.approx(k_air_lemmon(T, rho), rel=0.04)


def test_jossi_equation():
    """The worked value of polykin's documentation: ethylene at 350 K and 100 bar, ρr = 130/184, 6.76e-6 Pa s."""
    assert transport.jossi(130 / 184, 28.05, 282.4, 50.4e5) == pytest.approx(6.76e-6, rel=1e-3)
    assert transport.jossi(0.0, 28.05, 282.4, 50.4e5) == 0.0
    values = [transport.jossi(0.05 * k, 28.05, 282.4, 50.4e5) for k in range(60)]
    assert values == sorted(values)


def test_volume_of_the_gas_is_that_of_the_property_method():
    from thermo import PRMIX

    rng = random.Random(0)
    th = thermo_of("PR", "methane", "CO2", "propane")
    c = th.constants
    for _ in range(40):
        weights = [rng.random() for _ in range(3)]
        zs = [w / sum(weights) for w in weights]
        T, P = rng.uniform(280, 500), 10 ** rng.uniform(4, 7.5)
        eos = PRMIX(T=T, P=P, zs=zs, Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas)
        assert transport.gas_volume(T, P, c.Tcs, c.Pcs, c.omegas, zs) == pytest.approx(eos.V_g if hasattr(eos, "V_g") else eos.V_l, rel=1e-4)


def test_mixture_of_one_is_the_pure_component():
    """The rules of `thermo` took 2 % off a liquid's conductivity and added 6 to 25 % to a gas's."""
    th = thermo_of("PR", "toluene", "propane")
    p = th.props
    for zs in ([1.0, 0.0], [0.0, 1.0]):
        i = zs.index(1.0)
        assert p.ThermalConductivityLiquidMixture.mixture_property(300.0, 1e5, zs, zs) == pytest.approx(p.ThermalConductivityLiquids[i].T_dependent_property(300.0), rel=1e-3)
        assert p.ThermalConductivityGasMixture.mixture_property(400.0, 1e3, zs, zs) == pytest.approx(p.ThermalConductivityGases[i].T_dependent_property(400.0), rel=1e-3)
        assert p.ViscosityGasMixture.mixture_property(400.0, 1e3, zs, zs) == pytest.approx(p.ViscosityGases[i](400.0, 1e3), rel=1e-3)
        near = [abs(z - 1e-9) for z in zs]
        for model in ("ThermalConductivityLiquidMixture", "ThermalConductivityGasMixture", "ViscosityGasMixture", "ViscosityLiquidMixture", "SurfaceTensionMixture"):
            a, b = (getattr(p, model).mixture_property(300.0, 1e5, x, x) for x in (zs, near))
            assert a == pytest.approx(b, rel=1e-5), model


def test_compression_starts_at_ten_bar_without_a_step():
    th = thermo_of("PR", "propane")
    V = [th.liquid_volume([1.0], 300.0, P) for P in (9.99e5, 1.0e6, 1.001e6, 2e6, 1e7, 5e7)]
    assert V[0] == V[1] and V[2] == pytest.approx(V[1], rel=1e-5) and V[1:] == sorted(V[1:], reverse=True)


# Ethanol in water at 25 °C: mass fraction, surface tension N/m; CRC Handbook and Vázquez et al. (1995) as printed in table 1 of
# de Goede et al., Langmuir 34 (2018) 5163. The table names no temperature; its pure water, 72.0 mN/m and 0.89 mPa s, is that of 25 °C.
ETHANOL_WATER = [(0.05, 0.0564), (0.10, 0.0481), (0.15, 0.0427), (0.20, 0.0380), (0.40, 0.0302), (0.60, 0.0262), (0.80, 0.0238), (1.0, 0.0218)]


@pytest.mark.parametrize(("w", "sigma"), ETHANOL_WATER)
def test_surface_tension_of_ethanol_and_water(w, sigma):
    """Within 10 %; the rule for ordinary mixtures is up to 50 % too high here."""
    th = thermo_of("NRTL", "ethanol", "water")
    a, b = w / 46.069, (1 - w) / 18.015
    zs = [a / (a + b), b / (a + b)]
    found = th.props.SurfaceTensionMixture.mixture_property(298.15, 101325, zs, [w, 1 - w])
    assert found == pytest.approx(sigma, rel=0.10 if w < 0.2 else 0.05)


def test_surface_tension_limits_and_other_mixtures():
    th = thermo_of("NRTL", "acetone", "water", "methanol")
    s = th.props.SurfaceTensionMixture
    pure = [s.mixture_property(300.0, 1e5, z, z) for z in ([1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0])]
    assert pure == pytest.approx([p.T_dependent_property(300.0) for p in th.props.SurfaceTensions], rel=1e-6)
    line = [s.mixture_property(300.0, 1e5, [x, 1 - x, 0.0], [x, 1 - x, 0.0]) for x in (0, 1e-9, 0.01, 0.05, 0.2, 0.5, 0.9, 1)]
    assert line == sorted(line, reverse=True) and line[1] == pytest.approx(line[0], rel=1e-4)
    assert pure[2] < s.mixture_property(300.0, 1e5, [0.1, 0.6, 0.3], [0.2, 0.5, 0.3]) < pure[1]
    assert [transport.segments(CAS[n]) for n in ("ethanol", "methanol", "acetone", "toluene", "glycol", "water")] == [2, 1, 2, None, None, None]
    # hydrocarbons keep the rule of Winterfeld, Scriven and Davis
    other = thermo_of("PR", "benzene", "toluene").props.SurfaceTensionMixture
    assert other.mixture_property(300.0, 1e5, [0.5, 0.5], [0.46, 0.54]) == other.base.mixture_property(300.0, 1e5, [0.5, 0.5], [0.46, 0.54])


def test_an_aqueous_mixture_has_a_viscosity():
    """`thermo` turns to an equation for salts as soon as water is present, which has nothing to say about ethanol: the viscosity was missing."""
    th = thermo_of("NRTL", "ethanol", "water")
    state = th.flash([0.2, 0.8], T=298.15, P=1e5)
    state.F = 1.0
    mu = stream_properties(th, state)["viscosity"]["value"]
    parts = [p.T_dependent_property(298.15) for p in th.props.ViscosityLiquids]
    assert math.log(mu) == pytest.approx(0.2 * math.log(parts[0]) + 0.8 * math.log(parts[1]), rel=1e-4)
    # Measured: 2.85 mPa s. Hydrogen bonds make the mixture three times as viscous as this rule says (docs/VALIDATION.md, T1272).
    assert mu == pytest.approx(0.93e-3, rel=0.02)
