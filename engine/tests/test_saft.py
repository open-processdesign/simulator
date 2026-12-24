"""PC-SAFT and CPA (T188): equations, parameters and flashes against reference values and measurements."""

import math

import numpy as np
import pytest
from chemicals import iapws95_Psat
from thermo import HeatCapacityGas

from opd_engine.adapters import saft
from opd_engine.adapters.association_eos import HelmholtzPhase, PcSaft
from opd_engine.adapters.reference import ReferenceAdapter, _Thermo, binary_parameter_table
from opd_engine.diagrams import diagram
from opd_engine.models import Flowsheet

CAS = {"water": "7732-18-5", "methanol": "67-56-1", "ethanol": "64-17-5", "acetic acid": "64-19-7", "hexane": "110-54-3",
       "methane": "74-82-8", "propane": "74-98-6", "benzene": "71-43-2", "toluene": "108-88-3", "carbon dioxide": "124-38-9", "acetone": "67-64-1",
       "tetrahydrofuran": "109-99-9", "dioxane": "123-91-1", "acetonitrile": "75-05-8", "butanone": "78-93-3", "methyl acetate": "79-20-9",
       "pyridine": "110-86-1", "monoethanolamine": "141-43-5", "helium": "7440-59-7"}
ATM = 101325.0
# Gross & Sadowski (2001) as in feos, gross2001.json
PROPANE = {"m": 2.001829, "sigma": 3.618353, "epsilon": 208.1101}


def thermo(package: str, *names: str, **extra) -> _Thermo:
    return _Thermo(flowsheet(package, *names, **extra))


def flowsheet(package: str, *names: str, **extra) -> Flowsheet:
    components = [{"id": n.replace(" ", "_"), "name": n, "cas": CAS[n]} for n in names]
    return Flowsheet.model_validate({"name": "t", "components": components, "thermo": {"package": package, **extra}, "units": [], "streams": []})


def pressure(model, T, V, n=np.ones(1)):
    return HelmholtzPhase(model, [None] * len(n), liquid=False, T=T, P=1e5, zs=list(n))._pressure(T, V, n)


def test_the_critical_point_of_propane_is_that_of_feos():
    """feos 0.8 gives 375.1244 K with these parameters (feos, tests of its Python package)."""
    model = PcSaft([PROPANE], np.zeros((1, 1)), {})
    volumes = np.linspace(1.5e-4, 3.0e-4, 400)

    def lowest_slope(T):
        return min(pressure(model, T, V)[1] for V in volumes)

    assert lowest_slope(375.1244 + 0.01) > 0 > lowest_slope(375.1244 - 0.01)


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
@pytest.mark.parametrize("names", [("water", "ethanol", "acetone"), ("methane", "benzene", "carbon dioxide")])
def test_pressure_and_fugacities_are_derivatives_of_the_helmholtz_energy(package, names):
    th = thermo(package, *names)
    model, n, T = th.flasher.gas.model, np.array([0.2, 0.5, 0.3]), 330.0
    for filled in (0.02, 0.8 * model.dense):
        V = model.limit(T, n) / filled
        _, dV, dn, _ = model.terms(T, V, n)
        h = 1e-5
        assert dV == pytest.approx((model.terms(T, V * (1 + h), n)[0] - model.terms(T, V * (1 - h), n)[0]) / (2 * h * V), rel=1e-6)
        for i in range(3):
            step = h * np.eye(3)[i]
            assert dn[i] == pytest.approx((model.terms(T, V, n + step)[0] - model.terms(T, V, n - step)[0]) / (2 * h), rel=1e-6)
        assert complex(model.isotherm(T, n)(V)).real == pytest.approx(dV, rel=1e-10)


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
@pytest.mark.parametrize("liquid", [True, False])
def test_enthalpy_entropy_and_fugacity_agree(package, liquid):
    """Gibbs–Helmholtz: d(ln φ)/dT = −H_dep/(R T²) for the mixture; G = H − T S."""
    th = thermo(package, "water", "methanol")
    phase = (th.flasher.liquid if liquid else th.flasher.gas).to_TP_zs(350.0, 5e4, [0.4, 0.6])
    by_T = sum(z * d for z, d in zip(phase.zs, phase.dlnphis_dT()))
    assert phase.H_dep() == pytest.approx(-8.31446261815324 * 350.0**2 * by_T, rel=1e-6)
    assert phase.H_dep() - 350.0 * phase.S_dep() == pytest.approx(8.31446261815324 * 350.0 * phase.lnphi(), rel=1e-8)


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
@pytest.mark.parametrize("T", [300.0, 373.15, 450.0, 550.0])
def test_vapour_pressure_of_water(package, T):
    assert thermo(package, "water").flash_raw([1.0], T=T, VF=0.0).P == pytest.approx(iapws95_Psat(T), rel=0.03)


def test_density_of_water_and_hexane():
    """997.0 and 654.8 kg/m³ at 25 °C and 1 atm (NIST)."""
    for name, value, tolerance in (("water", 997.0, 0.04), ("hexane", 654.8, 0.01)):
        th = thermo("PCSAFT", name)
        assert th.constants.MWs[0] / 1000 / th.flash_raw([1.0], T=298.15, P=ATM).V() == pytest.approx(value, rel=tolerance)
    th = thermo("CPA", "water")
    assert 0.01801528 / th.flash_raw([1.0], T=298.15, P=ATM).V() == pytest.approx(997.0, rel=0.04)


def test_acetic_acid_vapour_holds_dimers():
    """At the boiling point the vapour is far from ideal, Z ≈ 0.6, although it is at 1 atm only."""
    vapour = thermo("CPA", "acetic acid").flash_raw([1.0], P=ATM, VF=1.0)
    assert vapour.T == pytest.approx(391.0, abs=0.5)
    assert 0.55 < vapour.gas.Z() < 0.78


# Mole fraction of the first, boiling point in °C, its fraction in the vapour; Gmehling & Onken / Perry's.
MEASURED = [
    ("methanol", "water", 0.3, 78.0, 0.665), ("methanol", "water", 0.5, 73.1, 0.779), ("ethanol", "water", 0.8943, 78.15, 0.894),
    ("ethanol", "benzene", 0.448, 67.9, 0.448), ("methanol", "hexane", 0.5, 50.0, 0.50),
]
SOLVATED = [
    ("acetone", 0.5, 60.0, 0.849), ("tetrahydrofuran", 0.82, 63.5, 0.82), ("dioxane", 0.48, 87.6, 0.48), ("acetonitrile", 0.69, 76.3, 0.69),
    ("butanone", 0.65, 73.4, 0.65), ("methyl acetate", 0.89, 56.4, 0.89), ("pyridine", 0.24, 93.6, 0.24),
]


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
@pytest.mark.parametrize("a, b, x, T, y", MEASURED)
def test_bubble_points_at_one_atmosphere(package, a, b, x, T, y):
    result = thermo(package, a, b).flash_raw([x, 1 - x], P=ATM, VF=0.0)
    assert result.T - 273.15 == pytest.approx(T, abs=2.5)
    assert result.gas.zs[0] == pytest.approx(y, abs=0.05)


@pytest.mark.parametrize("name, x, T, y", SOLVATED)
def test_solvation_by_water_in_cpa(name, x, T, y):
    """One bonding volume describes all seven; without it these come out 10 to 16 K low."""
    result = thermo("CPA", name, "water").flash_raw([x, 1 - x], P=ATM, VF=0.0)
    assert result.T - 273.15 == pytest.approx(T, abs=4.0)
    assert result.gas.zs[0] == pytest.approx(y, abs=0.11)


def test_mutual_solubility_of_water_and_hexane_in_cpa():
    """x(hexane) ≈ 2.5e-6 and x(water) ≈ 4.8e-4 at 25 °C (IUPAC Solubility Data Series 81). A cubic equation
    without association cannot have both right."""
    result = thermo("CPA", "hexane", "water").flash_raw([0.5, 0.5], T=298.15, P=1e6)
    oil, aqueous = sorted((p.zs for p in result.phases), key=lambda zs: -zs[0])
    assert aqueous[0] == pytest.approx(2.5e-6, rel=0.35)
    assert oil[1] == pytest.approx(4.8e-4, rel=0.35)


def test_carbon_dioxide_and_methane_in_water_under_pressure():
    """x(CO2) = 0.0205 at 50 °C and 100 bar (Spycher et al. 2003); x(CH4) = 0.00136 at 37.8 °C and 69 bar (Culberson & McKetta 1951)."""
    result = thermo("CPA", "carbon dioxide", "water").flash_raw([0.3, 0.7], T=323.15, P=1e7)
    assert min(p.zs[0] for p in result.phases) == pytest.approx(0.0205, rel=0.2)
    result = thermo("CPA", "methane", "water").flash_raw([0.3, 0.7], T=310.93, P=6.9e6)
    assert min(p.zs[0] for p in result.phases) == pytest.approx(0.00136, rel=0.1)


def test_cpa_without_bonds_is_soave_redlich_kwong():
    names, zs = ("methane", "propane", "benzene"), [0.5, 0.3, 0.2]
    cpa, srk = (thermo(p, *names).flash_raw(zs, T=300.0, P=2e6) for p in ("CPA", "SRK"))
    assert cpa.VF == pytest.approx(srk.VF, rel=1e-6)
    assert cpa.gas.zs == pytest.approx(srk.gas.zs, rel=1e-6)
    assert cpa.H() == pytest.approx(srk.H(), rel=1e-6)


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
@pytest.mark.parametrize("names, zs", [(("ethanol", "water"), [0.3, 0.7]), (("propane", "benzene"), [0.4, 0.6]), (("water",), [1.0])])
def test_flashes_with_energy_return_to_the_same_state(package, names, zs):
    th = thermo(package, *names)
    for P in (ATM, 1e6):
        for VF in (0.0, 0.4, 1.0):
            state = th.flash_raw(zs, P=P, VF=VF)
            for name in "HS":
                again = th.flash_raw(zs, P=P, **{name: getattr(state, name)()})
                assert again.T == pytest.approx(state.T, abs=1e-3)
                assert again.VF == pytest.approx(VF, abs=1e-4)
        for T in (290.0, 700.0):
            state = th.flash_raw(zs, T=T, P=P)
            assert th.flash_raw(zs, P=P, H=state.H()).T == pytest.approx(T, abs=1e-5)


def test_a_flash_does_not_depend_on_the_one_before():
    """The density search starts from the last liquid; a vapour in between must not mislead it."""
    th, zs = thermo("PCSAFT", "benzene", "toluene"), [0.015, 0.985]
    first = th.flash_raw(zs, T=365.4, P=2.5e5)
    assert th.flash_raw(zs, T=428.1, P=2.5e5).VF == 1
    again = th.flash_raw(zs, T=365.4, P=2.5e5)
    assert first.VF == again.VF == 0
    assert again.H() == pytest.approx(first.H(), rel=1e-9)


def rows(package, *names, **extra):
    return {frozenset((r["i"], r["j"])): r for r in binary_parameter_table(flowsheet(package, *names, **extra))}


def test_where_the_interaction_parameters_come_from():
    table = rows("PCSAFT", "methanol", "hexane")[frozenset(("methanol", "hexane"))]
    assert (table["source"], table["reference"]) == ("database", "Rehner et al. 2023")
    cpa = rows("CPA", "methanol", "hexane", "water", "methane", "propane")
    assert cpa[frozenset(("methanol", "hexane"))]["value"] == 0.0278
    assert cpa[frozenset(("methanol", "water"))]["reference"].startswith("NIST ThermoML")
    assert rows("CPA", "hexane", "water")[frozenset(("hexane", "water"))]["reference"] == "Henry 25 °C"
    assert cpa[frozenset(("methanol", "propane"))]["source"] == "database"
    assert cpa[frozenset(("methanol", "methane"))]["source"] == "missing"
    assert cpa[frozenset(("methane", "propane"))]["value"] == rows("SRK", "methane", "propane")[frozenset(("methane", "propane"))]["value"]
    own = {"binary_parameters": [{"i": "methanol", "j": "water", "name": "kij", "value": -0.05, "source": "user"}]}
    assert rows("CPA", "methanol", "water", **own)[frozenset(("methanol", "water"))]["value"] == -0.05
    changed, usual = (thermo("CPA", "methanol", "water", **e).flash_raw([0.3, 0.7], P=ATM, VF=0.0).T for e in (own, {}))
    assert changed != pytest.approx(usual, abs=0.1)


def test_components_without_parameters():
    codes = [i.code for i in ReferenceAdapter().validate({**document("PCSAFT", "methane", "helium")})]
    assert "no_saft_parameters" in codes
    assert "no_saft_parameters" not in [i.code for i in ReferenceAdapter().validate(document("CPA", "methane", "helium"))]
    assert "cpa_without_bonding" in [i.code for i in thermo("CPA", "monoethanolamine", "water").issues]
    assert not [i for i in thermo("CPA", "methanol", "water").issues if i.code == "cpa_without_bonding"]


def document(package, *names):
    fs = flowsheet(package, *names)
    return {"name": "t", "components": [{"id": c.id, "name": c.name, "cas": c.cas} for c in fs.components], "thermo": {"package": package},
            "units": [], "streams": []}


def test_diagrams_work_with_both():
    for package in saft.PACKAGES:
        result = diagram(document(package, "ethanol", "water"), {"type": "txy", "i": "ethanol", "j": "water", "pressure": ATM, "points": 11})
        assert result["ok"]
        assert all(math.isfinite(v) for series in result["columns"].values() for v in series["values"] if v is not None)


def test_heat_capacity_of_liquid_water():
    """75.3 J/(mol K) at 25 °C. CPA is known to be some 10 % off here."""
    th = thermo("PCSAFT", "water")
    assert isinstance(th.props.HeatCapacityGases[0], HeatCapacityGas)
    assert th.flash_raw([1.0], T=298.15, P=ATM).Cp() == pytest.approx(75.3, rel=0.15)


@pytest.mark.parametrize("package", sorted(saft.PACKAGES))
def test_pure_energy_flash_at_a_saturation_edge_keeps_that_phase(package):
    """A value a round-off away from a saturated phase must not flip to the other phase."""
    th = thermo(package, "water")
    for VF in (0.0, 1.0):
        state = th.flash_raw([1.0], P=ATM, VF=VF)
        for name in "HS":
            value = getattr(state, name)()
            for nudge in (-1e-12, 1e-12):
                again = th.flash_raw([1.0], P=ATM, **{name: value + nudge * max(1.0, abs(value))})
                assert again.VF == pytest.approx(VF, abs=1e-6)
                assert again.T == pytest.approx(state.T, abs=1e-6)
