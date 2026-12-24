"""Gas permeation, staged membranes and reverse osmosis on the flowsheet (T450 to T452, T667 to T669).

Worked examples of Geankoplis, Transport Processes and Unit Operations (3rd ed.), ch. 13, with the answers of the FOSSEE textbook
companion; the two-stage plant that Alabid and Dinca calculated with CHEMCAD; a measured brackish-water plant (Al-Obaidi et al.)."""

import json
import math
import random
from pathlib import Path

import pytest

from opd_engine.runtime import simulate
from opd_engine.separation import module
from test_units_t09 import one_unit, q, st

ROOT = Path(__file__).resolve().parents[2]
AIR = [{"id": "o2", "name": "Oxygen", "cas": "7782-44-7"}, {"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}]
BIOGAS = [{"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9"}, {"id": "ch4", "name": "Methane", "cas": "74-82-8"}]
SALT = [{"id": "w", "name": "Water", "cas": "7732-18-5"}, {"id": "s", "name": "Sodium chloride", "cas": "7647-14-5"}]
CMHG, MOL = 1333.2237, 1 / 22414  # Pa; mol per cm³ at 0 °C and 1 atm
ATM = 101325.0
R = 8.314462618


def permeance(coefficient, thickness):
    """cm³(STP) cm/(s cm² cmHg) and cm to mol/(m² s Pa)."""
    return coefficient / thickness * MOL * 1e4 / CMHG


def gas(area=None, cut=None, flow="counter", feed=None, comps=AIR, permeances=None, permeate=25331.0, package="PR", outlets=("permeate", "retentate"), **specs):
    size = {"membrane_area": q(area, "m2")} if area else {"stage_cut": q(cut or 0.2, "1")}
    return one_unit({"id": "U", "type": "gas_membrane", "specs": {**size, "permeate_pressure": q(permeate, "Pa"), **specs},
                     "options": {"flow_pattern": flow, "permeances": permeances or {"o2": 6.6e-9, "n2": 6.6e-10}}}, comps, {"in": feed or st(300, 2.5e5, 40, {"o2": 0.209, "n2": 0.791})}, list(outlets), package)


def osmosis(area=None, recovery=None, P=9.22 * ATM, salt=0.997, water=42 / 3600, options=None, **specs):
    n = water * 997 / 0.01801528
    s = water * salt * 1000 / 58.443
    size = {"membrane_area": q(area, "m2")} if area else {"recovery": q(recovery or 0.5, "1")}
    return one_unit({"id": "U", "type": "reverse_osmosis", "specs": {**size, "water_permeability": q(9.6203e-7 / ATM, "m/s/Pa"), **specs},
                     "options": {"solvent": "w", "solute_permeability": {"s": 1.61277e-7}, "ions": {"s": 2}, **(options or {})}}, SALT,
                    {"in": st(298.15, P, n + s, {"w": n / (n + s), "s": s / (n + s)})}, ["permeate", "concentrate"], "IDEAL")


EXAMPLES = {"gas_membrane": gas, "reverse_osmosis": osmosis}


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    assert abs(results["balance"]["units"]["U"]["mass_error"]["value"]) < 1e-9 and abs(results["balance"]["units"]["U"].get("energy_error", {"value": 0})["value"]) < 1e-6
    return ({k: v["value"] for k, v in results["units"]["U"].items()}, {s["from"]["port"]: results["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == "U"}, {i["code"] for i in result["issues"]})


def x(states, port, c):
    return states[port]["mole_fractions"].get(c, 0.0)


# ---- gas membrane against the textbook


def test_three_components_in_a_mixed_cell():
    """Geankoplis, example 13.5-1: permeate 0.4553, 0.4503, 0.0944; retentate 0.1816, 0.5832, 0.2352; 3.5418e6 cm²."""
    feed = 1e4 * MOL
    flows = [feed * z for z in (0.25, 0.55, 0.20)]
    perm = [permeance(p, 2.54e-3) for p in (200e-10, 50e-10, 25e-10)]
    out = module(flows, perm, 3.5418e2, 300 * CMHG, 30 * CMHG, "mixed")["permeate"]
    assert sum(out) / feed == pytest.approx(0.25, rel=2e-3)
    assert [v / sum(out) for v in out] == pytest.approx([0.4553, 0.4503, 0.0944], abs=1e-3)
    kept = [f - v for f, v in zip(flows, out)]
    assert [v / sum(kept) for v in kept] == pytest.approx([0.1816, 0.5832, 0.2352], abs=1e-3)


@pytest.mark.parametrize(("flow", "y", "x_out", "area"), [("mixed", 0.5068, 0.1345, 3.231e4), ("cross", 0.569, 0.1190, 2.9135e4)])
def test_oxygen_from_air(flow, y, x_out, area):
    """Geankoplis, examples 13.4-2 (complete mixing) and 13.6-1 (cross flow, integrated by hand in five steps)."""
    feed = st(300, 190 * CMHG, 1e6 * MOL, {"o2": 0.209, "n2": 0.791})
    values, states, _ = solved(gas(cut=0.2, flow=flow, feed=feed, permeate=19 * CMHG, permeances={"o2": permeance(500e-10, 2.54e-3), "n2": permeance(50e-10, 2.54e-3)}))
    assert x(states, "permeate", "o2") == pytest.approx(y, abs=0.0015)
    assert x(states, "retentate", "o2") == pytest.approx(x_out, abs=0.0005)
    assert values["membrane_area"] == pytest.approx(area, rel=0.004)


def test_minimum_reject():
    """Geankoplis, example 13.4-3: the leanest reject in a mixed cell, 0.1932 and 0.28 for feeds of 0.50 and 0.65; with a huge area
    everything passes, so a feed above it comes down to it as the cut nears one."""
    perm = [permeance(50e-10, 2.54e-3), permeance(5e-10, 2.54e-3)]
    for x_feed, least in ((0.50, 0.1932), (0.65, 0.28)):
        flows = [x_feed, 1 - x_feed]
        low, high = 1.0, 1e9
        for _ in range(200):
            area = math.sqrt(low * high)
            low, high = (area, high) if sum(module(flows, perm, area, 80 * CMHG, 20 * CMHG, "mixed")["permeate"]) < 0.9999 else (low, area)
        kept = [f - v for f, v in zip(flows, module(flows, perm, low, 80 * CMHG, 20 * CMHG, "mixed")["permeate"])]
        assert kept[0] / sum(kept) == pytest.approx(least, abs=1e-3)


def test_two_stage_plant_of_the_literature():
    """Alabid and Dinca, U.P.B. Sci. Bull. C 85 (4) (2023), figure 2 and table 2, calculated with CHEMCAD: 1000 and 20 GPU, 1.8 and 0.18 km², 8 and 4 bar."""
    doc = json.loads((ROOT / "examples" / "two-stage-co2-membranes.opd.json").read_text(encoding="utf-8"))
    result = simulate(doc)
    assert result["converged"], result["issues"]
    streams = result["document"]["results"]["streams"]
    flow = lambda s, c: streams[s]["molar_flow"]["value"] * streams[s]["mole_fractions"][c] * 3.6  # noqa: E731 — kmol/h
    assert flow("S9", "co2") == pytest.approx(15199, rel=0.005)  # captured CO2
    assert flow("S5", "co2") == pytest.approx(676, rel=0.03)
    assert flow("S5", "n2") == pytest.approx(96865, rel=0.002)
    assert flow("S6", "n2") == pytest.approx(26639, rel=0.002)
    assert flow("S2", "co2") == pytest.approx(30250, rel=0.08)  # recycle included
    assert abs(result["document"]["results"]["balance"]["overall"]["mass_error"]["value"]) < 1e-6


# ---- gas membrane against its own limits


def test_order_of_the_flow_patterns():
    rng = random.Random(0)
    for _ in range(12):
        feed = [rng.uniform(0.05, 1) for _ in range(3)]
        perm = [10 ** rng.uniform(-10, -8) for _ in range(3)]
        high, low = rng.uniform(4e5, 4e6), rng.uniform(2e4, 1.5e5)
        area = rng.uniform(0.1, 0.4) * sum(feed) / (sum(f * p for f, p in zip(feed, perm)) / sum(feed) * high)
        fast = perm.index(max(perm))
        got = {flow: module(feed, perm, area, high, low, flow)["permeate"] for flow in ("mixed", "parallel", "cross", "counter")}
        assert got["counter"][fast] >= got["cross"][fast] * (1 - 1e-6) >= got["parallel"][fast] * (1 - 2e-3)
        assert got["parallel"][fast] >= got["mixed"][fast] * (1 - 1e-6)
        twice = module([2 * f for f in feed], perm, 2 * area, high, low, "counter")["permeate"]
        assert twice == pytest.approx([2 * v for v in got["counter"]], rel=1e-6)


def test_one_component_and_vacuum_are_exact():
    # A pure gas permeates by Q A (P − p), and into a vacuum the retentate of cross flow follows Rayleigh: n1/n10 = (n2/n20)^(Q1/Q2).
    assert module([10.0], [1e-9], 100.0, 1e6, 1e5, "counter")["permeate"][0] == pytest.approx(1e-9 * 100 * 9e5, rel=1e-9)
    feed, perm = [4.0, 6.0], [5e-9, 1e-9]
    out = module(feed, perm, 1500, 1e6, 1e-3, "cross")["permeate"]
    left = [f - v for f, v in zip(feed, out)]
    assert math.log(left[0] / 4) / math.log(left[1] / 6) == pytest.approx(5, rel=0.03)


def test_rating_gives_the_design_back_and_heat_is_kept():
    values, states, _ = solved(gas(cut=0.35, feed=st(310, 4e6, 100, {"co2": 0.4, "ch4": 0.6}), comps=BIOGAS, permeances={"co2": 3.35e-8, "ch4": 1e-9}, permeate=1.2e5, pressure_drop=q(5e4, "Pa")))
    again, other, _ = solved(gas(area=values["membrane_area"], feed=st(310, 4e6, 100, {"co2": 0.4, "ch4": 0.6}), comps=BIOGAS, permeances={"co2": 3.35e-8, "ch4": 1e-9}, permeate=1.2e5, pressure_drop=q(5e4, "Pa")))
    assert again["stage_cut"] == pytest.approx(0.35, abs=1e-7)
    assert states["retentate"]["pressure"]["value"] == 4e6 - 5e4 and states["permeate"]["pressure"]["value"] == 1.2e5
    assert states["permeate"]["temperature"]["value"] == pytest.approx(states["retentate"]["temperature"]["value"], abs=1e-9)
    assert 290 < values["temperature"] < 308  # CO2 cools as it expands


def test_pressure_drop_in_the_fibres():
    """The profile against a marching solution written here, for a pure gas: d(P²)/dz = 256 µ R T V/(π d⁴ n)."""
    sizes = {"fibre_inner_diameter": q(2e-4, "m"), "fibre_outer_diameter": q(4e-4, "m"), "fibre_length": q(2.0, "m")}
    feed = st(300, 1e6, 50, {"n2": 1, "o2": 0})
    values, _, issues = solved(gas(area=5000, feed=feed, permeances={"n2": 5e-9, "o2": 1e-9}, permeate=1e5, **sizes))
    count = values["fibres"]
    assert count == pytest.approx(5000 / (math.pi * 4e-4 * 2.0))
    # shoot for the pressure at the closed end
    mu = 1.79e-5  # nitrogen at 300 K, NIST

    def outlet(closed, n=4000):
        square, V, dz = closed**2, 0.0, 2.0 / n
        for _ in range(n):
            V += 5e-9 * math.pi * 4e-4 * count * dz * (1e6 - math.sqrt(square))
            square -= 256 * mu * R * 300 * V / (math.pi * (2e-4) ** 4 * count) * dz
            if square <= 0:
                return 0.0, V
        return math.sqrt(square), V
    low, high = 1e5, 5e5
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if outlet(mid)[0] < 1e5 else (low, mid)
    assert values["bore_drop"] == pytest.approx(mid - 1e5, rel=0.02)
    assert values["stage_cut"] * 50 == pytest.approx(outlet(mid)[1], rel=2e-3)
    assert ("membrane_bore_drop" in issues) == (values["bore_drop"] > 1e4)
    wide, *_ = solved(gas(area=5000, feed=feed, permeances={"n2": 5e-9, "o2": 1e-9}, permeate=1e5, **{**sizes, "fibre_inner_diameter": q(3.9e-4, "m")}))
    assert 8 < values["bore_drop"] / wide["bore_drop"] < 14.5  # (3.9/2)^4 = 14.5, less because the drop also slows the flow


def test_gas_membrane_problems():
    cases = [(gas(permeate=3e5), "membrane_pressures"), (gas(permeances={"o2": 1e-9}), "component_value"), (gas(permeances={"o2": 0, "n2": 0}), "membrane_permeance"),
             (gas(cut=0.5, permeances={"o2": 1e-9, "n2": 0}), "membrane_cut"), (gas(fibre_length=q(1, "m")), "membrane_fibre"), (gas(area=1e9), "membrane_all_through"),
             (gas(permeances={"o2": -1, "n2": 1}), "out_of_range"), (gas(feed=st(80, 2.5e5, 40, {"o2": 0.209, "n2": 0.791})), "membrane_gas"),
             (gas(flow="cross", fibre_inner_diameter=q(1e-4, "m"), fibre_outer_diameter=q(2e-4, "m"), fibre_length=q(1, "m")), "membrane_fibre_flow"),
             (gas(fibre_inner_diameter=q(3e-4, "m"), fibre_outer_diameter=q(2e-4, "m"), fibre_length=q(1, "m")), "membrane_fibre_wall")]
    for doc, code in cases:
        assert code in {i["code"] for i in simulate(doc)["issues"]}, code


# ---- reverse osmosis (T452)


def test_flux_and_rejection_of_the_textbook():
    """Geankoplis, example 13.10-1: 2.5 kg/m³ NaCl, A 4.81e-4 kg/(s m² atm), B 4.42e-7 m/s, 27.2 atm: 1.2174e-2 kg/(s m²), rejection 0.965."""
    doc = osmosis(area=0.01, P=27.2 * ATM + ATM, salt=2.5, water=1e-3, options={"solute_permeability": {"s": 4.42e-7}}, water_permeability=q(4.81e-4 / 997 / ATM, "m/s/Pa"), osmotic_coefficient=q(0.94, "1"))
    values, _, _ = solved(doc)
    assert values["water_flux"] * 997 == pytest.approx(1.2174e-2, rel=0.003)
    assert values["salt_rejection"] == pytest.approx(0.965, abs=0.001)
    assert values["osmotic_pressure"] == pytest.approx(1.97 * ATM, rel=0.01)


def test_osmotic_pressure_of_sodium_chloride():
    """Geankoplis, example 13.9-1: 0.1 mol per kg of water at 25 °C, 4.88 atm by van 't Hoff; Pitzer's osmotic coefficient makes it real."""
    n = 0.1 * 0.01801528
    doc = one_unit({"id": "U", "type": "reverse_osmosis", "specs": {"membrane_area": q(0.1, "m2"), "water_permeability": q(1e-11, "m/s/Pa")}, "options": {"solvent": "w", "ions": {"s": 2}}}, SALT,
                   {"in": st(298.15, 3e6, 50, {"w": 1 / (1 + n), "s": n / (1 + n)})}, ["permeate", "concentrate"], "IDEAL")
    values, *_ = solved(doc)
    assert values["osmotic_pressure"] / ATM == pytest.approx(4.88, abs=0.01)


def test_measured_brackish_water_plant():
    """First pass of the Arab Potash Company plant (Al-Obaidi et al., Desalination 443 (2018) 272; tables 3 and 4): vessels 4:2 with six elements of
    37.2 m² each, 42 m³/h of 997 ppm at 9.22 atm. Measured recovery 70.08 % (70.0 to 70.2), rejection 95.466 % (95.4 to 95.7); the authors' model 70.056 and
    95.460 %. The pressure drop follows their equations; the film coefficient is the middle of their 1.0 to 1.3e-4 m/s."""
    def drop(flow, vessels):
        q_in = flow / vessels
        reynolds = 997 * 8.126e-4 * q_in / (8.6e-4 * 37.2 * 0.89e-3)
        speed = q_in / (37.2 * 8.6e-4 * 0.9058)
        return 6 * 7.38 * 997 * speed**2 / (2 * 8.126e-4 * reynolds**0.34)

    phi = 0.7994 * ATM / (2 * R * 298.15 * 1000 / 58.443)  # their π = 0.7994 C atm with C in kg/m³
    more = {"film_velocity": q(1.15e-4, "m/s"), "osmotic_coefficient": q(phi, "1")}
    first = drop(0.75 * 42 / 3600, 4)
    a, states, _ = solved(osmosis(area=24 * 37.2, pressure_drop=q(first, "Pa"), **more))
    feed = states["concentrate"]
    water = feed["molar_flow"]["value"] * feed["mole_fractions"]["w"] * 0.01801528 / 997
    salt = feed["molar_flow"]["value"] * feed["mole_fractions"]["s"] * 0.058443 / water
    b, last, _ = solved(osmosis(area=12 * 37.2, P=feed["pressure"]["value"], water=water, salt=salt, pressure_drop=q(drop(0.7 * water, 2), "Pa"), **more))
    made = [s["permeate"]["molar_flow"]["value"] * s["permeate"]["mole_fractions"]["w"] * 0.01801528 / 997 for s in (states, last)]
    slip = [s["permeate"]["molar_flow"]["value"] * s["permeate"]["mole_fractions"]["s"] * 0.058443 for s in (states, last)]
    assert sum(made) * 3600 / 42 == pytest.approx(0.7008, abs=0.02)
    assert 1 - sum(slip) / sum(made) / 0.997 == pytest.approx(0.95466, abs=0.005)


def test_no_film_no_salt_and_design_against_rating():
    # Salt that cannot pass and no film: J = A (ΔP − π) with π growing as the water leaves, so A a = ∫ dV/(ΔP − π0 V0/V).
    doc = osmosis(recovery=0.6, options={"solute_permeability": {"s": 0}}, P=2.5e6, salt=5.0)
    values, states, _ = solved(doc)
    # The feed is 42 m³/h at 1 atm, 997 kg/m³; the unit takes the volume of the water at the feed pressure, 997.30 kg/m³ in the model (IAPWS-95: 998.13).
    V0, dP, p0, A = 42 / 3600 * 997 / 997.30, 2.5e6 - ATM, values["osmotic_pressure"], 9.6203e-7 / ATM
    steps = 20000
    area = sum(V0 * 0.6 / steps / (A * (dP - p0 / (1 - 0.6 * (k + 0.5) / steps))) for k in range(steps))
    assert values["membrane_area"] == pytest.approx(area, rel=1e-4)
    assert values["salt_rejection"] == 1 and x(states, "permeate", "s") == 0
    again, *_ = solved(osmosis(area=values["membrane_area"], options={"solute_permeability": {"s": 0}}, P=2.5e6, salt=5.0))
    assert again["recovery"] == pytest.approx(0.6, abs=1e-9)
    # reversible work: the integral of the osmotic pressure over the permeate
    assert values["least_energy"] == pytest.approx(p0 / 0.6 * math.log(1 / 0.4))


def test_film_theory_at_the_inlet():
    values, *_ = solved(osmosis(area=1.0, P=5e6, salt=10.0, film_velocity=q(2e-5, "m/s"), options={"solute_permeability": {"s": 0}}))
    assert values["polarisation"] == pytest.approx(math.exp(values["first_flux"] / 2e-5), rel=1e-6)
    assert values["first_flux"] == pytest.approx(9.6203e-7 / ATM * (5e6 - ATM - values["osmotic_pressure"] * values["polarisation"]), rel=1e-6)


def test_pressure_work():
    values, states, _ = solved(osmosis(recovery=0.4, P=2e5, salt=35.0, feed_pressure=q(6e6, "Pa"), efficiency=q(0.8, "1"), recovery_efficiency=q(0.9, "1"), pressure_drop=q(1e5, "Pa")))
    volume = 42 / 3600
    assert values["pump_power"] == pytest.approx(volume * 5.8e6 / 0.8, rel=0.03)  # the salt adds a little volume
    assert values["recovered_power"] == pytest.approx(volume * 0.6 * (5.9e6 - ATM) * 0.9, rel=0.05)
    assert values["power"] == pytest.approx(values["pump_power"] - values["recovered_power"])
    assert values["specific_energy"] == pytest.approx(values["power"] / (volume * 0.4), rel=0.01)
    assert values["specific_energy"] > values["least_energy"]
    assert states["concentrate"]["pressure"]["value"] == ATM


def test_osmosis_problems():
    cases = [(osmosis(recovery=0.95, salt=35, P=4e6, options={"solute_permeability": {"s": 0}}), "osmosis_recovery"), (osmosis(area=1e7), "osmosis_dry"), (osmosis(area=10, salt=35, P=2e6, options={"solute_permeability": {"s": 0}}), "osmosis_no_flux"),
             (osmosis(P=1e5), "membrane_pressures"), (osmosis(options={"solvent": None}), "choose_component"), (osmosis(options={"solvent": "s"}), "osmosis_feed"), (osmosis(feed_pressure=q(2e5, "Pa")), "out_of_range")]
    for doc, code in cases:
        assert code in {i["code"] for i in simulate(doc)["issues"]}, code
