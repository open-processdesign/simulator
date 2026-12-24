"""Rate-based column (T379, T380, T381, T384, T385, T387) and the published adiabatic absorber (T382)."""

import math
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine import mass_transfer
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load
from opd_engine.rate_column import film_matrix
from opd_engine.rate_stage import Transfer, solve_rates
from opd_engine.runtime import rate_column, simulate
from opd_engine.stage_column import Specs, StageFeed, solve_stages
from test_rate_column import column as solved_column
from test_stage_column import GAS, OIL
from test_unit_models import BT, FULL, rate_based_column, solved
from test_units_t09 import q, st

ONDA = {"packing_area": q(206, "1/m"), "packing_size": q(0.025, "m"), "voidage": q(0.95, "1")}


def n(x):
    return q(x, "1")


def packed(slices, height=3.0, options=None, feeds=None, comps=BT, package="PR", **specs):
    """Two packed sections of the same height with condenser and reboiler."""
    specs = {"reflux_ratio": n(2), "top_rate": q(50, "mol/s"), "column_diameter": q(2.2, "m"), **ONDA, **specs}
    return rate_based_column({**FULL, "internals": "random", **(options or {})}, comps, feeds, package, number_of_stages=n(2 * slices + 2), feed_stage=n(slices + 2),
                             stage_packing_height=q(height / slices, "m"), **specs)


# ---- the solver alone


def benzene_toluene():
    th = _Thermo(load(packed(5)))
    state = th.flash_raw([0.5, 0.5], T=365, P=1.2e5)
    return th, [StageFeed(10, 100, [0.5, 0.5], state.H(), [0.0, 0.0], 365)], [1.2e5] * 20, Specs(20, "total", True, {"reflux_ratio": 2.0, "top_rate": 50.0})


def same(gas, liquid, heat):
    return lambda j, T_gas, T_liquid, x, y, L, V: Transfer(np.full((len(x), len(x)), gas), np.full((len(x), len(x)), liquid), heat, heat)


def test_fast_transfer_gives_equilibrium_stages():
    case = benzene_toluene()
    ideal, _ = solve_stages(*case)
    found, _ = solve_rates(*case, same(1e8, 1e8, 1e10))
    assert found.distillate == pytest.approx(ideal.distillate, abs=1e-4)
    assert found.T == pytest.approx(ideal.T, abs=1e-3) and found.TV == pytest.approx(found.T, abs=1e-3)


class Air:
    """An ideal dilute system by hand: K given, no heats."""

    def __init__(self, K):
        phase = lambda ln: SimpleNamespace(to=lambda T, P, zs: SimpleNamespace(lnphis=lambda: list(ln), H=lambda: 30.0 * (T - 298.15)))  # noqa: E731
        self.ids = [str(i) for i in range(len(K))]
        self.constants = SimpleNamespace(Tcs=[126.0, 500.0, 900.0][:len(K)], Pcs=[3.4e6, 5e6, 5e6][:len(K)], omegas=[0.04, 0.3, 0.5][:len(K)], Hfgs=[0.0] * len(K))
        self.flasher = SimpleNamespace(liquid=phase(np.log(K)), gas=phase(np.zeros(len(K))))


def test_dilute_absorber_has_the_transfer_units_of_colburn():
    """N_OG = ln[(1 − λ)(y_in/y_out) + λ]/(1 − λ) with 1/N_OG = 1/N_G + λ/N_L (Seader, ch. 6)."""
    m, V, L, slices = 1.4, 10.0, 20.0, 40
    n_gas, n_liquid = 6.0, 12.0
    feeds = [StageFeed(slices, V, [1 - 1e-6, 1e-6, 0], 0.0, [V * (1 - 1e-6), V * 1e-6, 0.0], 298.15, 0.0), StageFeed(1, L, [0, 0, 1], 0.0, [0.0] * 3, 298.15)]
    found, _ = solve_rates(Air([1e6, m, 1e-9]), feeds, [1e5] * slices, Specs(slices, temperatures=[298.15] * slices), same(n_gas * V / slices, n_liquid * L / slices, 1e4), plug=0.5)
    stripping = m * V / L
    units = 1 / (1 / n_gas + stripping / n_liquid)
    ratio = (math.exp(units * (1 - stripping)) - stripping) / (1 - stripping)
    assert 1e-6 * V / found.v[0][1] == pytest.approx(ratio, rel=0.003)


def test_fluxes_follow_the_matrix_of_maxwell_and_stefan():
    """Unequal pairs: the fluxes of a stage against [k](y − y^I) with the inverted matrix of rate_column.py."""
    doc = packed(5, comps=[*BT, {"id": "x", "name": "p-Xylene", "cas": "106-42-3"}], feeds={"in": st(370, 1.2e5, 100, {"benzene": 0.4, "toluene": 0.35, "x": 0.25})})
    th = _Thermo(load(doc))
    z = [0.4, 0.35, 0.25]
    pairs = np.array([[1.0, 300.0, 90.0], [300.0, 1.0, 40.0], [90.0, 40.0, 1.0]])
    case = [StageFeed(4, 100, z, th.flash_raw(z, T=370, P=1.2e5).H(), [0.0] * 3, 370)], [1.2e5] * 8, Specs(8, "total", True, {"reflux_ratio": 2.0, "top_rate": 40.0})
    found, X = solve_rates(th, *case, lambda *a: Transfer(pairs, 1e7 * np.ones((3, 3)), 1e4, 1e4))
    row = X[:8 * 15].reshape(8, 15)[2]
    N, T, x = row[8:11] * 100, row[11], row[12:]
    y = found.v[2] / found.v[2].sum()
    y_i = x * np.exp(np.array(th.flasher.liquid.to(T=T, P=1.2e5, zs=list(x)).lnphis()))
    for _ in range(50):
        gas = np.array(th.flasher.gas.to(T=T, P=1.2e5, zs=list(y_i / y_i.sum())).lnphis())
        y_i = x * np.exp(np.array(th.flasher.liquid.to(T=T, P=1.2e5, zs=list(x)).lnphis()) - gas)
    assert y_i.sum() == pytest.approx(1, abs=1e-6)
    mean = 0.5 * (y + y_i)
    assert (film_matrix(mean, pairs) @ (y - y_i)[:2] + mean[:2] * N.sum()) == pytest.approx(N[:2], rel=1e-4)


# ---- correlations


def test_structured_packing_against_a_published_calculation():
    """Sulzer DX, Braz. J. Chem. Eng. (SciELO, HETP evaluation of structured packing), tables 1, 10 to 17: Bravo, Rocha and Fair (1985)
    and the wetted area of Rocha, Bravo and Fair. That paper puts the equivalent diameter in place of the side in k_L."""
    section = math.pi / 4 * 0.04**2
    side, equivalent = math.hypot(3.2e-3, 2.9e-3), 3.39e-3
    for liquid, vapor, rho_l, mu_l, d_l, rho_v, mu_v, d_v, k_l, k_v, wetted in (
            (3.83e-4, 4.61e-4, 619, 2.24e-4, 6.30e-9, 3.27, 7.6e-6, 4.20e-6, 1.97e-4, 2.61e-3, 616),
            (2.44e-3, 1.67e-3, 620, 2.29e-4, 7.04e-9, 3.35, 7.7e-6, 4.28e-6, 3.85e-4, 7.54e-3, 472)):
        found = mass_transfer.structured(liquid / section, vapor / section, rho_l, mu_l, d_l, rho_v, mu_v, d_v, 2.9e-3, 6.4e-3, math.radians(60), 0.937, 900)
        assert found[0] == pytest.approx(wetted, rel=0.01)
        assert found[1] * math.sqrt(side / equivalent) == pytest.approx(k_l, rel=0.03)
        assert found[2] == pytest.approx(k_v, rel=0.04)


def test_sieve_tray_transfer_units_by_hand():
    """Treybal, illustration 9.11: 0.776 + 4.57·0.06 − 0.238·1.046·√1.253 + 104.6 q/z over √0.930, q/z from the average width."""
    q_z = 4.36e-4 / 0.647
    held = 6.10e-3 + 0.725 * 0.06 - 0.238 * 0.06 * 1.046 * math.sqrt(1.253) + 1.225 * q_z
    seconds = held * 0.647 * 0.542 / 4.36e-4
    gas, liquid = mass_transfer.sieve_tray(1.046, 4.36e-4, 0.647, 0.542, 0.06, 1.253, 0.930 * 1.253 * 1e-5, 1e-5, 2.065e-9)
    assert (held, seconds) == pytest.approx((0.0337, 27.1), rel=0.01)
    assert gas == pytest.approx((0.776 + 0.2742 - 0.2787 + 0.0705) / math.sqrt(0.930), rel=1e-3)
    assert liquid == pytest.approx(40000 * math.sqrt(2.065e-9) * (0.213 * 1.171 + 0.15) * seconds, rel=1e-3)


def test_conductances_of_a_slice_and_a_tray_by_hand():
    from opd_engine.hydraulics import phase_row
    from opd_engine.unit_models.rate_columns import transfer_model

    fs = load(packed(5))
    th = _Thermo(fs)
    x, y, L, V, D = [0.4, 0.6], [0.6, 0.4], 100.0, 120.0, 2.0
    r = phase_row(fs, th, 370.0, 1.2e5, x, y, L, V)
    benzene, toluene = 0.078112, 0.092138
    d_v = 1e-4 * 0.00143 * 370**1.75 / (1.2 * math.sqrt(2 / (1 / 78.112 + 1 / 92.138)) * (90.96 ** (1 / 3) + 111.48 ** (1 / 3)) ** 2)  # Fuller; Σv from the atoms
    d_l = (mass_transfer.liquid_diffusion(370, r["mu_l"], toluene, 1, th.constants.Vcs[0]) ** 0.6 * mass_transfer.liquid_diffusion(370, r["mu_l"], benzene, 1, th.constants.Vcs[1]) ** 0.4)
    c_v, c_l = r["rho_v"] / (0.6 * benzene + 0.4 * toluene), r["rho_l"] / (0.4 * benzene + 0.6 * toluene)
    cp_v, cp_l = (float(phase.to(T=370, P=1.2e5, zs=z).Cp()) for phase, z in ((th.flasher.gas, y), (th.flasher.liquid, x)))
    k_v = th.props.ThermalConductivityGasMixture.mixture_property(370, 1.2e5, y, [0.6 * benzene / (0.6 * benzene + 0.4 * toluene), 0.4 * toluene / (0.6 * benzene + 0.4 * toluene)])
    k_l = th.props.ThermalConductivityLiquidMixture.mixture_property(370, 1.2e5, x, [0.4 * benzene / (0.4 * benzene + 0.6 * toluene), 0.6 * toluene / (0.4 * benzene + 0.6 * toluene)])
    lewis_v, lewis_l = k_v / (c_v * cp_v * d_v), k_l / (c_l * cp_l * d_l)
    base = {"column_diameter": D, "downcomer_area_fraction": 0.12, "weir_height": 0.05, "packing_area": 206, "packing_size": 0.025, "critical_tension": 0.061, "stage_packing_height": 0.2}
    found = transfer_model(fs, th, {**base, "internals": "random"}, [1.2e5])(0, 370, 370, np.array(x), np.array(y), L, V)
    wetted, k_liquid, k_gas = mass_transfer.onda(r["liquid"] / math.pi, r["vapor"] / math.pi, r["rho_l"], r["mu_l"], r["sigma"], d_l, r["rho_v"], r["mu_v"], d_v, 206, 0.025, 0.061)
    surface = wetted * math.pi * 0.2  # section of 2 m: π m²
    assert (found.gas[0, 1], found.liquid[1, 0]) == pytest.approx((k_gas * c_v * surface, k_liquid * c_l * surface), rel=0.002)
    assert (found.heat_gas, found.heat_liquid) == pytest.approx((k_gas * c_v * surface * cp_v * lewis_v ** (2 / 3), k_liquid * c_l * surface * cp_l * lewis_l**0.5), rel=0.003)
    tray = transfer_model(fs, th, {**base, "internals": "trays"}, [1.2e5])(0, 370, 370, np.array(x), np.array(y), L, V)
    chord = 2.0 * 0.7663  # weir of a downcomer with 12 % of the section
    path = math.sqrt(4 - chord**2)
    n_v, n_l = mass_transfer.sieve_tray(r["vapor"] / r["rho_v"] / (0.76 * math.pi), r["liquid"] / r["rho_l"], 0.76 * math.pi / path, path, 0.05, r["rho_v"], r["mu_v"], d_v, d_l)
    assert (tray.gas[0, 1], tray.liquid[0, 1]) == pytest.approx((V * (math.exp(n_v) - 1), L * n_l), rel=0.005)
    assert (tray.heat_gas, tray.heat_liquid) == pytest.approx((V * cp_v * (math.exp(n_v * lewis_v ** (2 / 3)) - 1), L * cp_l * n_l * lewis_l**0.5), rel=0.005)


# ---- the unit


@pytest.mark.parametrize("z, reflux, rate", [({"benzene": 0.5, "toluene": 0.5}, 2.0, 50.0), ({"benzene": 0.4, "toluene": 0.35, "p-xylene": 0.25}, 3.0, 40.0)])
def test_packed_column_against_the_older_rate_based_tool(z, reflux, rate):
    """The same coefficients in another scheme: that tool has one temperature and an ideal liquid film."""
    doc = solved_column(z, "PR", 20, 10, reflux, rate, {"temperature": q(350, "K")})
    old = rate_column(doc, {"unit": "T-1", "specific_area": 206.0, "voidage": 0.95, "c1": 0.05, "c2": 1.0, "c3": 3.0, "packing_size": 0.025, "critical_tension": 0.061,
                            "height_above": 3.0, "height_below": 3.0, "diameter": 2.2, "segments": 40})
    assert old["ok"], old["issues"]
    comps = [{k: c[k] for k in ("id", "name", "cas")} for c in doc["components"]]
    values, states, _ = solved(packed(20, comps=comps, feeds={"in": st(350, 101325, 100, z)}, reflux_ratio=n(reflux), top_rate=q(rate, "mol/s")))
    for port, name in (("top", "distillate"), ("bottom", "bottoms")):
        assert list(states[port]["mole_fractions"].values()) == pytest.approx(old["compositions"][name]["rate_based"], abs=0.004)
    assert values["reboiler_duty"] == pytest.approx(old["values"]["reboiler_duty"]["value"], rel=0.005)


def test_error_falls_with_the_square_of_the_slice():
    top = [solved(packed(k))[1]["top"]["mole_fractions"]["benzene"] for k in (5, 10, 20)]
    assert (top[0] - top[1]) / (top[1] - top[2]) == pytest.approx(4, abs=0.8)


def acetone(trays=8, options=None, water=100.0, **specs):
    return rate_based_column(options or {}, GAS, {"in": st(298, 1.1e5, 50, {"n2": 0.95, "ac": 0.05}), "in2": st(298, 1.1e5, water, {"w": 1})}, "IDEAL",
                             number_of_stages=n(trays), feed_stage=n(trays), feed_stage_in2=n(1), column_diameter=q(1.2, "m"), **specs)


def test_absorber_warms_the_liquid_and_evaporates_water():
    values, states, result = solved(acetone())
    series = result["document"]["results"]["profiles"]["U"]["series"]
    assert max(series["temperature"]["values"]) > 298.5  # heat of absorption
    assert states["top"]["mole_fractions"]["w"] > 0.02  # the dry gas takes up water
    assert abs(values["duty"]) < 1
    inlet, outlet = 50 * 0.05, states["top"]["molar_flow"]["value"] * states["top"]["mole_fractions"]["ac"]
    assert 0 < outlet < 0.3 * inlet


def test_air_and_water_meet_at_the_wet_bulb_temperature():
    """Much water at the wet-bulb temperature of dry air neither warms nor cools; reference: the psychrometric equation of cooling_tower.py."""
    from scipy.optimize import brentq

    from opd_engine.cooling_tower import humidity_from_wet_bulb

    comps = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "o2", "name": "Oxygen", "cas": "7782-44-7"}, GAS[2]]

    def warming(T):
        doc = rate_based_column({}, comps, {"in": st(313.15, 101325, 40, {"n2": 0.79, "o2": 0.21}), "in2": st(T, 101325, 200, {"w": 1})}, "IDEAL",
                                number_of_stages=n(1), feed_stage=n(1), feed_stage_in2=n(1), column_diameter=q(1.2, "m"))
        return solved(doc)[1]["bottom"]["temperature"]["value"] - T

    wet = brentq(lambda T: humidity_from_wet_bulb(313.15, T, 101325), 275, 313)
    assert brentq(warming, wet - 5, wet + 5, xtol=0.05) == pytest.approx(wet, abs=1.0)


def test_three_feeds_and_their_heat():
    feeds = {"in": st(365, 1.2e5, 50, {"benzene": 0.5, "toluene": 0.5}), "in2": st(380, 1.1e5, 30, {"benzene": 0.7, "toluene": 0.3}), "in3": st(330, 1.3e5, 20, {"benzene": 0.2, "toluene": 0.8})}
    values, states, _ = solved(packed(8, feeds=feeds, feed_stage_in2=n(6), feed_stage_in3=n(14)))
    benzene = sum(s["molar_flow"]["value"] * s["mole_fractions"]["benzene"] for s in states.values())
    assert benzene == pytest.approx(25 + 21 + 4, rel=1e-6)


def test_reboiled_absorber_keeps_its_heavy_solvent():
    """The oil is a liquid above its own critical pressure: it must enter as a liquid."""
    feeds = {"in": st(313.7, 2.76e6, 100, {"c1": 0.2, "c2": 0.5, "c3": 0.3}), "in2": st(305.4, 2.76e6, 60, {"c12": 1})}
    values, states, _ = solved(rate_based_column({"reboiler": "kettle"}, OIL, feeds, "PR", number_of_stages=n(13), feed_stage=n(6), feed_stage_in2=n(1),
                                                 column_diameter=q(0.9, "m"), bottom_rate=q(100, "mol/s")))
    assert states["top"]["mole_fractions"]["c12"] < 1e-3


def test_surface_of_a_sheet_packing_sets_the_wetted_area():
    """The equation for sheets replaces the one for gauze; a wetted share given by the user wins over both."""
    left = {}
    shape = {"stage_packing_height": q(0.2, "m"), "packing_area": q(250, "1/m"), "voidage": n(0.988), "corrugation_height": q(0.0113, "m"),
             "corrugation_base": q(0.0226, "m")}
    for surface, given in (("gauze", {}), ("steel", {}), ("plastic", {}), ("plastic", {"wetted_share": n(0.9)}), ("steel", {"wetted_share": n(0.9)})):
        _, states, _ = solved(acetone(options={"internals": "structured", "packing_surface": surface}, **shape, **given))
        left[surface, bool(given)] = states["top"]["mole_fractions"]["ac"]
    assert left["steel", False] < left["plastic", False]  # more area, less acetone in the gas
    assert left["steel", False] != pytest.approx(left["gauze", False], rel=1e-3)
    assert left["steel", True] == pytest.approx(left["plastic", True], rel=1e-6)


def test_missing_values_are_named():
    for options, missing in (({"internals": "random"}, "stage_packing_height"), ({"internals": "structured"}, "corrugation_height"),
                             ({"internals": "random", "pressure_profile": "calculated"}, "packing_c1")):
        issues = simulate(acetone(options=options))["issues"]
        assert missing in {i["params"].get("spec") for i in issues if i["code"] == "missing_spec"}, issues


# ---- the adiabatic absorber of Treybal, for the equilibrium stages of T382


def test_adiabatic_absorber_of_treybal():
    """Illustration 8.4 (as in the FOSSEE notebook): 1 kmol of 75 % methane and 25 % pentane at 27 °C against 2 kmol of oil at 35 °C,
    four ideal trays, calculated there from the bottom up. The notebook writes 117.53 for the heat capacity of liquid pentane; only
    177.53 kJ/(kmol·K) (2.46 kJ/(kg·K), the usual value) gives the 42.3 °C of the book from its own heat balance."""
    P = 2 * 101325.0
    table = np.array([(20, 0.575), (25, 0.69), (30, 0.81), (35, 0.95), (40, 1.10), (43, 1.25)])
    fit = np.polyfit(1 / (table[:, 0] + 273.15), np.log(table[:, 1]), 2)
    gas_cp, liquid_cp, latent = (35.59, 119.75, 119.75), (376.8, 177.53, 376.8), (0.0, 27820.0, 27820.0)

    class Phase:
        def __init__(self, liquid):
            self.liquid = liquid

        def to(self, T, P, zs):
            ln = [math.log(1e4), float(np.polyval(fit, 1 / T)), math.log(1e-8)] if self.liquid else [0.0] * 3
            H = sum(z * (c * (T - 273.15) + (0 if self.liquid else r)) for z, c, r in zip(zs, liquid_cp if self.liquid else gas_cp, latent))
            return SimpleNamespace(lnphis=lambda: ln, H=lambda: H)

    th = Air([1.0, 1.0, 1.0])
    th.flasher = SimpleNamespace(liquid=Phase(True), gas=Phase(False))
    gas = [0.75, 0.25, 0.0]
    feeds = [StageFeed(4, 1.0, gas, Phase(False).to(300.15, P, gas).H(), gas, 300.15), StageFeed(1, 2.0, [0, 0, 1.0], 376.8 * 35, [0.0] * 3, 308.15)]
    found, _ = solve_stages(th, feeds, [P] * 4, Specs(4))
    y = found.v[:, 1] / found.v.sum(axis=1)
    x = found.l[:, 1] / found.l.sum(axis=1)
    assert found.T - 273.15 == pytest.approx([35.5, 36.8, 39.0, 42.3], abs=0.3)
    assert y == pytest.approx([0.00450, 0.01875, 0.0568, 0.1320], abs=0.0015)
    assert x == pytest.approx([0.00463, 0.0184, 0.0521, 0.1091], abs=0.002)


def test_heat_and_mass_balances_close_for_stripping_with_steam():
    comps = [{"id": "ac", "name": "Acetone", "cas": "67-64-1"}, GAS[2]]
    doc = rate_based_column({}, comps, {"in": st(400, 1.1e5, 20, {"w": 1}), "in2": st(350, 1.1e5, 100, {"ac": 0.02, "w": 0.98})}, "UNIFAC",
                            number_of_stages=n(8), feed_stage=n(8), feed_stage_in2=n(1), column_diameter=q(0.8, "m"))
    values, states, _ = solved(doc)
    assert states["bottom"]["mole_fractions"]["ac"] < 0.002
    assert abs(values["duty"]) < 1

