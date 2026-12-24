"""Exergy, water, carbon, waste, emissions, storage tanks, relief areas, vessels, alarms and plant data (T977 to T989).

The references are published targets and tables, sums by hand, and second programs: a linear programme for the reuse of
water, a search for the choked nozzle, integrals of the profile of a vessel head.
"""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.integrate import quad  # noqa: E402
from scipy.optimize import linprog, minimize_scalar  # noqa: E402

import test_alarms  # noqa: E402
import test_emissions  # noqa: E402
import test_exergy  # noqa: E402
import test_footprint  # noqa: E402
import test_green_metrics  # noqa: E402
import test_plant_data  # noqa: E402
import test_safety  # noqa: E402
import test_waste  # noqa: E402
from opd_engine.alarms import alarms  # noqa: E402
from opd_engine.emission_factors import find_factors  # noqa: E402
from opd_engine.emissions import emissions  # noqa: E402
from opd_engine.green_metrics import green_metrics  # noqa: E402
from opd_engine.pressure_vessel import head_volume, pressure_vessel  # noqa: E402
from opd_engine.runtime import footprint, simulate  # noqa: E402
from opd_engine.sankey import sankey  # noqa: E402
from opd_engine.waste import waste  # noqa: E402
from opd_engine.water import water_targets  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ATM, R = 101325.0, 8.314462618


def example(name):
    out = simulate(json.loads((EXAMPLES / f"{name}.opd.json").read_text(encoding="utf-8")))
    assert out["converged"]
    return out["document"]


# ---------------------------------------------------------------- exergy (T980, T981)

#: Reference environment of Szargut, Valero, Stanek and Valero (2005), exergoecology.com: partial pressures in kPa and
#: standard chemical exergies of the elements in kJ/mol.
AIR = {"N2": 75.8, "O2": 20.4, "CO2": 3.35e-2, "Ar": 0.906}
VAPOUR = 2.20
ELEMENTS = {"N2": 0.72, "O2": 3.97, "H2": 236.10, "C": 410.25}
MORE = {"H2": "1333-74-0", "CO": "630-08-0", "CH4": "74-82-8"}


@pytest.fixture(scope="module")
def szargut():
    """The engine shares out the whole pressure P0, while the published pressures add up to 99.31 kPa. Both answers are compared
    at the published pressures: RT0 ln(p_engine / p_published) is added for each mole of a gas taken from or given to the air."""
    test_exergy.CAS.update(MORE)
    total = sum(AIR.values())
    doc = test_exergy.document({g: test_exergy.state({g: 1}) for g in ("N2", "O2", "CO2", "H2", "CO", "CH4")})
    r = test_exergy.run(doc, {"dry_air_mole_fractions": {g: p / total for g, p in AIR.items()}, "relative_humidity": VAPOUR / 3.169})
    p = r["environment"]["partial_pressures"]
    shift = {g: R * 298.15 / 1000 * math.log(p[g] / (1000 * (VAPOUR if g == "H2O" else AIR[g]))) for g in p}
    return {g: r["streams"][g]["chemical"]["molar"]["value"] / 1000 for g in r["streams"]}, shift


def test_chemical_exergies_of_the_elements(szargut):
    value, shift = szargut
    assert value["N2"] + shift["N2"] == pytest.approx(ELEMENTS["N2"], abs=0.01)
    assert value["O2"] + shift["O2"] == pytest.approx(ELEMENTS["O2"], abs=0.01)
    # H2 + 1/2 O2 -> H2O: the oxygen is taken from the air, the steam goes to it
    assert value["H2"] - shift["O2"] / 2 + shift["H2O"] == pytest.approx(ELEMENTS["H2"], abs=0.1)


@pytest.mark.parametrize("gas, formation, atoms, limit", [
    ("CO2", -394.4, {"C": 1, "O2": 1}, 0.6), ("CO", -137.2, {"C": 1, "O2": 0.5}, 0.6), ("CH4", -50.8, {"C": 1, "H2": 2}, 0.6)])
def test_chemical_exergies_from_the_published_elements(szargut, gas, formation, atoms, limit):
    """Exergy = ΔfG° + Σ exergies of the elements. ΔfG° in kJ/mol from NIST-JANAF (298.15 K, one decimal)."""
    value, shift = szargut
    burned = {"CO2": 0.0, "CO": 0.5, "CH4": 2.0}[gas]
    ours = value[gas] - burned * shift["O2"] + shift["CO2"] + (2 * shift["H2O"] if gas == "CH4" else 0)
    assert ours == pytest.approx(formation + sum(n * ELEMENTS[e] for e, n in atoms.items()), abs=limit)


def test_exergy_does_not_depend_on_the_size_or_the_order():
    a = test_exergy.document({"S": test_exergy.state({"N2": 0.7, "O2": 0.3}, T=500, P=3 * ATM, flow=1)}, ["N2", "O2"])
    b = test_exergy.document({"S": test_exergy.state({"O2": 0.3, "N2": 0.7}, T=500, P=3 * ATM, flow=7)}, ["O2", "N2"])
    x, y = (test_exergy.run(d)["streams"]["S"] for d in (a, b))
    for part in ("physical", "chemical", "total"):
        assert y[part]["molar"]["value"] == pytest.approx(x[part]["molar"]["value"], rel=1e-9)
        assert y[part]["flow"]["value"] == pytest.approx(7 * x[part]["flow"]["value"], rel=1e-9)


@pytest.mark.parametrize("name", ["hda-recycle-loop", "water-gas-shift-equilibrium", "toluene-cooler-shell-and-tube"])
def test_exergy_is_never_made(name):
    """Second law in every unit of a solved plant: destruction is not negative, and the parts add up to what came in."""
    r = test_exergy.exergy_balance(example(name), {})
    units = [u for u in r["units"].values() if u["destruction"]]
    assert r["ok"] and units
    assert all(u["destruction"]["value"] > -1.0 for u in units)
    if r["complete"]:
        assert r["totals"]["residual"]["value"] == pytest.approx(0, abs=1e-5 * r["totals"]["exergy_in"]["value"])


# ---------------------------------------------------------------- water (T982)

#: Limiting inlet and outlet in ppm and load in g/h; published targets in t/h and ppm (fresh water, regenerated water, pinch).
FENG = [(0, 80, 6800), (20, 80, 900), (20, 40, 1300), (70, 100, 950), (70, 80, 1050), (70, 130, 2000)]
KUO = [(0, 200, 8000), (100, 200, 5000), (100, 400, 9000), (300, 400, 6000), (400, 600, 8000)]
#: Mann and Liu's petrochemical plant: water into and out of five users, t/d and ppm.
MANN = [(360, 6.0, 630, 322.7), (1201, 6.4, 188, 15.2), (1374, 2.1, 261, 10.8), (60, 20.0, 60, 218.0), (42, 0.0, 42, 3.0)]


@pytest.mark.parametrize("rows, clean, fresh, regenerated, pinch", [(FENG, 10, 85, 55.71, 80), (KUO, 20, 40, 44.44, 200)], ids=["Feng 2007", "Kuo and Smith 1998"])
def test_published_targets_with_regeneration(rows, clean, fresh, regenerated, pinch):
    """Chem. Eng. Trans. 45 (2015) (aidic.it/cet/15/45/039.pdf), tables 1 and 2, for two examples of the literature."""
    r = water_targets({"operations": [{"load": m / 3.6e6, "inlet_max": a / 1e6, "outlet_max": b / 1e6} for a, b, m in rows],
                       "regeneration_concentration": clean / 1e6})["regeneration_reuse"]
    assert r["fresh_water"] * 3.6 == pytest.approx(fresh, abs=0.005)
    assert r["regenerated_water"] * 3.6 == pytest.approx(regenerated, abs=0.005)
    assert r["regeneration_pinch_concentration"] * 1e6 == pytest.approx(pinch)


def fixed_flows(rows, **more):
    return water_targets({"sinks": [{"flow": a, "concentration": b / 1e6} for a, b, _, _ in rows],
                          "sources": [{"flow": a, "concentration": b / 1e6} for _, _, a, b in rows], **more})


@pytest.mark.parametrize("clean, fresh, regenerated, waste_water", [(2, 1856, 658.75, 0), (20, 2139.5, 406.47, 283)])
def test_published_targets_of_a_petrochemical_plant(clean, fresh, regenerated, waste_water):
    """Chem. Eng. Trans. 45 (2015) (aidic.it/cet/15/45/010.pdf): five users that also lose water. 2 ppm gives no waste water at all."""
    r = fixed_flows(MANN, regeneration_concentration=clean / 1e6)["regeneration_reuse"]
    assert r["fresh_water"] == pytest.approx(fresh, abs=0.05)
    assert r["regenerated_water"] == pytest.approx(regenerated, abs=0.01)
    assert r["wastewater"] == pytest.approx(waste_water, abs=0.6)  # printed without decimals


def least_fresh_water(rows):
    """Linear programme: who sends how much to whom. Unknown flows from every source to every sink, plus fresh water to every sink."""
    n = len(rows)
    cost = np.concatenate([np.zeros(n * n), np.ones(n)])
    fill = np.zeros((n, n * n + n))
    use, quality = np.zeros((n, n * n + n)), np.zeros((n, n * n + n))
    for source in range(n):
        for sink in range(n):
            k = source * n + sink
            fill[sink, k] = use[source, k] = 1
            quality[sink, k] = rows[source][3]
    fill[:, n * n:] = np.eye(n)
    sinks, sources = [r[0] for r in rows], [r[2] for r in rows]
    answer = linprog(cost, A_ub=np.vstack([use, quality]), b_ub=[*sources, *(r[0] * r[1] for r in rows)], A_eq=fill, b_eq=sinks)
    assert answer.status == 0
    return answer.fun


def test_reuse_against_a_linear_programme():
    rng = random.Random(4)
    cases = [MANN] + [[(rng.uniform(5, 100), rng.uniform(0, 200), rng.uniform(5, 100), rng.uniform(20, 600)) for _ in range(rng.randint(2, 6))] for _ in range(25)]
    for rows in cases:
        assert fixed_flows(rows)["direct_reuse"]["fresh_water"] == pytest.approx(least_fresh_water(rows), rel=1e-6, abs=1e-6)


def test_targets_in_other_units_and_another_order():
    rows = KUO[::-1]
    a, b = (water_targets({"operations": [{"load": f * m / 3.6e6, "inlet_max": i / 1e6, "outlet_max": o / 1e6} for i, o, m in part]})["direct_reuse"]
            for part, f in ((KUO, 1), (rows, 24)))
    assert b["fresh_water"] == pytest.approx(24 * a["fresh_water"], rel=1e-12) and b["pinch_concentration"] == a["pinch_concentration"]


# ---------------------------------------------------------------- carbon (T983), metrics (T984), Sankey (T985)

def test_twice_the_plant_has_twice_the_footprint_and_the_same_intensity():
    request = {"feeds": {"FEED": 0.4}, "outlets": {"P1": "burned"}}
    a = footprint(test_footprint.plant(test_footprint.METHANE, ({"methane": 0.6, "co2": 0.4}, 3.0)), request)
    doc = test_footprint.plant(test_footprint.METHANE, ({"methane": 0.6, "co2": 0.4}, 3.0))
    for s in doc["results"]["streams"].values():
        s["molar_flow"]["value"] *= 2
    b = footprint(doc, request)
    c = footprint(doc, {**request, "operating_time": 4000 * 3600})
    assert b["totals"]["co2e"]["value"] == pytest.approx(2 * a["totals"]["co2e"]["value"], rel=1e-12)
    assert c["totals"]["co2e"]["value"] == pytest.approx(a["totals"]["co2e"]["value"], rel=1e-12)
    for r in (b, c):
        assert r["totals"]["intensity"]["value"] == pytest.approx(a["totals"]["intensity"]["value"], rel=1e-12)


def test_nitrous_oxide_and_methane_in_a_vent():
    """GWP of 100 years in IPCC AR6, as listed by the GHG Protocol (August 2024): N2O 273, fossil CH4 29.8, CO2 1."""
    doc = test_footprint.plant(test_footprint.METHANE, ({"propane": 0.5, "methane": 0.25, "co2": 0.25}, 4.0))
    doc["components"][3] = {"id": "propane", "name": "Nitrous oxide", "cas": "10024-97-2"}
    r = footprint(doc, {"feeds": {"FEED": 0}, "outlets": {"P1": "vented"}})
    grams = 2 * (2 * 14.007 + 15.999) * 273 + (12.011 + 4 * 1.008) * 29.8 + (12.011 + 2 * 15.999)
    assert test_footprint.by_source(r)["vented"] == pytest.approx(grams / 1000 * test_footprint.YEAR, rel=1e-4)
    assert not r["issues"]


def test_carbon_burned_is_the_carbon_that_arrives():
    """Whatever the outlet holds, burning gives 44.009 g of CO2 for every 12.011 g of carbon in it."""
    rng = random.Random(5)
    for _ in range(10):
        a, b, c = sorted(rng.random() for _ in range(3))
        z = {"methane": a, "co2": b - a, "water": c - b, "propane": 1 - c}
        r = footprint(test_footprint.plant(test_footprint.METHANE, (z, 2.0)), {"feeds": {"FEED": 0}, "outlets": {"P1": "burned"}})
        assert test_footprint.by_source(r)["burned"] == pytest.approx(2 * (z["methane"] + z["co2"] + 3 * z["propane"]) * 0.044009 * test_footprint.YEAR, rel=1e-4)


def test_metrics_do_not_depend_on_the_size_of_the_plant():
    doc = test_green_metrics.plant()
    a = green_metrics(doc, {"outlets": test_green_metrics.FATES})
    for s in doc["results"]["streams"].values():
        s["molar_flow"]["value"] *= 1000
    b = green_metrics(doc, {"outlets": test_green_metrics.FATES})
    assert b["mass_in"] == pytest.approx(1000 * a["mass_in"])
    for name in ("e_factor_with_water", "e_factor_without_water", "pmi", "reaction_mass_efficiency", "carbon_efficiency"):
        assert b[name] == pytest.approx(a[name], rel=1e-9)


@pytest.mark.parametrize("name", ["hda-benzene-plant-template", "cumene-unit-800-validation"])
@pytest.mark.parametrize("mode", ["mass", "energy"])
def test_arrows_of_a_whole_plant_balance(name, mode):
    r = sankey(example(name), {"mode": mode})
    assert r["ok"] and not r["issues"]
    net = dict.fromkeys((n["id"] for n in r["nodes"]), 0.0)
    size = dict.fromkeys(net, 0.0)
    for arrow in r["links"]:
        for node, sign in ((arrow["target"], 1), (arrow["source"], -1)):
            net[node] += sign * arrow["value"]
            size[node] += abs(arrow["value"])
    for n in r["nodes"]:  # added up from the arrows alone
        if n["kind"] not in ("feed", "product", "utility"):
            assert abs(net[n["id"]]) < 1e-5 * size[n["id"]], n["id"]


# ---------------------------------------------------------------- waste (T986), emissions (T987)

@pytest.mark.parametrize("cas, demand", [("50-99-7", 1.07), ("56-40-6", 1.5 * 32 / 75), ("67-56-1", 1.5 * 31.998 / 32.042)], ids=["glucose", "glycine", "methanol"])
def test_theoretical_oxygen_demand(cas, demand):
    """Glucose: 1.07 mg/mg in annex A of ISO 9408:1999. Glycine + 1.5 O2 -> NH3 + 2 CO2 + H2O. Methanol by its equation."""
    doc = test_waste.plant()
    doc["components"][0] = {"id": "methanol", "name": "Solute", "cas": cas}
    row, = waste(doc, {"outlets": {"P": {"type": "liquid"}}})["outlets"]
    part = row["components"]["methanol"]
    assert part["theoretical_oxygen_demand"]["value"] / part["concentration"]["value"] == pytest.approx(demand, abs=0.006)


def test_loads_follow_the_flow_and_concentrations_do_not():
    doc = test_waste.plant()
    ask = {"operating_time": 3600, "outlets": {"P": {"type": "liquid"}}}
    a = waste(doc, ask)["outlets"][0]["totals"]
    state = doc["results"]["streams"]["W"]
    state["molar_flow"]["value"] *= 3
    state["volumetric_flow"]["value"] *= 3
    b = waste(doc, ask)["outlets"][0]["totals"]
    for name in ("annual_mass", "annual_volume", "total_organic_carbon_annual_mass", "theoretical_oxygen_demand_flow"):
        assert b[name]["value"] == pytest.approx(3 * a[name]["value"], rel=1e-12)
    for name in ("concentration", "total_organic_carbon", "theoretical_oxygen_demand", "higher_heating_value"):
        assert b[name]["value"] == pytest.approx(a[name]["value"], rel=1e-12)


def test_a_limit_is_exceeded_only_above_it():
    doc = test_waste.plant()
    toc = waste(doc, {"outlets": {"P": {"type": "liquid"}}})["outlets"][0]["totals"]["total_organic_carbon"]["value"]
    check = lambda limit: waste(doc, {"outlets": {"P": {"type": "liquid", "limits": [{"metric": "total_organic_carbon", "max": limit}]}}})["exceedances"]  # noqa: E731
    assert not check(toc) and len(check(math.nextafter(toc, 0))) == 1


def test_all_mass_of_a_burned_stream_leaves_with_the_oxygen_it_took():
    """Products weigh as much as fuel and oxygen: 1 CH4 + 2 O2 and 1 H2S + 1.5 O2 for each mole."""
    r = emissions(test_emissions.plant(), {"operating_time": 1000, "outlets": {"P_fuel": "burned"}})
    fuel = 1000 * (12.011 + 4 * 1.008 + 2 * 1.008 + 32.06) / 1000
    assert sum(v["value"] for v in r["totals"]["air"].values()) == pytest.approx(fuel + 3500 * 0.031998, rel=2e-4)


def test_electricity_factors_are_those_of_the_named_place():
    """Two subregions and the country differ; asking for one never answers with another."""
    found = {region: {f["gas"]: f for f in find_factors({"region": region, "year": 2023, "activity": "electricity"})["factors"]} for region in ("US", "CAMX")}
    assert found["US"]["CO2"]["value"] != found["CAMX"]["CO2"]["value"]
    for region, rows in found.items():
        for row in rows.values():
            assert row["region"] == region and row["source"]["url"].startswith("https://") and row["unit"] == "lb/MWh"
            assert row["value_kg_per_j"] == pytest.approx(row["value"] * 0.45359237 / 3.6e9, rel=1e-12)


# ---------------------------------------------------------------- storage tanks (T977)

def tank(z=None, T=298.15, density=1000.0, **request):
    doc = test_safety.document(z or {"water": 1.0}, T, mass_flow=10.0, density=density, package="IDEAL")
    return test_safety.run(doc, type="tank", **{"time": 10 * 86400.0, **request})


def test_twice_the_time_and_two_tanks():
    a, b, c = tank(), tank(time=20 * 86400.0), tank(time=20 * 86400.0, count=2)
    v = test_safety.value
    assert v(b, "volume") == pytest.approx(2 * v(a, "volume")) and v(b, "diameter") == pytest.approx(2 ** (1 / 3) * v(a, "diameter"))
    assert v(c, "diameter") == pytest.approx(v(a, "diameter")) and v(c, "stored_mass") == pytest.approx(2 * v(a, "stored_mass"))
    assert v(a, "stored_mass") == pytest.approx(10.0 * 10 * 86400)


def test_shell_of_a_light_liquid_is_set_by_the_water_test():
    """One-foot method: 4.9 D (H − 0.3) G / 160 + corrosion for the liquid, 4.9 D (H − 0.3) / 171 for the test with water."""
    for density, allowance in ((600.0, 0.0), (1100.0, 0.0015)):
        r = tank({"toluene": 1.0}, density=density, time=100 * 86400.0, corrosion_allowance=allowance)
        D, H = test_safety.value(r, "diameter"), test_safety.value(r, "height")
        design, test = 4.9 * D * (H - 0.3) * density / 1000 / 160 + 1000 * allowance, 4.9 * D * (H - 0.3) / 171
        assert (test > design) == (density == 600.0)
        assert test_safety.value(r, "shell_thickness") * 1000 == pytest.approx(max(design, test), rel=1e-9)


@pytest.mark.parametrize("volume, pressure, roof", [
    (160, 5.0e3, "fixed"), (160, 5.3e3, "floating"), (100, 27.0e3, "fixed"), (100, 28.0e3, "floating"), (60, 40e3, "fixed"), (160, 76.0e3, "floating"), (160, 77.0e3, "pressure")])
def test_roofs_of_the_federal_rule(volume, pressure, roof):
    """40 CFR 60.112b(a) and (b): from 151 m³ at 5.2 kPa, from 75 m³ at 27.6 kPa, closed storage from 76.6 kPa."""
    from opd_engine.safety import _roof

    assert _roof(volume, pressure) == roof


# ---------------------------------------------------------------- relief area, arithmetic only (T978)

def nozzle_flux(P1, T, M, k, P2):
    """Largest mass flux of an ideal gas between P1 and P2 without friction, found by a search instead of the choking formula."""
    def flux(p):
        r = p / P1
        return -math.sqrt(max(2 * k / (k - 1) * P1 ** 2 * M / (R * T) * (r ** (2 / k) - r ** ((k + 1) / k)), 0.0))
    return -minimize_scalar(flux, bounds=(P2, P1), method="bounded", options={"xatol": 1e-3}).fun


@pytest.mark.parametrize("gas, M, T, set_pressure", [("nitrogen", 0.028014, 300.0, 1.1e6), ("nitrogen", 0.028014, 450.0, 3e5), ("propane", 0.044097, 400.0, 6e5)])
def test_area_for_a_gas_against_a_search_for_the_throat(gas, M, T, set_pressure):
    r = test_safety.run(test_safety.document({gas: 1.0}, T, vapor=1.0, mass_flow=4.0, package="IDEAL"), type="relief", set_pressure=set_pressure)
    v = test_safety.value
    flux = nozzle_flux(v(r, "relieving_pressure"), T, M, v(r, "heat_capacity_ratio"), ATM)
    assert v(r, "area") == pytest.approx(4.0 / (0.975 * flux), rel=2e-3)


def test_fire_follows_the_wetted_area_and_its_factors():
    doc = test_safety.document({"propane": 1.0}, 300.0)
    area = lambda **k: test_safety.value(test_safety.run(doc, type="relief", case="fire", set_pressure=1.8e6, **{"wetted_area": 20.0, **k}), "area")  # noqa: E731
    assert area(wetted_area=40.0) / area() == pytest.approx(2 ** 0.82)
    assert area(environment_factor=0.3) / area() == pytest.approx(0.3)


def test_area_is_proportional_to_the_load_and_the_same_every_time():
    doc = test_safety.document({"water": 1.0}, 298.15, mass_flow=20.0, package="IDEAL")
    a, b, c = (test_safety.run(doc, type="relief", case="liquid", set_pressure=1.1e6, mass_flow=m) for m in (20.0, 60.0, 20.0))
    assert test_safety.value(b, "area") == pytest.approx(3 * test_safety.value(a, "area"), rel=1e-9)
    assert a["values"] == c["values"]


# ---------------------------------------------------------------- vessels (T979)

VESSEL = {"diameter": 2.0, "length": 6.0, "design_pressure": 1.0e6, "allowable_stress": 138e6, "corrosion_allowance": 0.0, "plate_step": 1e-9}


@pytest.mark.parametrize("head", ["ellipsoidal", "hemispherical", "torispherical"])
def test_shape_scales(head):
    """Without corrosion a vessel twice as large needs twice the plate, and weighs eight times as much."""
    a, b = (pressure_vessel({**VESSEL, "head": head, "diameter": 2.0 * f, "length": 6.0 * f})["values"] for f in (1, 2))
    for name, factor in (("shell_required", 2), ("head_required", 2), ("empty_mass", 8), ("volume", 8), ("mawp", 1)):
        assert b[name]["value"] == pytest.approx(factor * a[name]["value"], rel=1e-6)


@pytest.mark.parametrize("head", ["hemispherical", "ellipsoidal", "torispherical"])
def test_membrane_stress_of_the_plate(head):
    """Forces on a cut through the shell: P (R + 0.6 t) / t = S E of the code lies between the thin-wall mean and the exact inner stress
    of Lamé. The volume of a head is the integral of its profile."""
    v = pressure_vessel({**VESSEL, "head": head, "joint_efficiency": 1.0})["values"]
    t, P, a = v["shell_required"]["value"], 1.0e6, 1.0
    mean, lame = P * a / t, P * ((a + t) ** 2 + a ** 2) / ((a + t) ** 2 - a ** 2)
    assert mean < 138e6 < lame * 1.001 and lame == pytest.approx(138e6, rel=1e-3)
    D = 2.0
    if head == "torispherical":  # crown radius D, knuckle radius 0.06 D
        L, r = D, 0.06 * D
        depth = L - math.sqrt((L - r) ** 2 - (D / 2 - r) ** 2)
        z0 = r * (depth - L) / -(L - r)
        profile = lambda z: (D / 2 - r + math.sqrt(r * r - z * z)) if z < z0 else math.sqrt(max(L * L - (z - depth + L) ** 2, 0.0))  # noqa: E731
        points = [z0]
    else:
        depth, points = (D / 2 if head == "hemispherical" else D / 4), None
        profile = lambda z: D / 2 * math.sqrt(max(1 - (z / depth) ** 2, 0.0))  # noqa: E731
    integral = quad(lambda z: math.pi * profile(z) ** 2, 0, depth, points=points, limit=200)[0]
    assert head_volume(head, D) == pytest.approx(integral, rel=1e-6)


# ---------------------------------------------------------------- alarms (T988), plant data (T989)

def test_states_follow_the_limits_for_random_values():
    """The outermost limit that a value reaches gives its state; worked out again with plain comparisons."""
    rng = random.Random(6)
    alarm, row = test_alarms.alarm, test_alarms.row
    seen = set()
    for _ in range(200):
        a = sorted(rng.uniform(250, 450) for _ in range(8))
        limits = {"design_min": a[0], "low_low": alarm(a[1]), "low": alarm(a[2]), "normal_low": a[3], "normal_high": a[4], "high": alarm(a[5]), "high_high": alarm(a[6]), "design_max": a[7]}
        T = rng.uniform(240, 460)
        found = alarms(test_alarms.document(T), {"rows": [row(**limits)]})["rows"][0]
        state = ("outside_design" if T < a[0] or T > a[7] else "LL" if T <= a[1] else "HH" if T >= a[6] else "L" if T <= a[2]
                 else "H" if T >= a[5] else "normal" if a[3] <= T <= a[4] else "outside_normal")
        assert found["state"] == state
        assert found["margins"]["high_high"] == pytest.approx(a[6] - T) and found["margins"]["low"] == pytest.approx(T - a[2])
        seen.add(state)
    assert len(seen) == 7


def test_mean_does_not_depend_on_how_the_readings_are_spaced():
    """A ramp read at uneven times has the mean of its ends; the plain average of the readings has not."""
    rng = random.Random(7)
    minutes = sorted({0.0, 120.0, *(round(120 * rng.random() ** 3, 2) for _ in range(60))})
    start = datetime(2026, 12, 24, 8, 0)
    times = [(start + timedelta(minutes=m)).isoformat() for m in minutes]
    values = [36 + 0.1 * m for m in minutes]
    r = test_plant_data.ask(times, values, max_gap=7200)
    assert r["plant"]["tags"][0]["mean"]["value"] == pytest.approx(42 / 3.6, rel=1e-6)
    assert abs(sum(values) / len(values) - 42) > 0.5
    shuffled = list(zip(times, values))
    rng.shuffle(shuffled)
    again = test_plant_data.ask(*map(list, zip(*shuffled)), max_gap=7200)
    assert again["plant"]["tags"][0]["mean"]["value"] == pytest.approx(r["plant"]["tags"][0]["mean"]["value"], rel=1e-12)
