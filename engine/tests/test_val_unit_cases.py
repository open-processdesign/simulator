"""Units and small tools where the validation plan had an open case (T1346): sensitivities, limits, chains of units and own integrations.

What is compared: closed forms, an integration written here, or the same duty reached another way through other units. Nothing here repeats
a number of the engine as its own reference. Heats of reaction come from the NIST-JANAF tables of `test_val_reactors.py`.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from opd_engine.diffusion_data import diffusion_data  # noqa: E402
from opd_engine.mass_transfer_correlations import evaluate  # noqa: E402
from opd_engine.runtime import batch, diagram, networks, simulate  # noqa: E402
from reference_fluids import component  # noqa: E402
from test_adsorption import hot, solved as adsorption_solved, swing  # noqa: E402
from test_batch import column, document as batch_document, ok as batch_ok, reactor  # noqa: E402
from test_diffusion import DOC, ok  # noqa: E402
from test_equilibrium_reactor import WGS, WGS_RXN  # noqa: E402
from test_kinetic_reactors import HDA, ISOM, conversion, q, reactor_doc, solve  # noqa: E402
from test_membranes import module as membrane, osmosis, solved as membrane_solved  # noqa: E402
from test_networks import water  # noqa: E402, F401 - a fixture
from test_rate_laws import P, REVERSIBLE, T, V0, run as react  # noqa: E402
from test_splitter_yield import crack, ethane_yields  # noqa: E402
from test_val_columns import older, pumparound, solved  # noqa: E402
from test_val_hydraulics import AIR, AIR_Y, run  # noqa: E402
from test_val_phases import thermo  # noqa: E402
from test_val_reactors import enthalpy, total  # noqa: E402
from test_stage_column import FULL, n, stage_column  # noqa: E402
from test_units_t09 import BT, st  # noqa: E402

R, ATM = 8.314462618, 101325.0


def value(result, name):
    return result["values"][name]["value"]


# ------------------------------------------------------------------ diffusion and films


def test_gas_diffusion_grows_as_the_gas_thins():
    """T576. D P is constant, so a thousandth of the pressure gives a thousand times D; above 10 bar the tool says that the equation ends."""
    dense, thin = (ok(a="n2", b="co2", temperature=400.0, pressure=p) for p in (1e6, 1e3))
    assert value(thin, "gas_chapman_enskog") == pytest.approx(1000 * value(dense, "gas_chapman_enskog"), rel=1e-12)
    codes = [{i["code"] for i in ok(a="n2", b="co2", temperature=400.0, pressure=p)["issues"]} for p in (1.0e6, 1.01e6)]
    assert "diffusion_high_pressure" not in codes[0] and "diffusion_high_pressure" in codes[1]


def liquid(temperature=310.0, pressure=ATM, fraction=0.3, a="ethanol", b="water"):
    return ok(a=a, b=b, temperature=temperature, pressure=pressure, fraction_a=fraction)


def test_wilke_chang_follows_temperature_over_viscosity():
    """T577. D μ / T of one solvent is constant, whatever temperature, pressure and composition; the solutes differ by their volumes alone."""
    groups = [value(r, "liquid_a_in_b") * value(r, "viscosity_b") / t for t, p in ((280.0, ATM), (310.0, 1e3), (340.0, 9e5)) for r in [liquid(t, p)]]
    assert groups == pytest.approx([groups[0]] * 3, rel=1e-9)
    assert value(liquid(fraction=0.1), "liquid_a_in_b") == value(liquid(fraction=0.9), "liquid_a_in_b")


def test_slope_of_vignes_is_the_ratio_of_the_dilute_values():
    """T578. d ln D / dx = ln(D_BA/D_AB) at every composition, and the pressure enters through the viscosities only."""
    r, h = liquid(), 1e-4
    slope = (math.log(value(liquid(fraction=.3 + h), "liquid_vignes")) - math.log(value(liquid(fraction=.3 - h), "liquid_vignes"))) / (2 * h)
    assert slope == pytest.approx(math.log(value(r, "liquid_b_in_a") / value(r, "liquid_a_in_b")), rel=1e-6)
    for pressure in (1e3, 9e5):
        r = liquid(pressure=pressure)
        assert value(r, "liquid_vignes") == pytest.approx(value(r, "liquid_a_in_b") ** .7 * value(r, "liquid_b_in_a") ** .3, rel=1e-12)


@pytest.mark.parametrize("cas, limit", [("67-56-1", .35), ("67-64-1", .10)])
def test_dilute_methanol_and_acetone_in_water_against_measurements(cas, limit):
    """T577, T578. Below 1 % in water, 25 to 90 °C (sources in `diffusion_data`). The other end is a known difference: water as the solute
    comes out up to 2.6 times too fast in methanol, because its molecules travel in groups; Wilke and Chang's equation does not know that."""
    rows = [r for r in diffusion_data({"a": cas, "b": "7732-18-5"})["records"] if r["concentration"]["mole_fraction"] <= .01]
    assert len(rows) >= 6
    for row in rows:
        assert row["comparisons"]["liquid_vignes"]["coefficient_m2_s"] == pytest.approx(row["coefficient_m2_s"], rel=limit)


@pytest.mark.parametrize("name, re, power, third", [("ranz_marshall", 50, .5, 2.0), ("frossling", 50, .5, 2.0), ("wakao_funazkri", 500, .6, 2.0),
                                                   ("flat_plate_laminar", 1e4, .5, 0.0), ("flat_plate_turbulent", 1e6, .8, 0.0), ("tube_turbulent", 5e4, .8, 0.0)])
def test_powers_of_the_film_correlations(name, re, power, third):
    """T579. Sh less its value without flow goes with a power of Re, and with Sc^(1/3) (tubes 0.4), whatever the size: k = Sh D / L."""
    def sh(re, sc, length=0.01):
        r = evaluate(dict(correlation=name, Re=re, Sc=sc, length=length, diffusivity=1e-9))
        assert r["ok"] and r["k"] * length / 1e-9 == pytest.approx(r["Sh"], rel=1e-12)
        return r["Sh"] - third

    assert math.log(sh(1.1 * re, 1.0) / sh(re, 1.0)) / math.log(1.1) == pytest.approx(power, rel=1e-9)
    assert math.log(sh(re, 2.0) / sh(re, 1.0)) / math.log(2) == pytest.approx(0.4 if name.startswith("tube") else 1 / 3, rel=1e-9)
    assert sh(re, 1.0, length=0.002) == pytest.approx(sh(re, 1.0), rel=1e-12)


# ------------------------------------------------------------------ diagrams


def test_diagram_over_temperature_until_a_component_is_gone():
    """T636. P-x-y at rising temperature: pressures rise, the lens gets thinner in y/x, and its ends are the pure liquids."""
    document = {"components": [{"id": k, "name": k, "cas": c} for k, c in (("benzene", "71-43-2"), ("toluene", "108-88-3"))], "thermo": {"package": "IDEAL"}}
    pure = [thermo("IDEAL", k) for k in ("benzene", "toluene")]
    volatility = []
    for t in (320.0, 360.0, 400.0):
        c = {k: v["values"] for k, v in diagram(document, {"type": "pxy", "i": "benzene", "j": "toluene", "temperature": t})["columns"].items()}
        ends = [th.flash_raw([1.0], T=t, VF=0.0).P for th in pure]
        assert (c["x"][0], c["x"][-1]) == (0, 1) and (c["y"][0], c["y"][-1]) == pytest.approx((0, 1), abs=1e-9)
        assert (c["bubble"][0], c["bubble"][-1]) == pytest.approx((ends[1], ends[0]), rel=2e-3)
        volatility.append(ends[0] / ends[1])
        middle = len(c["x"]) // 2
        assert c["y"][middle] / c["x"][middle] * (1 - c["x"][middle]) / (1 - c["y"][middle]) == pytest.approx(volatility[-1], rel=5e-3)
    assert volatility == sorted(volatility, reverse=True)


# ------------------------------------------------------------------ columns


def test_a_partial_condenser_without_reflux_and_a_draw_beyond_the_feed():
    """T681. Without reflux nothing separates above the feed; more vapour than there is feed is refused."""
    options, size = {**FULL, "condenser": "partial"}, dict(number_of_stages=n(12), feed_stage=n(6))
    purity = [solved(stage_column(options, **size, reflux_ratio=n(r), top_rate=q(50, "mol/s")))[1]["top"]["mole_fractions"]["benzene"] for r in (0.05, 1.0, 4.0)]
    assert purity == sorted(purity) and purity[2] - purity[0] > 0.1
    refused = simulate(stage_column(options, **size, reflux_ratio=n(2), top_rate=q(120, "mol/s")))
    assert not refused["converged"] and "stage_column_rate" in {i["code"] for i in refused["issues"]}


def test_a_small_pumparound_is_none():
    """T684. The column without a pumparound is the limit of a vanishing one."""
    from test_val_columns import bubble_point_column

    plain, tiny = older(bubble_point_column()), pumparound(1e-3, 1.0)
    for name in ("condenser_duty", "reboiler_duty"):
        assert tiny["units"]["T-1"][name]["value"] == pytest.approx(plain["units"]["T-1"][name]["value"], rel=1e-4)
    assert tiny["streams"]["S2"]["mole_fractions"]["benzene"] == pytest.approx(plain["streams"]["S2"]["mole_fractions"]["benzene"], abs=1e-4)


# ------------------------------------------------------------------ reactors


def test_given_conversion_over_temperature_and_pressure():
    """T734. The outlet does not change; the duty does by Kirchhoff's law with the heat capacities of the JANAF tables, and not with the pressure."""
    duty = {}
    for t, p in ((600.0, 1e5), (1000.0, 1e5), (1000.0, 1e6)):
        r = solve(reactor_doc("conversion_reactor", {"temperature": q(t, "K")}, [{**WGS_RXN, "key": "co", "conversion": .8}], comps=WGS, z={"co": .5, "h2o": .5}, T=t, P=p, F=2.0))
        assert r["streams"]["S2"]["mole_fractions"]["co2"] == pytest.approx(.4, abs=1e-12)
        duty[t, p] = r["units"]["R-1"]["duty"]["value"]
        assert duty[t, p] == pytest.approx(.8 * (total({"co2": 1, "h2": 1}, t) - total({"co": 1, "h2o": 1}, t)), rel=0.01)
    assert duty[1000.0, 1e6] == pytest.approx(duty[1000.0, 1e5], rel=1e-9)


def test_given_yields_over_temperature():
    """T735. Same product at 900 and 1100 K; the heat between the two is the heat capacity of the outlet."""
    out = {}
    for t in (900.0, 1100.0):
        r = crack(ethane_yields(.6), temperature=q(t, "K"), pressure=q(1.5e5, "Pa"))
        assert r["converged"], r["issues"]
        out[t] = r["document"]["results"]
    assert out[900.0]["streams"]["S_out"]["mole_fractions"] == pytest.approx(out[1100.0]["streams"]["S_out"]["mole_fractions"], abs=1e-12)
    more = out[1100.0]["units"]["U"]["duty"]["value"] - out[900.0]["units"]["U"]["duty"]["value"]
    assert more == pytest.approx(out[1100.0]["streams"]["S_out"]["enthalpy_flow"]["value"] - out[900.0]["streams"]["S_out"]["enthalpy_flow"]["value"], rel=1e-9)
    assert more > 0


@pytest.mark.parametrize("t", [350.0, 400.0, 450.0])
def test_stirred_tank_over_temperature(t):
    """T736. X = kτ/(1 + kτ) with k = k₀ exp(−E/RT) and the gas volume at that temperature."""
    law = {**ISOM, "k0": 5e8, "Ea": 7e4}
    x = conversion(solve(reactor_doc("cstr", {"volume": q(.05, "m3"), "temperature": q(t, "K")}, [law], T=t)))
    damkohler = 5e8 * math.exp(-7e4 / (R * t)) * .05 / (R * t / 2e5)
    assert x == pytest.approx(damkohler / (1 + damkohler), rel=1e-6)


def chain(tanks, volume=.05):
    units = [{"id": f"R{k}", "type": "cstr", "specs": {"volume": q(volume / tanks, "m3"), "temperature": q(T, "K")}, "options": {"phase": "gas", "reactions": [ISOM]}} for k in range(tanks)]
    doc = reactor_doc("cstr", {}, [ISOM])
    ids = ["FEED", *(u["id"] for u in units), "P"]
    doc["units"] = [doc["units"][0], *units, doc["units"][2]]
    doc["streams"] = [{"id": f"L{k}", "from": {"unit": a, "port": "out"}, "to": {"unit": b, "port": "in"}} for k, (a, b) in enumerate(zip(ids, ids[1:]))]
    doc["streams"][0]["state"] = reactor_doc("cstr", {}, [ISOM])["streams"][0]["state"]
    return solve(doc)["streams"][f"L{tanks}"]["mole_fractions"]["ibutane"]


def test_stirred_tanks_in_series_approach_plug_flow():
    """T736. 1 − X = (1 + kτ/n)^−n for n tanks of the same total volume, below and ever nearer to the tubular reactor."""
    k_tau = .5 * .05 / V0
    found = [chain(k) for k in (1, 3, 8)]
    assert found == pytest.approx([1 - (1 + k_tau / k) ** -k for k in (1, 3, 8)], rel=1e-6)
    assert found == sorted(found) and found[-1] < conversion(react("pfr", ISOM))


def test_order_one_half_in_a_stirred_tank():
    """T736. X = k τ √((1 − X)/c₀), a quadratic equation."""
    c0, k = P / (R * T), 2.0
    a = (k * .05 / V0) ** 2 / c0
    x = conversion(react("cstr", {**ISOM, "k0": k, "orders": {"nbutane": .5}}))
    assert x == pytest.approx((-a + math.sqrt(a * a + 4 * a)) / 2, rel=1e-6)


def integrate(slope, start, end, steps=2000):
    """Runge and Kutta's method of fourth order for one unknown."""
    h, x = end / steps, start
    for _ in range(steps):
        k1 = slope(x)
        k2 = slope(x + h * k1 / 2)
        k3 = slope(x + h * k2 / 2)
        k4 = slope(x + h * k3)
        x += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return x


@pytest.mark.parametrize("volume", [0.1, 0.5, 1.0])
def test_adiabatic_plug_flow_of_other_volumes(volume):
    """T739. dX/dV = k c_CO c_H2O / F with the temperature from the JANAF enthalpies at each conversion, integrated here."""
    feed, inlet, pressure, k0, E = {"co": .4, "h2o": .6}, 600.0, 1e5, 2e2, 6e4
    enthalpy_in = total(feed, inlet)

    def temperature(x):
        flows = {"co": .4 * (1 - x), "h2o": .6 - .4 * x, "co2": .4 * x, "h2": .4 * x}
        low, high = 500.0, 1100.0
        for _ in range(50):
            middle = (low + high) / 2
            low, high = (middle, high) if total(flows, middle) < enthalpy_in else (low, middle)
        return low

    grid = [temperature(j / 100) for j in range(101)]

    def slope(x):
        j = min(int(x * 100), 99)
        t = grid[j] + (x * 100 - j) * (grid[j + 1] - grid[j])
        c = pressure / (R * t)
        return k0 * math.exp(-E / (R * t)) * c * c * .4 * (1 - x) * (.6 - .4 * x) / .4

    expected = integrate(slope, 0.0, volume)
    law = {**WGS_RXN, "k0": k0, "Ea": E, "orders": {"co": 1, "h2o": 1}}
    r = solve(reactor_doc("pfr", {"volume": q(volume, "m3"), "duty": q(0, "W")}, [law], comps=WGS, z=feed, T=inlet, P=pressure))
    assert r["units"]["R-1"]["extent_1"]["value"] / .4 == pytest.approx(expected, rel=0.01)
    assert r["streams"]["S2"]["temperature"]["value"] == pytest.approx(temperature(expected), abs=1.5)
    assert .02 < expected < .95


def test_profile_of_a_reversible_reaction():
    """T744. Every point of the profile lies on X = X∞ (1 − exp(−k τ)), not only the outlet: the steps of the integration do not show."""
    profile = react("pfr", REVERSIBLE)["profiles"]["R-1"]
    volumes = profile["axis"]["values"]
    series = next(v["values"] for k, v in profile["series"].items() if "ibutane" in k)
    exact = [.5 / .7 * (1 - math.exp(-.7 * v / V0)) for v in volumes]
    scale = series[-1] / exact[-1]  # a mole fraction or a flow of 1 mol/s
    assert len(volumes) > 10 and series == pytest.approx([scale * x for x in exact], abs=1e-6)


def test_reversible_reaction_of_second_order():
    """T744. 2 A ⇌ B would change the moles; A + A → B + C with a reverse step is integrated here: dX/dV = k c² ((1 − X)² − X²/(4 K))."""
    comps = [{"id": k, "name": k, "cas": c} for k, c in (("co", "630-08-0"), ("h2o", "7732-18-5"), ("co2", "124-38-9"), ("h2", "1333-74-0"))]
    forward, back, t, p = 0.02, 0.005, 700.0, 1e5
    c = p / (R * t) / 2
    law = {**WGS_RXN, "k0": forward, "orders": {"co": 1, "h2o": 1}, "reverse": {"k0": back, "orders": {"co2": 1, "h2": 1}}}
    for volume in (.05, .5):
        r = solve(reactor_doc("pfr", {"volume": q(volume, "m3"), "temperature": q(t, "K")}, [law], comps=comps, z={"co": .5, "h2o": .5}, T=t, P=p))
        expected = integrate(lambda x: c * c * (forward * (1 - x) ** 2 - back * x * x) / .5, 0.0, volume)
        assert r["units"]["R-1"]["extent_1"]["value"] / .5 == pytest.approx(expected, rel=1e-5)


def adsorbing(volume):
    """Toluene and hydrogen over a catalyst: −r = k p_T p_H/(1 + K_B p_B + K_T p_T), rate per mass."""
    k, K_B, K_T = 2e-13, 1.4e-5, 1e-5
    law = {"stoichiometry": {"toluene": -1, "hydrogen": -1, "benzene": 1, "methane": 1}, "k0": k, "Ea": 0.0, "basis": "partial_pressure", "per": "catalyst_mass",
           "orders": {"toluene": 1, "hydrogen": 1}, "adsorption": {"terms": [{"K0": K_B, "orders": {"benzene": 1}}, {"K0": K_T, "orders": {"toluene": 1}}]}}
    feed = {"toluene": .3, "hydrogen": .7, "benzene": 0.0, "methane": 0.0}
    r = solve(reactor_doc("pfr", {"catalyst_mass": q(volume, "kg"), "temperature": q(900.0, "K")}, [law], comps=HDA, z=feed, T=900.0, P=4e6))
    expected = integrate(lambda x: k * 16e12 * .3 * (1 - x) * (.7 - .3 * x) / (1 + 4e6 * .3 * (K_B * x + K_T * (1 - x))) / .3, 0.0, volume)
    return r, expected


@pytest.mark.parametrize("mass", [2.0, 10.0])
def test_competing_adsorption_against_an_own_integration(mass):
    """T745. The rate with two adsorbed components, step for step; what reacts is what is missing in the balance of carbon and hydrogen."""
    r, expected = adsorbing(mass)
    out, flow = r["streams"]["S2"]["mole_fractions"], r["streams"]["S2"]["molar_flow"]["value"]
    assert .1 < expected < .98 and r["units"]["R-1"]["extent_1"]["value"] / .3 == pytest.approx(expected, rel=1e-5)
    assert flow == pytest.approx(1.0, rel=1e-9)
    assert flow * (7 * out["toluene"] + 6 * out["benzene"] + out["methane"]) == pytest.approx(2.1, rel=1e-9)
    assert flow * (8 * out["toluene"] + 6 * out["benzene"] + 4 * out["methane"] + 2 * out["hydrogen"]) == pytest.approx(3.8, rel=1e-9)
    assert abs(r["balance"]["overall"]["mass_error"]["value"]) < 1e-9


def test_batch_at_constant_pressure_does_not_know_its_size():
    """T748. A first-order gas reaction that doubles the moles: twice the charge has twice the volume and the same conversion, 1 − exp(−kt)."""
    law = {"stoichiometry": {"ethane": -1, "ethylene": 1, "hydrogen": 1}, "k0": .01, "orders": {"ethane": 1}}
    document = batch_document("IDEAL", "ethane", "ethylene", "hydrogen")
    one, two = (batch_ok(batch(document, reactor(charge={"ethane": size}, temperature=1000.0, time=100.0, reactions=[law], constant="pressure"))) for size in (1.0, 2.0))
    x = 1 - math.exp(-1)
    for r, size in ((one, 1.0), (two, 2.0)):
        assert column(r, "n_ethane")[-1] == pytest.approx(size * (1 - x), rel=1e-6)
        assert column(r, "volume")[-1] == pytest.approx(size * (1 + x) * R * 1000 / 2e5, rel=1e-6)


# ------------------------------------------------------------------ machines and lines


@pytest.mark.parametrize("kind, fluid, T1, P1, P2", [("pump", "propane", 290.0, 1.5e6, 4e6), ("compressor", "methane", 300.0, 1e6, 3e6), ("polytropic_compressor", "methane", 300.0, 1e6, 3e6)])
def test_power_goes_with_the_flow_down_to_a_trickle(kind, fluid, T1, P1, P2):
    """T810, T811, T813. Constant efficiency: the same work per mole from 1 µmol/s to 10 kmol/s, and all of it in the enthalpy of the fluid."""
    work = []
    for flow in (1e-6, 1.0, 1e4):
        values, out = run(kind, {"pressure": q(P2, "Pa"), "efficiency": q(.75, "1")}, T1, P1, "PR", component(fluid), flow=flow)
        work.append(values["power"] / flow)
        _, inlet = run("valve", {"pressure": q(P1, "Pa")}, T1, P1, "PR", component(fluid), flow=flow)
        assert out["enthalpy_flow"]["value"] - inlet["enthalpy_flow"]["value"] == pytest.approx(values["power"], rel=1e-6)
    assert work == pytest.approx([work[0]] * 3, rel=1e-7)


def test_expansion_after_compression_gives_the_work_back():
    """T812. Without losses the gas returns to its first state; with an efficiency of 0.8 in both it returns warmer, by exactly the work lost."""
    def there_and_back(eta):
        up, high = run("compressor", {"pressure": q(8e5, "Pa"), "efficiency": q(eta, "1")}, 300.0, 1e5, "PR", component("methane"))
        down, low = run("expander", {"pressure": q(1e5, "Pa"), "efficiency": q(eta, "1")}, high["temperature"]["value"], 8e5, "PR", component("methane"))
        return abs(up["power"]) - abs(down["power"]), low

    _, start = run("valve", {"pressure": q(1e5, "Pa")}, 300.0, 1e5, "PR", component("methane"))
    lost, low = there_and_back(1.0)
    assert lost == pytest.approx(0, abs=.05) and low["temperature"]["value"] == pytest.approx(300, abs=1e-3)
    lost, low = there_and_back(.8)
    assert lost > 1000 and low["enthalpy_flow"]["value"] - start["enthalpy_flow"]["value"] == pytest.approx(lost, rel=1e-6)


def test_stages_are_machines_with_coolers_between():
    """T814. Three stages with intercooling against compressor, cooler, compressor, cooler, compressor, for a real gas."""
    comps, T1 = component("methane"), 310.0
    whole, end = run("multistage_compressor", {"pressure": q(8e6, "Pa"), "efficiency": q(.8, "1"), "number_of_stages": q(3, "1"), "intercool_temperature": q(T1, "K")}, T1, 1e6, "SRK", comps)
    power = heat = 0.0
    for k in range(3):
        values, out = run("compressor", {"pressure": q(2e6 * 2**k, "Pa"), "efficiency": q(.8, "1")}, T1, 1e6 * 2**k, "SRK", comps)
        power += values["power"]
        if k < 2:
            heat += run("heater", {"temperature": q(T1, "K")}, out["temperature"]["value"], 2e6 * 2**k, "SRK", comps)[0]["duty"]
    assert whole["power"] == pytest.approx(power, rel=1e-6) and abs(whole["intercooling_duty"]) == pytest.approx(abs(heat), rel=1e-6)
    assert end["temperature"]["value"] == pytest.approx(out["temperature"]["value"], abs=1e-3)


@pytest.mark.parametrize("stages", [2, 25])
def test_any_number_of_stages_closes_its_balance(stages):
    """T814. With two stages and with many, enthalpy out less in is work less heat of the coolers, and more stages need less work."""
    specs = {"pressure": q(1.6e6, "Pa"), "efficiency": q(.8, "1")}
    values, out = run("multistage_compressor", {**specs, "number_of_stages": q(stages, "1"), "intercool_temperature": q(300, "K")}, 300, 1e5, "PR", AIR, AIR_Y)
    _, inlet = run("valve", {"pressure": q(1e5, "Pa")}, 300, 1e5, "PR", AIR, AIR_Y)
    gained = out["enthalpy_flow"]["value"] - inlet["enthalpy_flow"]["value"]
    assert gained == pytest.approx(values["power"] - abs(values.get("intercooling_duty", 0.0)), rel=1e-6)
    assert R * 300 * math.log(16) * 2 < values["power"] < run("compressor", specs, 300, 1e5, "PR", AIR, AIR_Y)[0]["power"]


def test_still_gas_in_a_riser_and_a_downcomer():
    """T816. Almost no flow: the pressure falls by the weight of the gas going up and rises by it going down, P exp(∓ M g h/(R T))."""
    specs = {"pipe_diameter": q(.5, "m"), "pipe_roughness": q(4.6e-5, "m"), "pipe_length": q(1000, "m")}
    for height in (500.0, -500.0):
        _, out = run("pipe", {**specs, "pipe_elevation": q(height, "m")}, 300.0, 2e6, "IDEAL", component("methane"), flow=1e-3)
        assert out["pressure"]["value"] / 2e6 == pytest.approx(math.exp(-.0160425 * 9.80665 * height / (R * 300)), rel=2e-4)


def test_best_diameter_between_free_power_and_dear_power(water):  # noqa: F811
    """T820. Free power: the smallest pipe. Dear power: a larger one than at the common price, never a smaller; twice the length changes nothing."""
    request = {"type": "economic_diameter", "stream": "S1", "length": 500.0, "schedule": "40", "hours": 8000, "power_price": .1, "pump_efficiency": .7,
               "cost_reference": 100.0, "reference_diameter": .1, "cost_exponent": 1.2, "rate": .1, "years": 10}

    def best(**change):
        r = networks(water, {**request, **change})
        assert r["ok"], r["issues"]
        size = {row["nps"]: row["diameter"]["value"] for row in r["diameters"]}
        return size[r["best"]], size

    common, sizes = best()
    assert best(power_price=1e-9)[0] == min(sizes.values())
    ladder = [best(power_price=price)[0] for price in (.01, .1, 1.0, 10.0)]
    assert ladder == sorted(ladder) and ladder[-1] > common
    assert best(length=1000.0)[0] == common


# ------------------------------------------------------------------ membranes and adsorption beds


def test_membranes_in_series_are_one():
    """T668. Cross flow: the permeate leaves where it forms, so two stages on the retentate are one of the whole area."""
    feed, permeances = [4.0, 6.0], [5e-9, 1e-9]
    whole = membrane(feed, permeances, 900.0, 1e6, 1e5, "cross")["permeate"]
    first = membrane(feed, permeances, 400.0, 1e6, 1e5, "cross")["permeate"]
    second = membrane([f - v for f, v in zip(feed, first)], permeances, 500.0, 1e6, 1e5, "cross")["permeate"]
    assert [a + b for a, b in zip(first, second)] == pytest.approx(whole, rel=1e-3)


def test_reverse_osmosis_over_temperature_and_pressure():
    """T669. Water flux A (ΔP − π) at the inlet: straight in the pressure, zero at the osmotic pressure, and π grows with T; the salt adds up."""
    def ask(P=5e6, t=298.15):
        doc = osmosis(area=1.0, P=P, salt=20.0)
        doc["streams"][0]["state"]["temperature"] = q(t, "K")
        values, out, _ = membrane_solved(doc)
        fed = doc["streams"][0]["state"]
        salt = sum(out[port]["molar_flow"]["value"] * out[port]["mole_fractions"]["s"] for port in out)
        assert salt == pytest.approx(fed["molar_flow"]["value"] * fed["mole_fractions"]["s"], rel=1e-9)
        return values

    low, high = ask(3e6), ask(6e6)
    permeability = 9.6203e-7 / ATM
    assert high["first_flux"] - low["first_flux"] == pytest.approx(permeability * 3e6, rel=0.02)  # a little less salt passes at the higher flux
    assert low["osmotic_pressure"] == pytest.approx(high["osmotic_pressure"], rel=1e-3)
    warm = ask(t=318.15)["osmotic_pressure"] / ask(t=298.15)["osmotic_pressure"]
    assert warm == pytest.approx(318.15 / 298.15, rel=0.02)  # van 't Hoff, with the volume of the water


def test_regeneration_over_temperature_and_pressure():
    """T672. Hotter gas needs more heat for the same bed. Without purge a deeper vacuum leaves less, by Langmuir."""
    heat = [adsorption_solved(hot(regeneration_temperature=q(t, "K")))[0]["bed_heat"] for t in (420.0, 450.0, 480.0)]
    assert heat[1] - heat[0] == pytest.approx(2000 * 950 * 30, rel=0.05) and heat[2] - heat[1] == pytest.approx(heat[1] - heat[0], rel=0.02)
    left = []
    for p in (3e4, 1e4, 3e3):
        values, out, _ = adsorption_solved(swing(regeneration_pressure=q(p, "Pa")))
        waste = out["regeneration_out"][0]
        y = waste["co2"] / sum(waste.values())
        left.append(values["residual_loading"])
        assert left[-1] == pytest.approx(4 * 1e-4 * y * p / (1 + 1e-4 * y * p + 1e-6 * (1 - y) * p), rel=1e-4)
    assert left == sorted(left, reverse=True)
