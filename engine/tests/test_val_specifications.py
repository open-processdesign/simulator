"""Optional specifications of the units that no other solved test sets (T1071).

Each one is solved and compared with an exact relation, a hand calculation written here, or the same plant described in another way.
Where neither exists, only the direction is checked, and the test says so. Every solved flowsheet must close its balances."""

import copy
import math

import pytest

import test_adsorption as adsorption
import test_air_cooler as air
import test_contact_columns as contact
import test_gibbs_reactor as gibbs
import test_kinetic_reactors as kinetic
import test_multiphase as liquids
import test_rate_stage as rate_stage
import test_solids_units as solids
import test_splitter_yield as yields
import test_unit_models as units
from opd_engine.hydraulics import hydraulics
from opd_engine.runtime import simulate
from test_membranes import osmosis
from test_units_t09 import BT, N2, WATER, one_unit, q, st

R, G = 8.314462618, 9.80665


def solve(doc, energy=1e-6):
    """(results of the unit, its outlets); the balances of the unit must close."""
    result = simulate(doc)
    assert result["converged"], result["issues"]
    found = result["document"]["results"]
    balance = found["balance"]["units"]["U"]
    assert abs(balance["mass_error"]["value"]) < 1e-8
    if "energy_error" in balance:
        assert abs(balance["energy_error"]["value"]) < energy
    return {k: x["value"] for k, x in found["units"]["U"].items()}, {s["from"]["port"]: found["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == "U"}


def of(kind, **changes):
    """The example of a solids unit with other specifications (SI numbers; None takes one away)."""
    doc = solids.EXAMPLES[kind]()
    specs = doc["units"][0]["specs"]
    for name, value in changes.items():
        specs.pop(name, None)
        if value is not None:
            specs[name] = q(value, solids.MODELS[kind].specs[name].unit)
    return doc


def at(stream, name="temperature"):
    return stream[name]["value"]


# ---- fired heater


def heater(**specs):
    doc = units.fired()
    doc["units"][0]["specs"] = specs or {"temperature": q(600, "K")}
    return solve(doc)


def test_fired_heater_duty_and_pressures():
    base, out = heater()
    values, again = heater(duty=q(base["duty"], "W"))
    assert at(again["out"]) == pytest.approx(600, abs=1e-5) and values["fuel_flow"] == pytest.approx(base["fuel_flow"], rel=1e-9)
    (a, first), (b, second) = heater(temperature=q(600, "K"), pressure=q(2.2e5, "Pa")), heater(temperature=q(600, "K"), pressure_drop=q(0.8e5, "Pa"))
    assert at(first["out"], "pressure") == pytest.approx(2.2e5) and at(second["out"], "pressure") == pytest.approx(2.2e5)
    assert a["duty"] == pytest.approx(b["duty"], rel=1e-12) and a["duty"] > base["duty"]  # a gas at lower pressure holds more enthalpy


def test_fired_heater_fire():
    T = q(600, "K")
    base, _ = heater()
    air, _ = heater(temperature=T, excess_air=q(0.5, "1"))
    assert air["combustion_air_flow"] / air["fuel_flow"] == pytest.approx(base["combustion_air_flow"] / base["fuel_flow"] * 1.5 / 1.15, rel=1e-9)
    assert air["efficiency"] < base["efficiency"]
    casing, _ = heater(temperature=T, heat_loss=q(0.1, "1"))
    assert casing["casing_loss"] == pytest.approx(0.1 * casing["fuel_energy"], rel=1e-9)
    # flue gas of methane with 15 % excess air: 1 CO2 + 2 H2O + 0.3 O2 + 8.65 N2, cp from 473 to 673 K about 1.15 kJ/(kg K)
    hot, _ = heater(temperature=T, stack_temperature=q(673.15, "K"))
    per = [v["stack_loss"] / v["flue_flow"] for v in (base, hot)]
    assert per[1] - per[0] == pytest.approx(1150 * 200, rel=0.03)
    # what the air brings with it need not come from the fuel: cp of air about 1.02 kJ/(kg K) up to 500 K
    warm, _ = heater(temperature=T, combustion_air_temperature=q(500, "K"))
    saved = (per[0] - warm["stack_loss"] / warm["flue_flow"]) * warm["flue_flow"]  # the stack loss is what is left after the air has brought its part back
    assert saved == pytest.approx(warm["combustion_air_flow"] * 1015 * (500 - 298.15), rel=0.02) and warm["fuel_flow"] < base["fuel_flow"]


# ---- several streams


def test_multistream_pressure_drops_and_six_streams():
    sides = ("hot_1", "hot_2", "hot_3", "cold_1", "cold_2", "cold_3")
    feeds = {s: st(*x, {"n2": 1}) for s, x in zip(sides, ((420, 5e5, 40), (400, 6e5, 30), (380, 7e5, 20), (300, 2e5, 50), (305, 3e5, 40), (310, 4e5, 30)))}
    outlets = {"hot_1": 330, "hot_2": 335, "hot_3": 340, "cold_1": 350, "cold_3": 345}
    specs = {**{f"outlet_temperature_{s}": q(T, "K") for s, T in outlets.items()}, **{f"pressure_drop_{s}": q(1e4 * (k + 1), "Pa") for k, s in enumerate(sides)}}
    values, states = solve(one_unit({"id": "U", "type": "multistream_exchanger", "specs": specs}, N2, feeds, [f"{s}_out" for s in sides], "IDEAL"))
    for k, s in enumerate(sides):
        assert at(states[f"{s}_out"], "pressure") == pytest.approx(feeds[s]["pressure"]["value"] - 1e4 * (k + 1))
    assert at(states["cold_3_out"]) == pytest.approx(345, abs=1e-6)
    # nitrogen as an ideal gas has cp = 29.2 to 29.4 J/(mol K) here, so the balance is nearly one of flow times temperature
    given = 40 * 90 + 30 * 65 + 20 * 40
    assert at(states["cold_2_out"]) == pytest.approx(305 + (given - 50 * 50 - 30 * 35) / 40, abs=0.5)
    assert values["exchanged_heat"] == pytest.approx(given * 29.25, rel=0.01)


def saturation(P):
    """Boiling point of water [K] by Antoine's equation (NIST WebBook, Bridgeman and Aldrich 1964 and Liu and Lindsay 1970), 0.2 K from the steam tables here."""
    A, B, C = (3.55959, 643.748, -198.043) if P > 1.3e5 else (5.08354, 1663.125, -45.622)
    return B / (A - math.log10(P / 1e5)) - C


def test_evaporator_utilities_and_coefficients():
    specs = {"product_fraction": q(0.4, "1"), "effects": q(2, "1"), "boiling_point_rise": q(0, "K"), "steam_pressure": q(3e5, "Pa"), "last_pressure": q(1.5e4, "Pa"),
             "first_coefficient": q(3000, "W/m2/K"), "last_coefficient": q(1500, "W/m2/K")}
    values, states = solve(units.evaporator(**specs))
    first, last = saturation(values["first_effect_pressure"]), saturation(1.5e4)
    assert at(states["vapor"], "pressure") == pytest.approx(1.5e4) and values["last_effect_temperature"] == pytest.approx(last, abs=0.4)
    assert values["effect_area"] == pytest.approx(values["steam_duty"] / (3000 * (saturation(3e5) - first)), rel=0.02)
    # the vapour of the first effect, which leaves as condensate, heats the second one; 2257 kJ/kg at 100 °C and 2.4 kJ/kg less for each K
    made = states["condensate"]["molar_flow"]["value"] * 0.018015
    assert values["effect_area"] == pytest.approx(made * (2257e3 - 2.6e3 * (first - 373.15)) / (1500 * (first - last)), rel=0.03)


# ---- beds


def dead(t, k, order):
    return math.exp(-k * t) if order == 1 else (1 + (order - 1) * k * t) ** (1 / (1 - order))


@pytest.mark.parametrize("order", [1.0, 2.0])
def test_catalyst_decay_is_a_slower_reaction(order):
    decay = {"time_on_stream": q(1e6, "s"), "decay_rate": q(1e-6, "1/s"), "decay_order": q(order, "1")}
    share = dead(1e6, 1e-6, order)
    for make in (units.fluidised, units.trickle):
        old, _ = solve(make(**decay))
        doc = copy.deepcopy(make())  # the reactions are shared by the examples
        doc["units"][0]["options"]["reactions"][0]["k0"] *= share
        fresh, _ = solve(doc)
        assert old["catalyst_activity"] == pytest.approx(share) and old["conversion"] == pytest.approx(fresh["conversion"], rel=1e-9)
        assert old["conversion"] < solve(make())[0]["conversion"]


def test_trickle_bed_wetting_effectiveness_and_pressure():
    base, states = solve(units.trickle())
    slow = copy.deepcopy(units.trickle())  # the reactions are shared by the examples
    slow["units"][0]["options"]["reactions"][0]["k0"] *= 0.3
    pores, _ = solve(units.trickle(effectiveness=q(0.3, "1")))
    assert pores["conversion"] == pytest.approx(solve(slow)[0]["conversion"], rel=1e-9)
    # dry catalyst neither reacts nor takes part in the transfer from the liquid
    slow["units"][0]["specs"]["liquid_solid_transfer"] = q(0.03, "1/s")
    dry, _ = solve(units.trickle(wetting=q(0.3, "1")))
    assert dry["conversion"] == pytest.approx(solve(slow)[0]["conversion"], rel=1e-9)
    lower, out = solve(units.trickle(pressure_drop=q(2e5, "Pa")))
    assert at(out["vapor"], "pressure") == at(out["liquid"], "pressure") == pytest.approx(1.8e6) and lower["conversion"] == base["conversion"]


def test_gas_liquid_reactor_pressure_drop():
    """The vessel works at its outlet pressure, so feeds that already have it give the same result."""
    dropped, out = solve(units.gas_liquid(pressure_drop=q(4e5, "Pa")))
    doc = units.gas_liquid()
    for s in doc["streams"][:2]:
        s["state"]["pressure"] = q(1.6e6, "Pa")
    direct, _ = solve(doc)
    assert at(out["liquid"], "pressure") == pytest.approx(1.6e6) and dropped["extent_1"] == pytest.approx(direct["extent_1"], rel=1e-9)
    assert dropped["extent_1"] < solve(units.gas_liquid())[0]["extent_1"]


def test_fluidised_bed_voidage():
    """Ergun's equation at the point of fluidisation, 150 (1 − ε)/ε³ Re + 1.75/ε³ Re² = Ar, with the gas data found from a first bed."""
    dense, _ = solve(units.fluidised(minimum_voidage=q(0.40, "1")))
    loose, _ = solve(units.fluidised(minimum_voidage=q(0.50, "1")))
    # particles of 0.1 mm: the viscous term alone, u_mf ~ ε³/(1 − ε)
    assert loose["minimum_fluidisation_velocity"] / dense["minimum_fluidisation_velocity"] == pytest.approx(0.5**3 / 0.5 / (0.4**3 / 0.6), rel=0.01)
    assert loose["catalyst_mass"] < dense["catalyst_mass"]


def inert(**specs):
    return units.packed(k0=1e-30, **specs)


def test_packed_bed_voidage_and_wall():
    values, _ = solve(inert(temperature=q(450, "K"), voidage=q(0.5, "1")))
    other, _ = solve(inert(temperature=q(450, "K"), voidage=q(0.35, "1")))
    # Ergun with the ideal-gas density and a small drop; the viscosity follows from the first bed and is used for the second
    M = 0.03 * 78.11e-3 + 0.5 * 2.016e-3 + 0.47 * 28.013e-3
    u, rho = values["superficial_velocity"], 1e6 * M / (R * 450)

    def gradient(eps, mu):
        return 150 * mu * (1 - eps) ** 2 / (eps**3 * 0.004**2) * u + 1.75 * rho * (1 - eps) / (eps**3 * 0.004) * u * u

    mu = (values["bed_pressure_drop"] / 0.5 - gradient(0.5, 0.0)) / (gradient(0.5, 1.0) - gradient(0.5, 0.0))
    assert 1.5e-5 < mu < 3.0e-5  # nitrogen 2.5e-5, hydrogen 1.2e-5 Pa s at 450 K
    assert other["bed_pressure_drop"] / 0.5 == pytest.approx(gradient(0.35, mu), rel=0.01)
    # a wall at constant temperature: T − T_c falls with exp(−U π D L/(F c_p))
    cool = {"coolant_temperature": q(400, "K")}
    _, out = solve(inert(**cool, wall_coefficient=q(60, "W/m2/K")))
    cp = 0.03 * 128 + 0.5 * 29.2 + 0.47 * 29.6  # J/(mol K) at 430 K
    assert (at(out["out"]) - 400) / 50 == pytest.approx(math.exp(-60 * math.pi * 0.05 * 0.5 * 100 / (20 * cp)), rel=0.02)
    _, closed = solve(units.packed(**cool, wall_coefficient=q(0, "W/m2/K")))
    _, adiabatic = solve(units.packed())
    assert at(closed["out"]) == pytest.approx(at(adiabatic["out"]), abs=1e-3)


# ---- pressure


def test_compressor_map_for_another_gas():
    """Machine numbers: the same map for a gas with other Z R T/M gives heads in proportion to it, speeds and flows to its root."""
    T, M, Z = 330.0, 0.0200, 0.95
    theta = (300.0 / 0.0280134) / (Z * T / M)
    root = math.sqrt(theta)
    corrected, _ = solve(units.rated_compressor(volume=5000 * root, speed=q(9000 * root, "1"), map_temperature=q(T, "K"), map_molar_mass=q(M, "kg/mol"), map_compressibility=q(Z, "1")))
    plain, _ = solve(units.rated_compressor(volume=5000, speed=q(9000, "1")))
    assert corrected["polytropic_head"] == pytest.approx(plain["polytropic_head"] * theta, rel=1e-4)
    assert corrected["efficiency"] == pytest.approx(plain["efficiency"], rel=1e-4) and corrected["surge_flow"] == pytest.approx(plain["surge_flow"] * root, rel=1e-4)


def test_valve_drop_and_rangeability():
    a, _ = solve(units.rated_valve(pressure=q(4e5, "Pa")))
    b, out = solve(units.rated_valve(pressure_drop=q(2e5, "Pa"), rangeability=q(30, "1")))
    assert at(out["out"], "pressure") == pytest.approx(4e5) and a["valve_kv"] == pytest.approx(b["valve_kv"], rel=1e-9)
    share = b["valve_kv"] / (100 / 3600)
    assert a["opening"] == pytest.approx(1 + math.log(share) / math.log(50), rel=1e-9) and b["opening"] == pytest.approx(1 + math.log(share) / math.log(30), rel=1e-9)
    linear, _ = solve(units.rated_valve({"characteristic": "linear"}, pressure_drop=q(2e5, "Pa"), rangeability=q(30, "1")))
    assert 1 / 30 + (1 - 1 / 30) * linear["opening"] == pytest.approx(share, rel=1e-9)


def test_manifold_with_three_lines():
    """Water, so each line must obey Darcy and Weisbach with Colebrook's friction factor; density and viscosity of water at 25 °C."""
    ends, lengths, bores, loss, rise, rough = (1.5e5, 1.2e5, 1.4e5), (100, 200, 150), (0.1, 0.1, 0.08), (0, 6, 3), (4, -3, 2), 1.5e-4
    specs = {"line_roughness": q(rough, "m")}
    for k, row in enumerate(zip(ends, lengths, bores, loss, rise), start=1):
        for (name, unit), value in zip((("end_pressure", "Pa"), ("line_length", "m"), ("line_diameter", "m"), ("line_loss", "1"), ("line_rise", "m")), row):
            specs[f"{name}_out{k}"] = q(value, unit)
    values, states = solve(units.manifold(ends=ends, **specs))
    rho, mu = 997.05, 8.90e-4
    for k in range(3):
        v = values[f"line_velocity_out{k + 1}"]
        D, Re = bores[k], rho * v * bores[k] / mu
        f = 0.02
        for _ in range(50):
            f = (-2 * math.log10(rough / D / 3.7 + 2.51 / (Re * math.sqrt(f)))) ** -2
        assert values["header_pressure"] - ends[k] == pytest.approx(rho * G * rise[k] + (f * lengths[k] / D + loss[k]) * rho * v * v / 2, rel=0.01)
        assert at(states[f"out{k + 1}"], "pressure") == pytest.approx(ends[k])
    assert sum(values[f"split_out{k}"] for k in (1, 2, 3)) == pytest.approx(1)


# ---- dust and slurries


def test_drops_that_are_added():
    base, out = solve(of("bag_filter"))
    more, lower = solve(of("bag_filter", housing_drop=400))
    assert more["pressure_drop"] == pytest.approx(base["pressure_drop"] + 400) and at(lower["gas"], "pressure") == pytest.approx(at(out["gas"], "pressure") - 400)
    _, plates = solve(of("electrostatic_precipitator", pressure_drop=250))
    assert at(plates["gas"], "pressure") == pytest.approx(1.2e5 - 250)


def test_cyclone_number_velocity_and_turns():
    one, _ = solve(of("gas_cyclone"))
    four, _ = solve(of("gas_cyclone", count=4))
    assert four["equipment_diameter"] == pytest.approx(one["equipment_diameter"] / 2) and four["pressure_drop"] == pytest.approx(one["pressure_drop"])
    assert four["cut_size"] == pytest.approx(one["cut_size"] / math.sqrt(2)) and four["collection_efficiency"] > one["collection_efficiency"]
    slow, _ = solve(of("gas_cyclone", inlet_velocity=12))
    assert slow["pressure_drop"] == pytest.approx(one["pressure_drop"] * (12 / 18) ** 2) and slow["equipment_diameter"] == pytest.approx(one["equipment_diameter"] * math.sqrt(18 / 12))
    long, _ = solve(of("gas_cyclone", turns=10))
    assert long["cut_size"] == pytest.approx(one["cut_size"] * math.sqrt(6 / 10))


def test_slurry_factors():
    base, _ = solve(of("hydrocyclone"))
    coarse, _ = solve(of("hydrocyclone", cut_factor=1.5))
    assert coarse["cut_size"] == pytest.approx(1.5 * base["cut_size"]) and coarse["collection_efficiency"] < base["collection_efficiency"]
    # three bowls for the whole flow are one bowl for a third of it
    many, _ = solve(of("sedimenting_centrifuge", count=3))
    doc = of("sedimenting_centrifuge")
    doc["streams"][0]["state"]["molar_flow"]["value"] /= 3
    doc["streams"][0]["state"]["solids"] = {"ore": {**solids.ORE["ore"], "mass_flow": 10 / 3}}
    third, _ = solve(doc)
    for name in ("collection_efficiency", "critical_size", "residence_time"):
        assert many[name] == pytest.approx(third[name], rel=1e-9)
    assert many["sigma_area"] == pytest.approx(3 * third["sigma_area"]) and many["power"] == pytest.approx(3 * third["power"], rel=1e-9)
    plain, _ = solve(of("thickener"))
    safe, _ = solve(of("thickener", area_factor=1.4))
    assert safe["thickener_area"] == pytest.approx(1.4 * plain["thickener_area"]) and safe["solids_flux"] == pytest.approx(plain["solids_flux"] / 1.4)


# ---- size


def passing(stream, size):
    """Share below a size that is a row of the table."""
    return next(p["passing"] for p in stream["solids"]["ore"]["psd"] if p["size"] == pytest.approx(size, rel=1e-6))


BREAKAGE = {"breakage_rate": 0.02, "breakage_exponent": 0.9, "breakage_peak_size": 3e-3, "breakage_fall": 2.0, "fines_share": 0.6, "fines_exponent": 0.8, "coarse_exponent": 4.0}


def milled(feed=((0.001, 0.4), (0.004, 1)), **specs):
    doc = of("ball_mill", **{**BREAKAGE, **specs})
    doc["streams"][0]["state"]["solids"] = {"ore": {**solids.ROCK["ore"], "psd": solids.psd(*feed)}}
    return solve(doc)


def test_ball_mill_coarsest_class_breaks_in_first_order():
    """Nothing breaks into the coarsest class, so it keeps the share (1 + S τ/N)^−N."""
    x = 0.004
    S = 0.02 * (x / 1e-3) ** 0.9 / (1 + (x / 3e-3) ** 2.0)
    for tanks, time in ((1, 40.0), (5, 100.0)):
        _, out = milled(mill_tanks=tanks, residence_time=time)
        start = 1 - (0.4 + 0.6 * math.log(4 / math.sqrt(2)) / math.log(4))
        assert 1 - passing(out["out"], x / math.sqrt(2)) == pytest.approx(start * (1 + S * time / tanks) ** -tanks, rel=1e-9)


def test_ball_mill_first_fragments():
    """After a very short time a feed of one class holds only its first fragments: τ S B(x), B = Φ (x/x₂)^γ + (1 − Φ)(x/x₂)^β below the class."""
    x, time = 0.004, 1e-3
    second = x / math.sqrt(2)
    _, out = milled(feed=((second * 0.999999, 1e-12), (x, 1)), mill_tanks=1, residence_time=time)
    S = 0.02 * (x / 1e-3) ** 0.9 / (1 + (x / 3e-3) ** 2.0)
    for k in (1, 2, 4, 8):
        r = 2 ** (-k / 2)
        assert passing(out["out"], second * r) == pytest.approx(time * S * (0.6 * r**0.8 + 0.4 * r**4.0), rel=1e-3)


def test_ball_mill_holdup_and_power():
    base, out = solve(of("ball_mill"))
    held, same = solve(of("ball_mill", residence_time=None, mill_holdup=6000))
    assert held["residence_time"] == pytest.approx(600) and held["reduction_ratio"] == pytest.approx(base["reduction_ratio"], rel=1e-12)
    # a given power takes the place of Bond's and all of it warms the ore (800 J/(kg K)) and its air
    values, warm = solve(of("ball_mill", mill_power=2e5))
    assert values["power"] == 2e5 and values["specific_work"] == pytest.approx(2e4)
    assert at(warm["out"]) - 300 == pytest.approx(2e5 / (10 * 800 + 29.2), rel=1e-3)


def test_crusher_slope():
    """Schuhmann: the product passes (d/k)^n, with 80 % through the wanted size, where the feed itself holds less."""
    for n in (0.5, 1.0):
        _, out = solve(of("crusher", size_slope=n))
        rows = [p for p in out["out"]["solids"]["ore"]["psd"] if 0.0015 < p["size"] < 0.0055]
        assert len(rows) >= 3
        for p in rows:
            assert p["passing"] == pytest.approx(0.8 * (p["size"] / 0.005) ** n, rel=1e-9)


def test_screen_sharpness_and_moisture():
    def screened(m, share):
        doc = solids.case("screen", {"screen_cut": 0.01, "screen_sharpness": m, "liquid_to_oversize": share}, solids.MOVING, solids.ROCK, screen_model="cut_size")
        doc["streams"][0]["state"]["solids"] = {"ore": {**solids.ROCK["ore"], "psd": solids.psd((0.0049999, 0.0), (0.005, 1))}}
        return solve(doc)

    for m in (2.0, 5.0):  # all grains have 5 mm, half of the cut size
        values, states = screened(m, 0.2)
        assert values["oversize_flow"] / 10 == pytest.approx(1 - 0.5 ** (0.5**m), rel=1e-3)
        assert states["oversize"]["molar_flow"]["value"] == pytest.approx(0.2) and states["undersize"]["molar_flow"]["value"] == pytest.approx(0.8)


def test_crystalliser_pressure():
    base, _ = solve(solids.crystals())
    values, out = solve(solids.crystals(pressure=1.2e5))
    assert at(out["slurry"], "pressure") == pytest.approx(1.2e5) and values["crystal_flow"] == pytest.approx(base["crystal_flow"])


# ---- dryers


def test_rotary_dryer_fill():
    values, _ = solve(of("rotary_dryer", solids_fill=0.12, bulk_density=900))
    held = 0.12 * math.pi / 4 * values["equipment_diameter"] ** 2 * values["equipment_length"] * 900
    assert values["solids_holdup"] == pytest.approx(held) and values["residence_time"] == pytest.approx(held / 0.3)


@pytest.mark.parametrize("kind", ["rotary_dryer", "tunnel_dryer", "batch_dryer"])
def test_dryer_heat_loss_and_solid_temperature(kind):
    base, plain = solve(of(kind))
    lossy, out = solve(of(kind, dryer_heat_loss=20000))
    assert lossy["duty"] == pytest.approx(-20000)
    # the loss comes out of the gas: about 200 mol/s and 29.7 J/(mol K)
    n = plain["gas"]["molar_flow"]["value"]
    assert at(plain["gas"]) - at(out["gas"]) == pytest.approx(20000 / (n * 29.8), rel=0.02)
    longer = "equipment_length" if kind == "rotary_dryer" else "drying_time"
    assert lossy[longer] > base[longer] or kind == "batch_dryer" and lossy[longer] == base[longer]  # the batch dryer takes the entering gas everywhere
    # warm solid takes its heat from the gas: 0.3 kg/s of sand with 1200 J/(kg K) and 5 % of water
    T = base["saturation_temperature"] + 15
    _, warm = solve(of(kind, solid_temperature=T))
    assert at(warm["solid"]) == pytest.approx(T)
    assert at(plain["gas"]) - at(warm["gas"]) == pytest.approx(15 * 0.3 * (1200 + 0.05 * 4180) / (n * 29.8), rel=0.03)


# ---- membranes and adsorption


def test_reverse_osmosis_pressures():
    base, _ = solve(osmosis(area=20))
    raised, out = solve(osmosis(area=20, P=12.22 * 101325, permeate_pressure=q(4 * 101325, "Pa")))
    assert at(out["permeate"], "pressure") == pytest.approx(4 * 101325) and raised["recovery"] == pytest.approx(base["recovery"], rel=1e-3)  # only the difference drives
    lower, out = solve(osmosis(area=20, permeate_pressure=q(4 * 101325, "Pa")))
    assert lower["recovery"] < base["recovery"]
    turbine = {"feed_pressure": q(20e5, "Pa"), "recovery_efficiency": q(0.8, "1")}
    a, _ = solve(osmosis(area=20, **turbine))
    b, out = solve(osmosis(area=20, **turbine, concentrate_pressure=q(5e5, "Pa")))
    assert at(out["concentrate"], "pressure") == pytest.approx(5e5) and b["recovered_power"] / a["recovered_power"] == pytest.approx((20e5 - 5e5) / (20e5 - 101325), rel=1e-9)
    assert b["power"] == pytest.approx(b["pump_power"] - b["recovered_power"])


def test_adsorber_bed_heat():
    base, _ = solve(adsorption.hot(purge=80, adsorption_time=q(3000, "s")))
    vessel, _ = solve(adsorption.hot(purge=80, adsorption_time=q(3000, "s"), vessel_heat_capacity=q(4e5, "J/K")))
    assert vessel["bed_heat"] - base["bed_heat"] == pytest.approx(4e5 * (450 - 300), rel=1e-6)
    lossy, _ = solve(adsorption.hot(purge=80, adsorption_time=q(3000, "s"), heat_loss=q(0.2, "1")))
    assert lossy["bed_heat"] == pytest.approx(1.2 * base["bed_heat"], rel=1e-9) and lossy["least_regeneration_flow"] == pytest.approx(1.2 * base["least_regeneration_flow"], rel=1e-9)
    longer, _ = solve(adsorption.hot(purge=80, adsorption_time=q(3000, "s"), heating_share=q(0.75, "1")))
    assert longer["least_regeneration_flow"] == pytest.approx(base["least_regeneration_flow"] * 0.5 / 0.75, rel=1e-6)
    assert longer["regeneration_heat"] == pytest.approx(1.5 * base["regeneration_heat"], rel=1e-9)


def test_adsorber_isotherm_temperature_voids_and_drop():
    """Langmuir with b(T) = b₀ exp(ΔH/R (1/T − 1/T₀)): at 300 K with data for 320 K."""
    values, out = solve(adsorption.hot(isotherm_temperature=q(320, "K"), pressure_drop=q(1e4, "Pa")))
    b = [b0 * math.exp(h / R * (1 / 300 - 1 / 320)) for b0, h in ((1e-4, 36000), (1e-6, 18000))]
    p = (0.05 * 2e5, 0.95 * 2e5)
    assert values["saturation_loading"] == pytest.approx(4 * b[0] * p[0] / (1 + b[0] * p[0] + b[1] * p[1]), rel=1e-9)
    assert at(out["treated"], "pressure") == pytest.approx(1.9e5)
    # each cycle loses the gas of the voids, so a bed with more of them gives less product
    a, _ = solve(adsorption.swing(bed_voidage=q(0.3, "1")))
    c, _ = solve(adsorption.swing(bed_voidage=q(0.6, "1")))
    gas = (0.6 - 0.3) * 2000 / 650 * (6e5 - 1e4) / (R * 300) / 300  # mol/s let down more, one bed per 300 s
    assert (a["product_yield"] - c["product_yield"]) * 50 == pytest.approx(gas, rel=0.15)


# ---- columns

COLUMNS = {"stage_column": (units.stage_column, {"feed_stage": q(10, "1"), "number_of_stages": q(20, "1")}),
           "rate_based_column": (units.rate_based_column, {"feed_stage": q(10, "1"), "number_of_stages": q(20, "1"), "column_diameter": q(1.8, "m")}),
           "reactive_column": (units.reactive_column, {})}


def column(kind, options=None, drop=(), **specs):
    make, own = COLUMNS[kind]
    if kind == "reactive_column":
        doc = make()
        doc["units"][0]["options"].update(options or {})
        doc["units"][0]["specs"].update(specs)
    else:
        doc = make({**units.FULL, **(options or {})}, **{"reflux_ratio": q(2, "1"), "top_rate": q(50, "mol/s"), **own, **specs})
    for name in drop:
        doc["units"][0]["specs"].pop(name)
    return doc


@pytest.mark.parametrize("kind", sorted(COLUMNS))
def test_column_given_by_its_other_end(kind):
    """Boil-up ratio, reboiler duty and bottom rate of a solved column, given back, must give the same column."""
    base, states = solve(column(kind), 1e-5)
    pairs = [("boilup_ratio", "1", base["boilup_ratio"], "reflux_ratio"), ("reboiler_duty", "W", base["reboiler_duty"], "reflux_ratio"), ("bottom_rate", "mol/s", states["bottom"]["molar_flow"]["value"], "top_rate")]
    for name, unit, value, instead in pairs:
        again, out = solve(column(kind, drop=(instead,), **{name: q(value, unit)}), 1e-5)
        for got in ("reflux_ratio", "reboiler_duty", "condenser_duty"):
            assert again[got] == pytest.approx(base[got], rel=1e-4), (name, got)
        assert at(out["bottom"]) == pytest.approx(at(states["bottom"]), abs=0.01), name


@pytest.mark.parametrize("kind", sorted(COLUMNS))
def test_column_pressure_heat_loss_and_temperatures(kind):
    N = 12 if kind == "reactive_column" else 20
    values, out = solve(column(kind, pressure=q(1.05e5, "Pa"), stage_pressure_drop=q(300, "Pa")), 1e-5)
    assert values["column_pressure_drop"] == pytest.approx(300 * (N - 1)) and at(out["top"], "pressure") == pytest.approx(1.05e5) and at(out["bottom"], "pressure") == pytest.approx(1.05e5 + 300 * (N - 1))
    base, _ = solve(column(kind), 1e-5)
    lossy, _ = solve(column(kind, stage_heat_loss=q(5e4, "W")), 1e-5)  # of all stages together
    assert lossy["duty"] == pytest.approx(-5e4, rel=1e-3) and lossy["reboiler_duty"] > base["reboiler_duty"]


def absorber(kind, **specs):
    """Acetone from nitrogen into water, eight stages without condenser and reboiler."""
    doc = rate_stage.acetone(**specs)
    doc["units"][0]["type"] = kind
    if kind != "rate_based_column":
        doc["units"][0]["specs"].pop("column_diameter")
    if kind == "reactive_column":  # made-up reaction that keeps the mass and does not run
        doc["units"][0]["options"] = {"phase": "liquid", "reactions": [{"stoichiometry": {"ac": -1, "w": 58.0791 / 18.01528}, "k0": 1e-30, "Ea": 0, "orders": {"ac": 1}}]}
        doc["units"][0]["specs"].update(first_reactive_stage=q(2, "1"), last_reactive_stage=q(7, "1"), stage_holdup=q(0.01, "m3"))
    return doc


@pytest.mark.parametrize("kind", sorted(COLUMNS))
def test_column_at_given_temperatures(kind):
    """Even steps from the top to the bottom; the heat that keeps them is the duty, so the balance closes with it."""
    values, _ = solve(absorber(kind, temperature=q(290, "K"), bottom_temperature=q(304, "K")), 1e-5)
    result = simulate(absorber(kind, temperature=q(290, "K"), bottom_temperature=q(304, "K")))
    assert result["document"]["results"]["profiles"]["U"]["series"]["temperature"]["values"] == pytest.approx([290 + 2 * k for k in range(8)], abs=1e-6)
    free, out = solve(absorber(kind), 1e-5)
    assert values["duty"] != pytest.approx(0, abs=100) and abs(free["duty"]) < 1


TRAYS = {"weir_height": 0.08, "hole_area_fraction": 0.07, "downcomer_area_fraction": 0.2, "tray_spacing": 0.45}
PACKED = {"packing_area": 250.0, "voidage": 0.80, "packing_c1": 1000.0, "packing_c2": 3.0, "packing_c3": 0.6, "stage_packing_height": 0.7}
RINGS = {"packing_area": 190.0, "voidage": 0.71, "packing_c1": 48.0, "packing_c2": 8.0, "packing_c3": 2.0, "stage_packing_height": 0.5}  # Stichlmair et al.: 25 mm ceramic rings


def with_internals(kind, trays, geometry):
    """(pressure of every stage, highest share of flooding, warnings) and the same from the hydraulics tool on the solved profile."""
    unit = {"voidage": "1", "packing_area": "1/m", "stage_packing_height": "m", "weir_height": "m", "tray_spacing": "m", "tray_hole_diameter": "m"}
    options = {"pressure_profile": "calculated", "internals": "trays" if trays else "random"} if kind == "rate_based_column" else {"pressure_profile": "trays" if trays else "packing"}
    bore = 2.4 if trays else 3.2
    size = {"packing_size": q(0.025, "m")} if kind == "rate_based_column" and not trays else {}
    doc = column(kind, options, **{"column_diameter": q(bore, "m"), **size, **{k: q(v, unit.get(k, "1")) for k, v in geometry.items()}})
    result = simulate(doc)
    assert result["converged"], result["issues"]
    solved = result["document"]
    pressures = solved["results"]["profiles"]["U"]["series"]["pressure"]["values"]
    request = {"unit": "U", "internals": "trays" if trays else "packing", "diameter": bore}
    names = {"tray_hole_diameter": "hole_diameter", "packing_area": "specific_area", "packing_c1": "c1", "packing_c2": "c2", "packing_c3": "c3", "stage_packing_height": "hetp"}
    asked = copy.deepcopy(solved)
    asked["units"][0]["type"] = "distillation_column"  # the tool takes the profile of this column only
    tool = hydraulics(asked, {**request, **{names.get(k, k): v for k, v in geometry.items()}})
    assert tool["ok"], tool["issues"]
    drops = tool["columns"]["pressure_drop"]["values"] if trays else [g * geometry["stage_packing_height"] for g in tool["columns"]["pressure_gradient"]["values"]]
    return (pressures[-1] - pressures[0], solved["results"]["units"]["U"]["maximum_flooding"]["value"], {i["code"] for i in result["issues"]}), (sum(drops), max(tool["columns"]["flooding"]["values"]))


@pytest.mark.parametrize("kind", sorted(COLUMNS))
def test_column_tray_geometry(kind):
    """Each measure of the tray must reach the pressure drop and the flooding as it does in the hydraulics tool, which has its own tests.

    The tool takes the pressure of the top for the whole column: up to 5 % in the drop, and up to 8 % in the share of flooding, whose change is compared."""
    base, tool = with_internals(kind, True, {})
    for name, value in TRAYS.items():
        found, expected = with_internals(kind, True, {name: value})
        assert found[0] == pytest.approx(expected[0], rel=0.05) and found[1] == pytest.approx(expected[1], rel=0.08), name
        assert found[1] / base[1] == pytest.approx(expected[1] / tool[1], rel=0.015), name
        assert max(abs(a / b - 1) for a, b in zip(found, base[:2])) > 0.08, name
    # 30 mm more liquid on every tray, 770 to 960 kg/m³
    stages = 10 if kind == "reactive_column" else 18
    higher, _ = with_internals(kind, True, {"weir_height": 0.08})
    assert 770 < (higher[0] - base[0]) / (stages * G * 0.03) < 960
    # wide holes weep first; they change nothing else
    wide, narrow = (with_internals(kind, True, {"tray_hole_diameter": d, "hole_area_fraction": 0.07})[0] for d in (0.0254, 0.003))
    assert "tray_weeping" in wide[2] and "tray_weeping" not in narrow[2]
    if kind != "rate_based_column":
        assert wide[:2] == pytest.approx(narrow[:2], rel=1e-9)


@pytest.mark.parametrize("height", [0.3, 1.0, 4.0])
def test_high_slices_of_a_packing(height):
    """The mean of both ends had no solution above two transfer units per slice; a component that a phase loses now counts with its logarithmic mean."""
    kind = {k: q(v, u) for (k, v), u in zip(RINGS.items(), ("1/m", "1", "1", "1", "1", "m"))}
    _, out = solve(column("rate_based_column", {"internals": "random"}, **{**kind, "column_diameter": q(3.2, "m"), "packing_size": q(0.025, "m"), "stage_packing_height": q(height, "m")}), 1e-5)
    toluene = out["top"]["mole_fractions"]["toluene"]
    assert (2e-3 < toluene < 5e-3) if height == 0.3 else 0 < toluene < 1e-5


@pytest.mark.parametrize("kind", ["rate_based_column", "reactive_column"])
def test_column_packing_constants(kind):
    base, tool = with_internals(kind, False, RINGS)
    for name, value in PACKED.items():
        found, expected = with_internals(kind, False, {**RINGS, name: value})
        assert found[0] == pytest.approx(expected[0], rel=0.05) and found[1] == pytest.approx(expected[1], rel=0.08), name
        assert found[1] / base[1] == pytest.approx(expected[1] / tool[1], rel=0.015), name
        assert max(abs(a / b - 1) for a, b in zip(found, base[:2])) > 0.04, name


def test_reactive_column_catalyst_density_and_third_feed():
    """A rate per kg of catalyst times its density is the rate per m³; a feed in two halves on the same stage is the whole feed."""
    base, states = solve(column("reactive_column"), 1e-5)
    doc = copy.deepcopy(column("reactive_column", catalyst_density=q(800, "kg/m3")))
    law = doc["units"][0]["options"]["reactions"][0]
    law["per"] = "catalyst_mass"
    for part in (law, *(law[k] for k in ("reverse",) if isinstance(law.get(k), dict) and "k0" in law[k])):
        part["k0"] /= 800
    mass, _ = solve(doc, 1e-5)
    assert mass["extent_1"] == pytest.approx(base["extent_1"], rel=1e-8)
    doc = column("reactive_column", feed_stage_in3=q(9, "1"))
    second = next(s for s in doc["streams"] if s["to"]["port"] == "in2")
    third = copy.deepcopy(second)
    third["id"], third["to"]["port"], third["from"]["unit"] = "third", "in3", "FEED2"
    doc["units"].append({"id": "FEED2", "type": "feed"})
    for s in (second, third):
        s["state"]["molar_flow"]["value"] /= 2
    doc["streams"].append(third)
    halves, out = solve(doc, 1e-5)
    assert halves["extent_1"] == pytest.approx(base["extent_1"], rel=1e-8) and at(out["top"]) == pytest.approx(at(states["top"]), abs=1e-6)
    less, _ = solve(column("reactive_column", murphree_efficiency=q(0.6, "1")), 1e-5)
    assert less["extent_1"] < base["extent_1"]


# ---- the first units: outlet pressure given in each way

ISOMERS = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 1e6, "Ea": 60000, "orders": {"nbutane": 1}}
REFORMING = [*gibbs.WGS, {"id": "ch4", "name": "methane", "cas": "74-82-8"}]
STEAM_REFORMING = {"stoichiometry": {"ch4": -1, "h2o": -1, "co": 1, "h2": 3}}
OLDER = {
    "absorber": lambda: contact.contactor("absorber", 3), "stripper": lambda: contact.contactor("stripper", 3), "liquid_liquid_extractor": lambda: contact.extractor(3, ternary=True),
    "cstr": lambda: kinetic.reactor_doc("cstr", {"temperature": q(400, "K"), "volume": q(0.05, "m3")}, [ISOMERS]),
    "pfr": lambda: kinetic.reactor_doc("pfr", {"temperature": q(400, "K"), "volume": q(0.05, "m3")}, [ISOMERS]),
    "equilibrium_reactor": lambda: gibbs.doc(REFORMING, [STEAM_REFORMING], {"ch4": 0.25, "h2o": 0.75}, {"temperature": q(900, "K")}, T=900, P=2e5),
    "gibbs_reactor": lambda: gibbs.gibbs_doc(REFORMING, {"ch4": 0.25, "h2o": 0.75}, 900, P=2e5),
    "decanter": lambda: liquids.separation("decanter", "UNIFAC", {"butanol": 0.25, "water": 0.75}, temperature=298.15, pressure=2e5),
    "three_phase_flash": lambda: liquids.separation("three_phase_flash", "UNIFAC", {"butanol": 0.25, "water": 0.75}, temperature=381.0, pressure=2e5),
    **{kind: lambda kind=kind: one_unit({"id": "U", "type": kind, "specs": {}}, N2, {"in": st(400, 2e5, 10, {"n2": 1})}, ["out"], "PR") for kind in ("compressor", "polytropic_compressor", "multistage_compressor", "expander")},
}
STAGED = {"number_of_stages": q(2, "1"), "intercool_temperature": q(320, "K")}


def given(kind, feed=None, **pressures):
    doc = copy.deepcopy(OLDER[kind]())
    unit = next(u for u in doc["units"] if u["type"] == kind)
    for name in ("pressure", "pressure_drop"):
        unit["specs"].pop(name, None)
    unit["specs"].update({k: q(v, "Pa") for k, v in pressures.items()}, **(STAGED if kind == "multistage_compressor" else {}))
    for s in doc["streams"]:
        if feed and "state" in s:
            s["state"]["pressure"] = q(feed, "Pa")
    result = simulate(doc)
    assert result["converged"], result["issues"]
    found = result["document"]["results"]
    balance = found["balance"]["units"][unit["id"]]
    assert abs(balance["mass_error"]["value"]) < 1e-8 and abs(balance.get("energy_error", {"value": 0.0})["value"]) < 1e-3
    return found["units"][unit["id"]], [found["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == unit["id"]]


def same(one, other, tolerance=1e-9):
    for a, b in zip(one, other, strict=True):
        assert at(a, "pressure") == pytest.approx(at(b, "pressure"), rel=1e-12) and at(a, "molar_flow") == pytest.approx(at(b, "molar_flow"), rel=tolerance)
        assert at(a) == pytest.approx(at(b), rel=tolerance) and a.get("mole_fractions", {}) == pytest.approx(b.get("mole_fractions", {}), abs=tolerance)


@pytest.mark.parametrize("kind", ["absorber", "stripper", "liquid_liquid_extractor", "cstr", "pfr", "equilibrium_reactor", "gibbs_reactor", "decanter", "three_phase_flash"])
def test_pressure_of_a_unit_is_the_pressure_of_its_products(kind):
    """A unit at a given temperature works at its outlet pressure: feeds that already have it, and a drop that leads to it, give the same products."""
    own = 1e5 if kind == "liquid_liquid_extractor" else 1.5e5 if kind in ("absorber", "stripper") else 2e5
    lower = 0.8 * own
    _, asked = given(kind, pressure=lower)
    _, fed = given(kind, feed=lower, **({"pressure_drop": 0.0} if kind == "three_phase_flash" else {}))
    same(asked, fed, 1e-7)
    assert all(at(s, "pressure") == pytest.approx(lower) for s in asked)
    if kind not in ("absorber", "stripper", "liquid_liquid_extractor"):
        same(asked, given(kind, pressure_drop=own - lower)[1])
    if kind not in ("decanter", "liquid_liquid_extractor"):  # the liquids hardly notice it; gases do
        before = given(kind, pressure=own)[1]
        assert any(abs(at(a, "molar_flow") - at(b, "molar_flow")) > 1e-4 or a.get("mole_fractions") != pytest.approx(b.get("mole_fractions"), abs=1e-4) for a, b in zip(asked, before))


@pytest.mark.parametrize("specs", [{"temperature": q(1100.0, "K")}, {"duty": q(5e5, "W")}])
def test_yield_reactor_pressures(specs):
    """The yields do not depend on it, and an ideal gas keeps its temperature."""
    base, a, b = (yields.crack(yields.ethane_yields(0.6), **specs, **more)["document"]["results"]["streams"]["S_out"] for more in ({}, {"pressure": q(1.4e5, "Pa")}, {"pressure_drop": q(0.6e5, "Pa")}))
    assert at(a, "pressure") == at(b, "pressure") == pytest.approx(1.4e5) and at(a) == at(b) == pytest.approx(at(base), abs=0.1)
    assert a["mole_fractions"] == pytest.approx(base["mole_fractions"])


@pytest.mark.parametrize("kind, names, target", [("compressor", ("pressure_increase",), 5e5), ("polytropic_compressor", ("pressure_increase",), 5e5), ("multistage_compressor", ("pressure_increase",), 5e5), ("expander", ("pressure_drop",), 1.2e5)])
def test_machine_given_by_its_difference(kind, names, target):
    (plain, out), (other, again) = given(kind, pressure=target), given(kind, **{names[0]: abs(target - 2e5)})
    same(out, again, 1e-12)
    assert plain["power"]["value"] == other["power"]["value"]
    assert plain["power"]["value"] > 0 and (at(out[0]) < 400) == (kind != "compressor" and kind != "polytropic_compressor")  # the last stage of two starts at 320 K


def test_mixer_and_air_cooler_pressure():
    """The mixer lets ideal gases down without a change of temperature; the cooler takes the pressure or the drop."""
    feeds = {"in1": st(350, 3e5, 10, {"n2": 1}), "in2": st(350, 2e5, 5, {"n2": 1})}
    lowest, asked = (solve(one_unit({"id": "U", "type": "mixer", "specs": specs}, N2, feeds, ["out"], "IDEAL"))[1]["out"] for specs in ({}, {"pressure": q(1.5e5, "Pa")}))
    assert at(lowest, "pressure") == 2e5 and at(asked, "pressure") == 1.5e5 and at(asked) == pytest.approx(350, abs=1e-6)
    a, b = (air.solved(air.cooler({"temperature": q(330, "K"), **more}))["results"] for more in ({"pressure": q(1.3e5, "Pa")}, {"pressure_drop": q(0.2e5, "Pa")}))
    assert at(a["streams"]["OUT0"], "pressure") == 1.3e5 and a["streams"]["OUT0"] == b["streams"]["OUT0"] and a["units"]["AC"]["duty"] == b["units"]["AC"]["duty"]


def test_air_cooler_process_film():
    """1/U = 1/h_process + the rest of the resistance, which stays: areas per duty of two coolers on the same air."""
    found = [simulate(air.cooler({"temperature": q(330, "K"), "process_coefficient": q(h, "W/m2/K")}))["document"]["results"]["units"]["AC"] for h in (1000, 200, 100)]
    a, b, c = (1 / v["u_overall"]["value"] for v in found)
    assert (b - a, c - b) == pytest.approx((1 / 200 - 1 / 1000, 1 / 100 - 1 / 200), rel=0.02)
