"""Given K-values (T339–T341), Grayson–Streed (T332) and enthalpy from another method (T343)."""

import copy
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.k_models import KCurve
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import KValue, load
from test_reference_adapter import ENGINE, FLASH_DRUM

P0 = 101325.0
BENZENE, TOLUENE, HEXANE = ("benzene", "71-43-2"), ("toluene", "108-88-3"), ("hexane", "110-54-3")
HYDROGEN, METHANE, NITROGEN = ("hydrogen", "1333-74-0"), ("methane", "74-82-8"), ("nitrogen", "7727-37-9")


def thermo_of(package, *components, **options):
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": package, **options},
                         "components": [{"id": i, "name": i, "cas": cas} for i, cas in components]}))


@pytest.fixture(scope="module")
def raoult():
    return thermo_of("IDEAL", BENZENE, TOLUENE)


def table(raoult, step):
    return [{"component": c, "pressure": P0, "points": [{"temperature": float(T), "k": raoult.props.VaporPressures[k](T) / P0} for T in range(330, 411, step)]}
            for k, c in enumerate(("benzene", "toluene"))]


def test_a_table_of_raoult_gives_raoult_back(raoult):
    ours = thermo_of("KVALUE", BENZENE, TOLUENE, k_values=table(raoult, 5))
    for P in (P0, 0.7 * P0):  # the second needs K ∝ 1/P
        a, b = (th.flash_raw([0.5, 0.5], P=P, VF=0.4) for th in (raoult, ours))
        assert b.T == pytest.approx(a.T, abs=0.01)
        assert b.gas.zs == pytest.approx(a.gas.zs, abs=1e-4)
        assert b.H() == pytest.approx(a.H(), abs=3.0)
        assert ours.flash_raw([0.5, 0.5], P=P, H=b.H()).VF == pytest.approx(0.4, abs=1e-6)


def test_a_component_without_an_entry_follows_raoult(raoult):
    mixed = thermo_of("KVALUE", BENZENE, TOLUENE, k_values=table(raoult, 5)[:1])
    state = mixed.flash_raw([0.5, 0.5], P=P0, VF=0.4)
    assert state.gas.zs[1] / state.liquid0.zs[1] == pytest.approx(raoult.props.VaporPressures[1](state.T) / P0, rel=1e-6)


def test_equation_and_table_forms():
    equation = KCurve(KValue(component="a", pressure=P0, coefficients=[12.0, -4000.0, 0.1, 1e-3, -1e-6], t_min=300.0, t_max=400.0))
    assert equation.ln_k(350.0) == pytest.approx(12 - 4000 / 350 + 0.1 * math.log(350) + 0.35 - 1e-6 * 350**2)
    assert equation.covers(300.0) and not equation.covers(299.0) and not equation.covers(401.0)
    exact = lambda T: math.exp(10 - 3500 / T)  # noqa: E731 — straight over 1/T, so a table must return it everywhere
    curve = KCurve(KValue(component="a", pressure=P0, points=[{"temperature": T, "k": exact(T)} for T in (400.0, 300.0, 350.0, 330.0)]))
    for T in (280.0, 300.0, 315.0, 330.0, 349.0, 380.0, 420.0):
        assert curve.ln_k(T) == pytest.approx(math.log(exact(T)), abs=1e-12)
    assert not curve.covers(280.0)


@pytest.mark.parametrize("entry", [{"coefficients": [1.0], "points": [{"temperature": 300.0, "k": 1.0}, {"temperature": 310.0, "k": 2.0}]}, {},
                                   {"points": [{"temperature": 300.0, "k": 1.0}, {"temperature": 300.0, "k": 2.0}]},
                                   {"coefficients": [1.0], "t_min": 400.0, "t_max": 300.0}])
def test_ambiguous_entries_are_refused(entry):
    with pytest.raises(ValueError):
        KValue(component="a", pressure=P0, **entry)


def test_flowsheet_warns_outside_the_data_and_for_unknown_components():
    case = copy.deepcopy(FLASH_DRUM)
    first = case["components"][0]["id"]
    case["thermo"] = {"package": "KVALUE", "k_values": [{"component": first, "pressure": P0, "coefficients": [10.0, -3500.0], "t_min": 200.0, "t_max": 210.0}]}
    result = ENGINE.simulate(case)
    assert result.converged and {"k_value_range", "k_value_missing"} <= {i.code for i in result.issues}
    case["thermo"]["k_values"][0]["component"] = "nobody"
    assert "unknown_component" in {i.code for i in ENGINE.simulate(case).issues}


def test_enthalpy_of_another_method_leaves_the_equilibrium():
    plain, split, caloric = thermo_of("NRTL", BENZENE, TOLUENE), thermo_of("NRTL", BENZENE, TOLUENE, enthalpy="SRK"), thermo_of("SRK", BENZENE, TOLUENE)
    a, b = (th.flash_raw([0.5, 0.5], P=P0, VF=0.4) for th in (plain, split))
    assert b.T == pytest.approx(a.T, abs=1e-6) and b.gas.zs == pytest.approx(a.gas.zs, abs=1e-8)
    assert b.gas.H() == pytest.approx(caloric.flasher.gas.to(T=b.T, P=P0, zs=b.gas.zs).H())
    assert b.liquid0.H() == pytest.approx(caloric.flasher.liquid.to(T=b.T, P=P0, zs=b.liquid0.zs).H())
    assert split.flash_raw([0.5, 0.5], P=P0, H=b.H()).T == pytest.approx(b.T, abs=1e-6)


def test_same_method_twice_changes_nothing():
    """PR with the enthalpy of PR through the split phase is PR."""
    own = thermo_of("PR", BENZENE, HEXANE)
    split = own._split("PR", *map(lambda p: (lambda T, P, zs: p.to(T=T, P=P, zs=zs).lnphis()), (own.flasher.gas, own.flasher.liquid)), one_equation=True)
    for mine, theirs in zip(split, (own.flasher.gas, own.flasher.liquid)):
        mine, theirs = (p.to(T=360.0, P=2e5, zs=[0.3, 0.7]) for p in (mine, theirs))
        assert (mine.G(), mine.H_dep(), mine.S_dep()) == pytest.approx((theirs.G(), theirs.H_dep(), theirs.S_dep()), rel=1e-8)
        assert mine.dlnphis_dT() == pytest.approx(theirs.dlnphis_dT(), rel=1e-5)
        assert mine.dlnphis_dP() == pytest.approx(theirs.dlnphis_dP(), rel=1e-5)


def test_pure_component_boils_at_the_equilibrium_model():
    th = thermo_of("PR", BENZENE, TOLUENE, enthalpy="SRK")
    state = th.flash_raw([1.0, 0.0], P=2e5, VF=0.5)
    assert state.T == pytest.approx(thermo_of("PR", BENZENE, TOLUENE).flash_raw([1.0, 0.0], P=2e5, VF=0.5).T, abs=1e-3)
    assert th.flash_raw([1.0, 0.0], P=2e5, H=state.H()).VF == pytest.approx(0.5, abs=1e-6)


def test_grayson_streed_hydrogen_separator():
    """Against Peng–Robinson in the high-pressure separator of a hydrotreater: K of hydrogen and hexane within 20 %."""
    ks = {}
    for package in ("GRAYSON", "PR"):
        state = thermo_of(package, HYDROGEN, METHANE, HEXANE, TOLUENE).flash_raw([0.5, 0.2, 0.1, 0.2], T=310.0, P=3e6)
        ks[package] = [y / x for y, x in zip(state.gas.zs, state.liquid0.zs)]
    assert ks["GRAYSON"][0] == pytest.approx(ks["PR"][0], rel=0.2)
    assert ks["GRAYSON"][2] == pytest.approx(ks["PR"][2], rel=0.2)


def test_grayson_streed_is_steady_at_the_critical_temperature():
    """`thermo` 0.6.1 jumps by 10^(0.96 ω) here."""
    th = thermo_of("GRAYSON", BENZENE, TOLUENE)
    Tc = th.constants.Tcs[0]
    low, high = (th.flasher.liquid.to(T=Tc + d, P=4e6, zs=[0.5, 0.5]).lnphis()[0] for d in (-1e-3, 1e-3))
    assert high - low == pytest.approx(0, abs=0.03)


def test_grayson_streed_refuses_what_it_has_no_constants_for():
    with pytest.raises(ValueError, match="nitrogen"):
        thermo_of("GRAYSON", NITROGEN, TOLUENE)
