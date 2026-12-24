"""Enthalpy and entropy of the liquid of the activity-coefficient packages (T1260) and the liquid water of GERG-2008 (T1261)."""

import math
import random

import pytest

pytest.importorskip("thermo")

from reference_fluids import HEATING, component
from test_units_t09 import one_unit, q, solve, st
from test_val_heat_streams import MOLAR_MASS, heater

from opd_engine.adapters.henry import HENRY
from opd_engine.adapters.liquid_enthalpy import ActivityLiquid
from opd_engine.adapters.reference import _Thermo, _vapor_fraction
from opd_engine.models import load
from thermo import GibbsExcessLiquid

from chemicals import Hfl

R = 8.31446261815324
CAS = {"ethanol": "64-17-5", "n-heptane": "142-82-5", "acetone": "67-64-1", "cyclohexane": "110-82-7", "water": "7732-18-5",
       "toluene": "108-88-3", "benzene": "71-43-2", "acetic acid": "64-19-7", "methane": "74-82-8", "carbon dioxide": "124-38-9"}


def components(*names):
    return [{"id": f"c{k}", "name": n, "cas": CAS[n]} for k, n in enumerate(names)]


def thermo_of(package, *names, comps=None, **extra):
    comps = comps or components(*names)
    doc = one_unit({"id": "U", "type": "valve", "specs": {"pressure_drop": q(0.0, "Pa")}}, comps,
                   {"in": st(300.0, 101325, 1.0, {c["id"]: 1 / len(comps) for c in comps})}, ["out"], package)
    doc["thermo"].update(extra)
    loaded = load(doc)
    return _Thermo(loaded[0] if isinstance(loaded, tuple) else loaded)


def liquid(t):
    return t.flasher.liquids[0] if len(t.ids) == 1 else t.flasher.liquid


# ---- against measurements and reference equations of state

@pytest.mark.parametrize("package", ["IDEAL", "NRTL", "WILSON", "UNIFAC", "UNIFAC_DORTMUND", "UNIQUAC"])
@pytest.mark.parametrize("row", [r for r in HEATING if r[0] in ("water", "toluene") and r[3] <= 400], ids=lambda r: r[0])
def test_heating_a_liquid(package, row):
    """Before T1260 the packages took 9 % (water) and 6 % (toluene) too little heat."""
    fluid, P, low, high, h_low, h_high = row
    expected = 2.0 * MOLAR_MASS[fluid] / 1000 * (h_high - h_low)
    assert heater({"temperature": q(high, "K")}, fluid, low, P, package)[0] == pytest.approx(expected, rel=0.005)


# Constant-pressure heat capacity of the liquid at 298.15 K, J/(mol K): lowest and highest of three calorimetric values in
# the NIST Chemistry WebBook (read 24 December 2026).
MEASURED = [("ethanol", 112.09, 112.67),  # Fortier and Benson 1976; Haida et al. 1977; Zegers and Somsen 1984
            ("n-heptane", 224.71, 224.93),  # Fortier and Benson 1976; Tanaka et al. 1985; Huffman et al. 1961
            ("acetone", 123.80, 126.6),  # Costas and Patterson 1985; Saluja et al. 1979; Petrov et al. 1989
            ("cyclohexane", 156.00, 156.31)]  # Trejo et al. 1991; Fortier et al. 1979; Ruehrwein and Huffman 1943


@pytest.mark.parametrize(("name", "low", "high"), MEASURED, ids=[r[0] for r in MEASURED])
def test_measured_heat_capacities(name, low, high):
    cp = liquid(thermo_of("IDEAL", name)).to(T=298.15, P=101325, zs=[1.0]).Cp()
    assert 0.995 * low < cp < 1.005 * high


def test_boiling_at_one_atmosphere():
    """Against the steam tables of IF97."""
    t, steam = thermo_of("NRTL", "water"), thermo_of("IAPWS97", "water")
    edges = [t.flash_raw([1.0], P=101325, VF=vf) for vf in (0.0, 1.0)]
    table = [steam.flash_raw([1.0], P=101325, VF=vf) for vf in (0.0, 1.0)]
    assert edges[0].T == pytest.approx(table[0].T, abs=0.02)
    assert edges[1].H() - edges[0].H() == pytest.approx(table[1].H() - table[0].H(), rel=0.002)
    assert edges[1].S() - edges[0].S() == pytest.approx((edges[1].H() - edges[0].H()) / edges[0].T, rel=1e-4)


def test_formation_enthalpy_of_liquid_water():
    """The tabulated value of the liquid, −285.8 kJ/mol, from that of the ideal gas and the liquid of the package."""
    t = thermo_of("IDEAL", "water")
    assert t.Hf([1.0]) + liquid(t).to(T=298.15, P=101325, zs=[1.0]).H() == pytest.approx(Hfl(CAS["water"]), abs=400)


# ---- consistency

@pytest.mark.parametrize("names", [("water",), ("ethanol", "water"), ("benzene", "toluene", "methane")])
def test_derivatives(names):
    """cp = ∂h/∂T and ∂s/∂T = cp/T, below the data, inside and above the end of the curve (0.9 Tc)."""
    rng = random.Random(0)
    phase = liquid(thermo_of("IDEAL" if len(names) == 3 else "NRTL", *names))
    for _ in range(40):
        T = rng.uniform(120, 650)
        weights = [rng.random() for _ in names]
        zs = [w / sum(weights) for w in weights]
        d = 1e-3
        a, b, c = (phase.to(T=T + x, P=2e5, zs=zs) for x in (-d, d, 0))
        assert (b.H() - a.H()) / (2 * d) == pytest.approx(c.Cp(), rel=1e-4)
        assert (b.S() - a.S()) / (2 * d) == pytest.approx(c.Cp() / T, rel=1e-4)
        assert c.dS_dT() == pytest.approx(c.Cp() / T)


def test_fugacities_decide_the_phase():
    """The Gibbs energy still belongs to the vapour pressure: equal for both phases there, and that of `thermo` itself."""
    t = thermo_of("NRTL", "ethanol", "water")
    phase, plain = liquid(t), GibbsExcessLiquid(VaporPressures=t.props.VaporPressures, HeatCapacityGases=t.props.HeatCapacityGases,
                                                VolumeLiquids=t.props.VolumeLiquids, equilibrium_basis="Psat",
                                                GibbsExcessModel=liquid(t).GibbsExcessModel)
    for T, x in ((300.0, 0.2), (350.0, 0.7), (420.0, 0.95)):
        a, b = (p.to(T=T, P=1.5e5, zs=[x, 1 - x]) for p in (phase, plain))
        assert a.lnphis() == pytest.approx(b.lnphis())
        assert a.G_dep() == pytest.approx(b.G_dep(), rel=1e-6, abs=1e-6)
        assert a.G() == pytest.approx(b.G(), rel=1e-9, abs=1e-6)


@pytest.mark.parametrize("package", ["IDEAL", "NRTL", "WILSON", "UNIFAC"])
def test_energy_flashes_find_the_state_again(package):
    rng = random.Random(1)
    t = thermo_of(package, "ethanol", "water")
    for _ in range(15):
        zs, T, P = [z := rng.uniform(0.05, 0.95), 1 - z], rng.uniform(300, 420), rng.uniform(5e4, 5e5)
        state = t.flash_raw(zs, T=T, P=P)
        assert t.flash_raw(zs, P=P, H=state.H()).T == pytest.approx(T, abs=1e-3)
        assert t.flash_raw(zs, P=P, S=state.S()).T == pytest.approx(T, abs=1e-3)


# ---- where the older equation stays

def test_vapour_of_pairs_keeps_the_single_molecule():
    """Acetic acid boils with 24 kJ/mol because its vapour is made of pairs; the ideal gas here is the single molecule."""
    t = thermo_of("IDEAL", "acetic acid")
    T = t.constants.Tbs[0]
    vapor, state = t.props.VaporPressures[0], liquid(t).to(T=T, P=101325, zs=[1.0])
    assert t.props.EnthalpyVaporizations[0](T) < 25e3
    clapeyron = R * T**2 * math.log(vapor(T + 0.1) / vapor(T - 0.1)) / 0.2
    assert t.flasher.gas.to(T=T, P=101325, zs=[1.0]).H() - state.H() == pytest.approx(clapeyron, rel=1e-3)
    assert state.Cp() == pytest.approx(t.props.HeatCapacityLiquids[0](T), rel=1e-3)


def test_dissolved_gas_of_henrys_law_keeps_its_heat_of_solution():
    """CO₂ in water at 25 °C: the slope of the constant in Sander's compilation (2023) times R, −19 kJ/mol."""
    comps = components("carbon dioxide", "water")
    t = thermo_of("NRTL", comps=comps, henry_components=["c0"])
    phase, gas = liquid(t), t.flasher.gas
    x = 1e-3
    mixed, water = (phase.to(T=298.15, P=1e5, zs=z).H() for z in ([x, 1 - x], [1e-12, 1 - 1e-12]))
    pure_gas = gas.to(T=298.15, P=1e5, zs=[1.0, 0.0]).H()
    assert (mixed - (1 - x) * water) / x - pure_gas == pytest.approx(-R * HENRY[CAS["carbon dioxide"]][1], rel=0.06)


def test_a_component_without_data_keeps_the_older_equation():
    phase = liquid(thermo_of("IDEAL", "water", "toluene"))
    assert isinstance(phase, ActivityLiquid) and all(phase.curves)
    phase.curves = [None, None]
    plain = GibbsExcessLiquid(VaporPressures=phase.VaporPressures, HeatCapacityGases=phase.HeatCapacityGases,
                              VolumeLiquids=phase.VolumeLiquids, equilibrium_basis="Psat")
    a, b = (p.to(T=350.0, P=2e5, zs=[0.4, 0.6]) for p in (phase, plain))
    for name in ("H", "S", "Cp", "G"):
        assert getattr(a, name)() == pytest.approx(getattr(b, name)(), rel=1e-9)


def test_an_entered_heat_capacity_is_used():
    comps = components("water")
    comps[0]["correlations"] = [{"property": "liquid_heat_capacity", "equation": "DIPPR100", "coefficients": [80.0], "T_min": 273.0, "T_max": 600.0}]
    assert liquid(thermo_of("IDEAL", comps=comps)).to(T=330.0, P=1e5, zs=[1.0]).Cp() == pytest.approx(80.0, rel=1e-6)


# ---- T1261

@pytest.mark.parametrize("P", [1e4, 1e5, 1e6, 5e6, 3e7])
@pytest.mark.parametrize("T", [280.0, 300.0, 320.0, 340.0, 350.0, 400.0])
def test_gerg_names_liquid_water(T, P):
    """Phase and density of IF97. At 320 K and 300 bar the search for a gas once returned 309 kg/m³, a root on a swing
    of the isotherm between gas and liquid; at 300 K the liquid was called a vapour."""
    state, table = (thermo_of(p, "water").flash_raw([1.0], T=T, P=P) for p in ("GERG2008", "IAPWS97"))
    assert _vapor_fraction(state) == _vapor_fraction(table)
    assert state.V() == pytest.approx((table.liquid0 or table.gas).V(), rel=0.003)


def test_gerg_water_through_a_pump():
    doc = one_unit({"id": "P", "type": "pump", "specs": {"pressure": q(5e6, "Pa"), "efficiency": q(1.0, "1")}}, component("water"),
                   {"in": st(300.0, 1e5, 1.0, {"f": 1.0})}, ["out"], "GERG2008")
    out = solve(doc)[0]
    assert out["units"]["P"]["power"]["value"] == pytest.approx(0.01801528 * 4.9e6 / 997.6, rel=0.003)


def test_gerg_dense_gas_beside_water_is_a_gas():
    comps = components("water", "carbon dioxide", "methane")
    t = thermo_of("GERG2008", comps=comps)
    for P in (1e5, 1e6, 1e7, 3e7):
        assert _vapor_fraction(t.flash_raw([0.95, 0.03, 0.02], T=300.0, P=P)) == pytest.approx(0.05, abs=0.003)
