"""Solids units of the flowsheet (T433 to T449) against published examples, exact limits and their balances."""

import copy
import math

import pytest

from opd_engine.calc import run as calculate
from opd_engine.flowsheet_solids import _mix
from opd_engine.runtime import simulate
from opd_engine.unit_models import MODELS, particles
from opd_engine.unit_models.crystals import distribution, finer
from opd_engine.unit_models.dust import pulse_jet_drop
from opd_engine.unit_models.size import bond, breakage, mill
from opd_engine.unit_models.slurry import plitt, thickener_area
from test_units_t09 import WATER, one_unit, q, st

AIR = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "o2", "name": "Oxygen", "cas": "7782-44-7"}, *WATER]
DRY = {"n2": 0.79, "o2": 0.21}
W = {"water": 1}


def psd(*rows):
    return [{"size": a, "passing": b} for a, b in rows]


FINE = psd((2e-6, 0.05), (5e-6, 0.15), (1e-5, 0.35), (2e-5, 0.6), (5e-5, 0.85), (1e-4, 1))
COARSE = psd((0.005, 0.2), (0.02, 0.7), (0.05, 1))
ASH = {"ash": {"mass_flow": 0.01, "density": 2500, "specific_heat": 800, "psd": FINE}}
ORE = {"ore": {"mass_flow": 10, "density": 2650, "specific_heat": 800, "psd": FINE}}
ROCK = {"ore": {"mass_flow": 10, "density": 2650, "specific_heat": 800, "psd": COARSE}}
SAND = {"sand": {"mass_flow": 0.3, "density": 1500, "specific_heat": 1200}}
GAS, LIQUID, MOVING = {"in": st(400, 1.2e5, 40, DRY)}, {"in": st(300, 3e5, 2000, W)}, {"in": st(300, 1.2e5, 1, DRY)}
DRYER = {"in": st(300, 1.01325e5, 0.3 * 0.4 / 0.018015, W), "gas_in": st(400, 1.01325e5, 200, {"n2": 0.78, "o2": 0.205, "water": 0.015})}
RATE = {"outlet_moisture": 0.05, "film_coefficient": 30, "critical_moisture": 0.2, "equilibrium_moisture": 0.01, "solids_loading": 10}
SETTLING = [{"concentration": c, "velocity": x} for c, x in ((50, 1e-3), (200, 2e-4), (300, 1e-4), (400, 5e-5), (500, 2e-5), (600, 1e-5))]


def case(kind, specs, feeds, solids, components=AIR, package="PR", **options):
    outlets = [p for p in MODELS[kind].outlets if p != "vapor" or "evaporated_share" in specs]
    doc = one_unit({"id": "U", "type": kind, "specs": {k: q(x, MODELS[kind].specs[k].unit) for k, x in specs.items()}, "options": options}, components, copy.deepcopy(feeds), outlets, package)
    for s in doc["streams"]:
        if s["to"] == {"unit": "U", "port": "in"} and solids:
            s["state"]["solids"] = solids
    return doc


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    values = {k: x["value"] for k, x in results["units"]["U"].items()}
    return values, {s["from"]["port"]: results["streams"][s["id"]] for s in doc["streams"] if s["from"]["unit"] == "U"}, result


def code(doc):
    result = simulate(doc)
    assert not result["converged"]
    return {i["code"] for i in result["issues"]}


HYDRO = {"cyclone_diameter": 0.25, "feed_opening": 0.1, "overflow_opening": 0.1, "underflow_opening": 0.05, "vortex_height": 0.75, "count": 2}
TUBE = {"rotation_speed": 50, "inner_radius": 0.1, "outer_radius": 0.2, "bowl_length": 1, "cake_liquid_ratio": 0.3}
DISCS = {"rotation_speed": 100, "inner_radius": 0.05, "outer_radius": 0.15, "discs": 80, "disc_angle": 0.7, "cake_liquid_ratio": 0.3}
UREA = [{"id": "urea", "name": "Urea", "cas": "57-13-6"}, *WATER]
CRYSTAL = {"temperature": 300, "growth_rate": 5e-8, "residence_time": 3600, "crystal_density": 1320, "crystal_heat_capacity": 1500, "crystallisation_heat": 2.3e5}
CURVE = [{"temperature": 293.15, "solubility": 1.08}, {"temperature": 313.15, "solubility": 1.67}]


def crystals(**specs):
    return case("solution_crystallizer", {**CRYSTAL, **specs}, {"in": st(340, 2e5, 100, {"urea": 0.4, "water": 0.6})}, {}, UREA, solute="urea", crystal_solvent="water", solubility=CURVE)


EXAMPLES = {
    "gas_cyclone": lambda: case("gas_cyclone", {}, GAS, ASH),
    "bag_filter": lambda: case("bag_filter", {"cloth_velocity": 0.02, "pulse_pressure": 6e5, "dust_cake_resistance": 1e5, "cleaning_interval": 600, "dust_efficiency": 0.999}, GAS, ASH),
    "electrostatic_precipitator": lambda: case("electrostatic_precipitator", {"dust_efficiency": 0.99, "migration_velocity": 0.1}, GAS, ASH),
    "hydrocyclone": lambda: case("hydrocyclone", HYDRO, LIQUID, ORE),
    "sedimenting_centrifuge": lambda: case("sedimenting_centrifuge", TUBE, LIQUID, ORE),
    "thickener": lambda: case("thickener", {"underflow_concentration": 700}, LIQUID, ORE, settling=SETTLING),
    "washing_thickeners": lambda: case("washing_thickeners", {"underflow_liquid_ratio": 1}, {**LIQUID, "wash_in": st(330, 3e5, 1000, W)}, ORE),
    "crusher": lambda: case("crusher", {"product_size": 0.005, "work_index": 46800}, MOVING, ROCK),
    "ball_mill": lambda: case("ball_mill", {"residence_time": 600, "work_index": 46800}, MOVING, {"ore": {**ROCK["ore"], "psd": psd((0.001, 0.4), (0.004, 1))}}),
    "screen": lambda: case("screen", {"screen_opening": 0.015, "wire_diameter": 0.003}, MOVING, ROCK),
    "solution_crystallizer": crystals,
    "rotary_dryer": lambda: case("rotary_dryer", {"outlet_moisture": 0.05, "gas_mass_velocity": 1}, DRYER, SAND, moisture="water"),
    "tunnel_dryer": lambda: case("tunnel_dryer", RATE, DRYER, SAND, moisture="water"),
    "batch_dryer": lambda: case("batch_dryer", {**RATE, "batch_mass": 500, "turnaround_time": 1800}, DRYER, SAND, moisture="water"),
}


# ---- sizes (T433)


def test_classes_keep_their_mass():
    rows = particles.classes(ASH["ash"])
    assert sum(f for *_, f in rows) == pytest.approx(1)
    assert rows[1][1] == pytest.approx(math.sqrt(2e-6 * 5e-6)) and rows[0][1] == 1e-6
    a, b = particles.split(ASH, lambda d, s: d / (d + 1e-5))
    assert particles.mass(a) + particles.mass(b) == pytest.approx(0.01, rel=1e-14)
    again = _mix([a, b])["ash"]
    assert [p["passing"] for p in again["psd"]] == pytest.approx([p["passing"] for p in FINE])


def test_sizes_between_the_table():
    s = {"psd": psd((1e-5, 0.2), (1e-4, 1))}
    assert particles.passing_size(s, 0.2) == pytest.approx(1e-5) and particles.passing_size(s, 0.6) == pytest.approx(1e-4 / math.sqrt(10))
    for share in (0.1, 0.35, 0.8):
        assert particles.finer(s, particles.passing_size(s, share)) == pytest.approx(share)


def test_solids_follow_a_recycle():
    """Crusher in closed circuit with a screen: the oversize goes back. Every class is conserved over the plant."""
    doc = case("crusher", {"product_size": 0.008, "work_index": 46800}, MOVING, ROCK)
    doc["units"] += [{"id": "M", "type": "mixer"}, {"id": "S", "type": "screen", "specs": {"screen_opening": q(0.01, "m"), "wire_diameter": q(0.002, "m")}}]
    feed, out = doc["streams"][0], doc["streams"][1]
    feed["to"] = {"unit": "M", "port": "in1"}
    out["to"] = {"unit": "S", "port": "in"}
    doc["units"].append({"id": "FINE", "type": "product"})
    doc["streams"] += [{"id": "X1", "from": {"unit": "M", "port": "out"}, "to": {"unit": "U", "port": "in"}}, {"id": "X2", "from": {"unit": "S", "port": "oversize"}, "to": {"unit": "M", "port": "in2"}},
                       {"id": "X3", "from": {"unit": "S", "port": "undersize"}, "to": {"unit": "FINE", "port": "in"}}]
    used = {s[e]["unit"] for s in doc["streams"] for e in ("from", "to")}
    doc["units"] = [u for u in doc["units"] if u["id"] in used]
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    product, back = results["streams"]["X3"]["solids"]["ore"], results["streams"]["X2"]["solids"]["ore"]
    assert product["mass_flow"] == pytest.approx(10, rel=1e-8) and back["mass_flow"] > 0.5
    assert results["streams"]["X1"]["solids"]["ore"]["mass_flow"] == pytest.approx(10 + back["mass_flow"], rel=1e-8)
    assert product["psd"][-1]["size"] <= 0.0125
    assert abs(results["balance"]["overall"]["energy_error"]["value"]) < 1e-6


# ---- gas cleaning (T439, T442, T443)


def test_grade_efficiencies_of_a_published_collector():
    """Coulson and Richardson, volume 2, examples 1.5 (65.7 %) and 1.6 (73.5 %)."""
    for limits, shares, grades, overall in (((5, 10, 100), (50, 30, 20), (45, 80, 96), 0.657), ((5, 10, 20, 40, 80, 160), (10, 15, 35, 20, 10, 10), (20, 40, 80, 90, 95, 100), 0.735)):
        total, rows = 0, []
        for d, s in zip(limits, shares):
            total += s
            rows.append((d * 1e-6, total / 100))
        dust = {"dust": {"mass_flow": 1.0, "psd": psd(*rows)}}
        by_size = {round(d, 12): g / 100 for (_, d, _), g in zip(particles.classes(dust["dust"]), grades)}
        caught, _ = particles.split(dust, lambda d, s: by_size[round(d, 12)])
        assert particles.mass(caught) == pytest.approx(overall, abs=5e-4)


def test_cyclone_is_that_of_the_calculator():
    from opd_engine.solids import solids

    values, states, result = solved(EXAMPLES["gas_cyclone"]())
    tool = solids(result["document"], {"type": "cyclone", "stream": next(s["id"] for s in result["document"]["streams"] if s["to"]["unit"] == "U"), "particle_density": 2500, "median_size": 1e-5})
    assert values["cut_size"] == pytest.approx(tool["values"]["cut_size"]["value"]) and values["pressure_drop"] == pytest.approx(tool["values"]["pressure_drop"]["value"])
    by_hand = sum(f / (1 + (values["cut_size"] / d) ** 2) for _, d, f in particles.classes(ASH["ash"]))
    assert values["collection_efficiency"] == pytest.approx(by_hand)
    assert particles.passing_size(states["gas"]["solids"]["ash"], 0.5) < particles.passing_size(ASH["ash"], 0.5) < particles.passing_size(states["dust"]["solids"]["ash"], 0.5)
    again, *_ = solved(case("gas_cyclone", {"cyclone_diameter": values["equipment_diameter"]}, GAS, ASH))
    assert again["cyclone_inlet_velocity"] == pytest.approx(18)


def test_bag_filter_of_the_epa_manual():
    """EPA Air Pollution Control Cost Manual, 6th ed., section 6 chapter 1, example: 4.69 ft/min, 100 psig, 10 min, 4 grains/ft³, 3.32 inches of
    water over the fabric. The cake resistance 15 (inches of water)/((ft/min)(lb/ft²)) is the one with which the manual's figure is reached."""
    inch, fpm = 249.08891, 0.00508
    clean = pulse_jet_drop(4.69 * fpm, 100 * 6894.757293)
    k2 = 15 * inch / (fpm * 0.45359237 / 0.09290304)
    load = 4 / 7000 * 0.45359237 / 0.028316846592
    assert (clean + k2 * load * (4.69 * fpm) ** 2 * 600) / inch == pytest.approx(3.32, abs=0.01)
    values, *_ = solved(EXAMPLES["bag_filter"]())
    clean = pulse_jet_drop(0.02, 6e5)
    assert values["fabric_drop"] == pytest.approx(clean + 1e5 * values["dust_load"] * 0.02**2 * 600)
    again, *_ = solved(case("bag_filter", {"cloth_area": values["filter_area"], "fabric_drag": clean / 0.02, "dust_cake_resistance": 1e5, "cleaning_interval": 600, "dust_efficiency": 0.999}, GAS, ASH))
    assert again["pressure_drop"] == pytest.approx(values["pressure_drop"])


def test_precipitator_of_the_epa_manual():
    """Same manual, chapter 3: 99.9 % at an effective migration velocity of 0.16 m/s takes 43.2 s/m."""
    doc = case("electrostatic_precipitator", {"dust_efficiency": 0.999, "migration_velocity": 0.16}, GAS, ASH)
    values, *_ = solved(doc)
    assert values["specific_collecting_area"] == pytest.approx(43.2, abs=0.05)
    table = [{"size": 1e-6, "velocity": 0.05}, {"size": 1e-4, "velocity": 0.15}]
    sized, states, _ = solved(case("electrostatic_precipitator", {"dust_efficiency": 0.99}, GAS, ASH, migration=table))
    assert sized["collection_efficiency"] == pytest.approx(0.99, abs=1e-9)
    rated, *_ = solved(case("electrostatic_precipitator", {"collecting_area": sized["plate_area"]}, GAS, ASH, migration=table))
    assert rated["collection_efficiency"] == pytest.approx(0.99, abs=1e-9)
    assert particles.passing_size(states["gas"]["solids"]["ash"], 0.5) < particles.passing_size(ASH["ash"], 0.5)


# ---- solids and liquids (T440, T441, T447, T448)


def test_plitt_by_hand():
    """The equations with the numbers in their own units: Dc 25 cm, Di 10, Do 10, Du 5, h 75 cm, 1200 L/min, 10 % solids by volume."""
    one = plitt(0.02, 10, 0.25, 0.1, 0.1, 0.05, 0.75, 1165)
    square = 125.0
    drop = 1.88 * 1200**1.78 * math.exp(0.055) / (25**0.37 * 10**0.94 * 75**0.28 * square**0.87)
    assert one["drop"] == pytest.approx(drop * 1000)
    S = 1.9 * 0.5**3.31 * 75**0.54 * square**0.36 * math.exp(0.054) / ((drop * 1000 / 1165 / 9.80665) ** 0.24 * 25**1.11)
    assert one["underflow_share"] == pytest.approx(S / (1 + S))
    assert one["cut"](1650) == pytest.approx(50.5 * 25**0.46 * 10**0.6 * 10**1.21 * math.exp(0.63) / (5**0.71 * 75**0.38 * 1200**0.45 * 1.65**0.5) * 1e-6)


def test_hydrocyclone_splits_volume_as_plitt_says():
    values, states, _ = solved(EXAMPLES["hydrocyclone"]())
    under, over = states["underflow"], states["overflow"]
    volume = {k: s["mass_flow"]["value"] / s["density"]["value"] + s["solids"]["ore"]["mass_flow"] / 2650 for k, s in states.items()}
    total = sum(volume.values())
    density = (under["mass_flow"]["value"] + over["mass_flow"]["value"] + 10) / total
    one = plitt(total / 2, 100 * values["solids_volume_fraction"], 0.25, 0.1, 0.1, 0.05, 0.75, density)
    assert volume["underflow"] / total == pytest.approx(one["underflow_share"], rel=2e-3)  # the pressure drop changes the liquid's volume a little
    # the finest particles go with the water
    fine = under["solids"]["ore"]["psd"][0]["passing"] * under["solids"]["ore"]["mass_flow"] / (0.05 * 10)
    assert fine == pytest.approx(values["liquid_to_underflow"], abs=0.01)


def test_critical_size_of_a_tubular_centrifuge():
    """Geankoplis, example 14.4-2, for particles that start in the middle of the layer: 0.7468 µm (r1 0.00716 m, r2 0.02225 m, 0.197 m long, 23 000 rpm, 100 mPa s, 1461 and 801 kg/m³, 0.002832 m³/h)."""
    omega, r1, r2, length = 23000 * 2 * math.pi / 60, 0.00716, 0.02225, 0.1970
    held, rate = math.pi * (r2**2 - r1**2) * length, omega**2 * 660 / (18 * 0.1)
    size = math.sqrt(math.log(2 * r2 / (r1 + r2)) * 0.002832 / 3600 / (held * rate))
    assert size == pytest.approx(0.7468e-6, rel=1e-3)
    # the unit's own grade efficiency: all from the middle outward is caught, so the share of the layer's area out there
    grade = -math.expm1(-2 * rate * size**2 * held / (0.002832 / 3600)) / (1 - (r1 / r2) ** 2)
    assert grade == pytest.approx((r2**2 - ((r1 + r2) / 2) ** 2) / (r2**2 - r1**2), rel=1e-9)


def test_settling_area_of_a_centrifuge():
    """Coulson and Richardson, example 9.1: 0.25 m³/s with 5 µm particles of 2800 kg/m³ in water needs a settling area of 1.02e4 m²."""
    velocity = 25e-12 * 1800 * 9.81 / 18e-3
    assert 0.25 / velocity == pytest.approx(1.02e4, rel=2e-3)
    for specs, options in ((TUBE, {}), (DISCS, {"bowl": "disc"})):
        values, states, _ = solved(case("sedimenting_centrifuge", specs, LIQUID, ORE, **options))
        flow = sum(s["mass_flow"]["value"] / s["density"]["value"] for s in states.values()) + 10 / 2650
        mu = states["centrate"]["viscosity"]["value"]
        speed = values["critical_size"] ** 2 * (2650 - states["centrate"]["density"]["value"]) * 9.80665 / (18 * mu)
        assert flow / speed == pytest.approx(values["sigma_area"], rel=0.02)  # the power warms the liquid by a few kelvin
        assert states["cake"]["mass_flow"]["value"] == pytest.approx(0.3 * states["cake"]["solids"]["ore"]["mass_flow"])


def test_thickener_areas_of_the_literature():
    """Coulson and Richardson, volume 2, examples 5.1 (31.12 m²; solids 2600 kg/m³ do not enter the difference) and 5.2 (202 m²)."""
    speeds = ((5.0, 2.0e-4), (4.2, 1.2e-4), (3.7, 0.94e-4), (3.1, 0.7e-4), (2.5, 0.5e-4))
    layer = lambda Y: 1 / (1 / 2600 + Y / 1000)  # noqa: E731 — kg of solids per m³ with Y kg of water per kg
    area, at = thickener_area(1.33, [{"concentration": layer(Y), "velocity": u} for Y, u in speeds], layer(5.0), layer(1.5))
    assert area == pytest.approx(31.12, rel=2e-3) and at == pytest.approx(layer(3.7))
    heights = ((900, 13.4), (800, 10.76), (700, 8.6), (600, 6.6), (500, 4.9), (400, 3.2), (300, 1.8), (260, 1.21), (250, 1.11), (220, 0.8), (200, 0.6), (180, 0.4))
    area, at = thickener_area(2 / 60 * 200, [{"concentration": 200 * 900 / h, "velocity": u / 60000} for h, u in heights], 200, 1200)
    assert area == pytest.approx(202, rel=0.01) and at == pytest.approx(692, rel=1e-3)


def test_thickener_underflow_has_the_wanted_strength():
    values, states, _ = solved(EXAMPLES["thickener"]())
    low = states["underflow"]
    assert 10 / (low["mass_flow"]["value"] / low["density"]["value"] + 10 / 2650) == pytest.approx(700)
    assert "solids" not in states["overflow"]
    *_, result = solved(case("thickener", {"underflow_concentration": 700, "thickener_diameter": 5}, LIQUID, ORE, settling=SETTLING))
    assert "thickener_overloaded" in {i["code"] for i in result["issues"]}


def test_four_thickeners_wash_as_published():
    """Coulson and Richardson, example 10.3: TiO2 with 55 kg of salt and 25 + 50 kg of water per 100 kg ... needs four thickeners to leave 0.1 kg salt per 100 kg.
    There the liquid held rises with the strength (0.30 + 0.2 X); here it is constant, so the salt left is compared with the exact series instead."""
    for n in (1, 2, 4):
        doc = case("washing_thickeners", {"underflow_liquid_ratio": 0.5, "wash_stages": n}, {"in": st(300, 3e5, 5 / 0.018015, W), "wash_in": st(300, 3e5, 10 / 0.018015, {"water": 1})}, ORE)
        values, *_ = solved(doc)
        # feed liquid = liquid held, so every overflow equals the wash flow; share left 1/(1 + R + … + R^n)
        assert 1 - values["washed_out"] == pytest.approx(1 / sum(2**k for k in range(n + 1)), rel=1e-4)


# ---- sizes made smaller (T444 to T446)


def test_energy_laws():
    """Coulson and Richardson, example 2.1: 13 kJ/kg from 50 to 10 mm; 75 to 25 mm takes 4.33 (Rittinger) or 8.88 kJ/kg (Kick)."""
    stone = {"stone": {"mass_flow": 1.0, "density": 2600, "specific_heat": 800, "psd": psd((0.075 * 0.999, 0.7999), (0.0751, 0.81), (0.08, 1))}}
    for law, constant, expected in (("rittinger", 13000 / (1 / 0.01 - 1 / 0.05), 4333), ("kick", 13000 / math.log(5), 8874)):
        values, *_ = solved(case("crusher", {"product_size": 0.025, f"{law}_constant": constant}, MOVING, stone, law=law))
        assert values["specific_work"] == pytest.approx(expected, rel=1e-3)
    # Geankoplis, example 14.5-1: 10 short tons/h of iron ore (12.68 kWh/short ton) from 3 in to 1/8 in takes 24.1 hp
    ton = 907.18474
    assert bond(12.68 * 3.6e6 / ton, 0.0254 / 8, 3 * 0.0254) * 10 * ton / 3600 / 745.7 == pytest.approx(24.1, rel=5e-3)


def test_crusher_product_has_the_wanted_size():
    values, states, _ = solved(EXAMPLES["crusher"]())
    assert particles.passing_size(states["out"]["solids"]["ore"], 0.8) == pytest.approx(0.005, rel=1e-2)
    for d in (1e-3, 5e-3, 2e-2):  # nothing grew
        assert particles.finer(states["out"]["solids"]["ore"], d) >= particles.finer(ROCK["ore"], d) - 1e-9
    assert "crusher_product" in code(case("crusher", {"product_size": 0.04, "work_index": 46800}, MOVING, ROCK))


def test_mill_against_the_exact_solution():
    sizes = [4e-3 / math.sqrt(2) ** k for k in range(12)]
    v = {name: s.default for name, s in MODELS["ball_mill"].specs.items()}
    S, B = breakage(sizes, v)
    feed = [1.0] + [0.0] * 11
    one = mill(feed, S, B, 600, 1)
    assert sum(one) == pytest.approx(1, abs=1e-14)
    assert one[0] == pytest.approx(1 / (1 + S[0] * 600))
    many = mill(feed, S, B, 600, 4000)  # plug flow is the batch mill of Reid's solution
    b21 = B[1][0] - B[2][0]
    first = math.exp(-S[0] * 600)
    assert many[0] == pytest.approx(first, rel=1e-3 + S[0] ** 2 * 600**2 / 4000)
    assert many[1] == pytest.approx(b21 * S[0] / (S[1] - S[0]) * (first - math.exp(-S[1] * 600)), rel=0.02)
    # breakage rate and distribution at the reference: S(1 mm) = a_T/(1 + (1 mm/µ)^Λ), all fragments are finer than the parent
    assert breakage([1e-3, 5e-4], v)[0][0] == pytest.approx(0.71 / 60 / (1 + (1 / 2.11) ** 2.9))
    assert all(B[i][j] >= B[i + 1][j] for j in range(11) for i in range(j + 1, 11))


def test_screen_openings():
    one, *_ = solved(case("screen", {"screen_opening": 0.015, "wire_diameter": 0.003, "chances": 1}, MOVING, {"ore": {**ROCK["ore"], "psd": psd((0.005, 1))}}))
    assert one["undersize_flow"] == pytest.approx(10 * (0.010 / 0.018) ** 2)
    many, *_ = solved(case("screen", {"screen_opening": 0.015, "wire_diameter": 0.003, "chances": 1e5}, MOVING, ROCK))
    assert many["undersize_flow"] == pytest.approx(7, rel=1e-3)
    cut, *_ = solved(case("screen", {"screen_cut": 0.005}, MOVING, {"ore": {**ROCK["ore"], "psd": psd((0.005, 1))}}, screen_model="cut_size"))
    assert cut["oversize_flow"] == pytest.approx(5)
    table, *_ = solved(case("screen", {}, MOVING, ROCK, screen_model="table", partition=[{"size": 0.001, "share": 0}, {"size": 0.1, "share": 1}]))
    assert 0 < table["oversize_flow"] < 10


# ---- crystalliser (T435)


def test_yields_of_published_crystallisers():
    """Coulson and Richardson, volume 2: example 15.3, 5000 kg of water with 1000 kg Na2SO4 at 0.09 kg/kg and 2 % evaporation: 1432 kg of decahydrate."""
    from opd_engine.unit_models import crystals as module

    assert module.solubility([{"temperature": 293, "solubility": 0.09}], 293) == 0.09
    values, states, _ = solved(crystals(evaporated_share=0.1, hydrate_ratio=1.2))
    solute, solvent, limit = 40 * 60.0553e-3, 60 * 18.01528e-3, values["mother_liquor_solubility"]
    expected = solvent * 1.2 * (solute / solvent - limit * 0.9) / (1 - limit * 0.2)  # the equation of the example
    assert values["crystal_flow"] == pytest.approx(expected, rel=1e-4)
    assert 5000 * 322 / 142 * (0.2 - 0.09 * 0.98) / (1 - 0.09 * (322 / 142 - 1)) == pytest.approx(1432, rel=2e-3)
    liquor = states["slurry"]["mass_fractions"]
    assert liquor["urea"] / liquor["water"] == pytest.approx(limit)
    assert states["vapor"]["mole_fractions"]["water"] == 1


def test_crystal_sizes():
    rows = distribution(1e-4)
    assert finer(3.67206) == pytest.approx(0.5, abs=1e-5)
    assert particles.passing_size({"psd": rows}, 0.5) == pytest.approx(3.672e-4, rel=0.03)
    assert all(a["passing"] < b["passing"] for a, b in zip(rows, rows[1:]))
    # Coulson and Richardson, example 15.6: 6 k_v ρ n0 (G τ)^4 = 293 kg/m³ of crystals; the sizes above are the share of that integral
    assert 6 * 0.6 * 2660 * 1e13 * (1e-8 * 23530) ** 4 == pytest.approx(293, rel=2e-3)


def test_crystalliser_heat():
    warm, *_ = solved(crystals())
    plain, *_ = solved(crystals(crystallisation_heat=0))
    assert plain["duty"] - warm["duty"] == pytest.approx(2.3e5 * warm["crystal_flow"])
    assert "crystallizer_unsaturated" in code(case("solution_crystallizer", CRYSTAL, {"in": st(340, 2e5, 100, {"urea": 0.1, "water": 0.9})}, {}, UREA, solute="urea", crystal_solvent="water", solubility=CURVE))
    assert "solubility_range" in code(crystals(temperature=330))


# ---- dryers (T436 to T438)


def humid(kg_dry, humidity, T, P=1.01325e5):
    """Air of that flow [kg/s dry] and humidity."""
    dry, water = kg_dry / 0.0288503, kg_dry * humidity / 0.01801528
    return st(T, P, dry + water, {"n2": 0.79 * dry / (dry + water), "o2": 0.21 * dry / (dry + water), "water": water / (dry + water)})


def test_saturation_temperature_is_the_wet_bulb_of_air_and_water():
    from opd_engine.solids import wet_bulb

    feeds = {"in": DRYER["in"], "gas_in": humid(6, 0.01, 400)}
    values, states, _ = solved(case("rotary_dryer", {"outlet_moisture": 0.05, "gas_mass_velocity": 1}, feeds, SAND, package="IDEAL", moisture="water"))
    assert values["saturation_temperature"] == pytest.approx(wet_bulb(400, 0.01), abs=0.5)
    solid = states["solid"]
    assert solid["mass_flow"]["value"] == pytest.approx(0.05 * 0.3) and solid["temperature"]["value"] == pytest.approx(values["saturation_temperature"])
    assert values["outlet_humidity"] == pytest.approx(0.01 + values["evaporated_mass_flow"] / 6, rel=1e-4)
    # Peng and Robinson's equation gives water a lower vapour pressure, so a warmer surface
    cubic, *_ = solved(case("rotary_dryer", {"outlet_moisture": 0.05, "gas_mass_velocity": 1}, feeds, SAND, moisture="water"))
    assert 0.5 < cubic["saturation_temperature"] - values["saturation_temperature"] < 3


def test_heat_balance_of_a_published_dryer():
    """Geankoplis, example 9.10-2: 453.6 kg/h from 0.04 to 0.002 kg/kg, solid 26.7 to 62.8 °C; 1170.92 kg/h of dry air cools from 93.3 to 37.8 °C, humidity 0.01 to 0.0247."""
    solids = {"s": {"mass_flow": 453.6 / 3600, "density": 1500, "specific_heat": 1465}}
    feeds = {"in": st(299.85, 1.01325e5, 453.6 / 3600 * 0.04 / 0.01801528, W), "gas_in": humid(1170.92 / 3600, 0.01, 366.45)}
    values, states, _ = solved(case("rotary_dryer", {"outlet_moisture": 0.002, "gas_mass_velocity": 1, "solid_temperature": 335.95}, feeds, solids, package="IDEAL", moisture="water"))
    assert values["outlet_humidity"] == pytest.approx(0.0247, abs=1e-4)
    # The book's balance, 1.005 + 1.88 H and 2501 kJ/kg, gives its 37.8 °C. Air takes 1.005 only near 0 °C: from 38 to 93 °C the reference
    # equations of nitrogen and oxygen (Wolfram ThermodynamicData) give 1.0420 and 0.9268 kJ/(kg K), and with them the gas leaves warmer.
    solid = 453.6 * (1.465 * (62.8 - 26.7) + 4.187 * (0.002 * 62.8 - 0.04 * 26.7))

    def outlet(air):
        return ((air + 1.88 * 0.01) * 93.3 - solid / 1170.92 - 2501 * 0.0147) / (air + 1.88 * 0.0247)

    share = 0.79 * 28.0134 / 28.8503  # of nitrogen, by mass
    assert outlet(1.005) == pytest.approx(37.8, abs=0.1)
    assert states["gas"]["temperature"]["value"] == pytest.approx(273.15 + outlet(share * 1.0420 + (1 - share) * 0.9268), abs=0.3)


def test_rotary_dryer_of_a_published_design():
    """NPTEL, mass transfer operations, module 4, example 2.1: 1200 kg/h dry solid from 0.25 to 0.00301 kg/kg, 26 to 100 °C, 10 560 kg/h of dry air at 135 °C and
    0.015 kg/kg; outlet gas 59.6 °C, saturation temperature 41.3 °C, 1.53 transfer units in three zones, U a 115 W/(m³ K), 13.8 m for a shell of 2 m."""
    solids = {"s": {"mass_flow": 1200 / 3600, "density": 1500, "specific_heat": 850}}
    feeds = {"in": st(299.15, 1.01325e5, 300 / 3600 / 0.01801528, W), "gas_in": humid(10560 / 3600, 0.015, 408.15)}
    values, states, _ = solved(case("rotary_dryer", {"outlet_moisture": 0.00301, "dryer_diameter": 2.0, "solid_temperature": 373.15}, feeds, solids, package="IDEAL", moisture="water"))
    assert values["outlet_humidity"] == pytest.approx(0.04306, abs=2e-4)
    assert states["gas"]["temperature"]["value"] == pytest.approx(332.75, abs=1.0)
    assert values["saturation_temperature"] == pytest.approx(314.45, abs=1.0)  # theirs is read from a chart
    assert values["volumetric_coefficient"] == pytest.approx(115, rel=0.02)
    # one zone against the final driving force instead of three zones: a few per cent more units and length
    assert values["transfer_units"] == pytest.approx(1.53, rel=0.08) and values["equipment_length"] == pytest.approx(13.8, rel=0.08)


def test_falling_rate_of_a_published_batch():
    """Geankoplis, examples 9.6-2 and 9.7-2: 1.85 h from 0.38 to 0.25 kg/kg at 1.51 kg/(m² h), then 4.39 h from 0.195 to 0.04 with a rate linear in the moisture."""
    from opd_engine.unit_models.drying import _surface

    class Case:
        start, surface = 0.38, 300.0

        def latent(self):
            return 2.4e6

    rate = {"film_coefficient": 1.51 / 3600 * 2.4e6 / 100, "critical_moisture": 0.195, "equilibrium_moisture": 0.0}
    hours = lambda x: 399 / 18.58 * _surface(Case(), x, rate, 400.0, 400.0) / 3600  # noqa: E731
    assert hours(0.25) == pytest.approx(1.85, abs=0.01)
    assert hours(0.04) - hours(0.195) == pytest.approx(4.39, abs=0.01)


def test_rotary_dryer_rating_gives_back_the_design():
    design, *_ = solved(EXAMPLES["rotary_dryer"]())
    assert design["volumetric_coefficient"] == pytest.approx(237 / design["equipment_diameter"])
    rated, *_ = solved(case("rotary_dryer", {"dryer_length": design["equipment_length"], "dryer_diameter": design["equipment_diameter"]}, DRYER, SAND, moisture="water"))
    assert rated["outlet_moisture"] == pytest.approx(0.05, abs=1e-6)
    assert "dryer_gas_short" in code(case("rotary_dryer", {"outlet_moisture": 0.0, "gas_mass_velocity": 1}, {**DRYER, "gas_in": st(400, 1.01325e5, 60, {"n2": 0.78, "o2": 0.205, "water": 0.015})}, SAND, moisture="water"))


def test_drying_times():
    """At constant gas temperature the closed form of the constant and the falling rate; along the gas its logarithmic mean."""
    batch, _, result = solved(EXAMPLES["batch_dryer"]())
    Ts = batch["saturation_temperature"]
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.models import load

    th = _Thermo(load(result["document"]))
    latent = (th.flash([0, 0, 1], T=Ts, VF=1.0).H - th.flash([0, 0, 1], T=Ts, VF=0.0).H) / 0.01801528
    rate = 30 * (400 - Ts) / latent
    assert batch["drying_time"] == pytest.approx(10 / rate * (batch["inlet_moisture"] - 0.2 + 0.19 * math.log(0.19 / 0.04)), rel=1e-6)
    assert batch["chambers"] == math.ceil(0.3 * batch["cycle_time"] / 500) and batch["solids_holdup"] == pytest.approx(0.3 * batch["cycle_time"])
    counter, states, _ = solved(case("tunnel_dryer", {**RATE, "critical_moisture": 0.04}, DRYER, SAND, moisture="water"))
    out = states["gas"]["temperature"]["value"]
    mean = (400 - out) / math.log((400 - Ts) / (out - Ts))
    assert counter["drying_surface"] == pytest.approx(0.3 * (counter["inlet_moisture"] - 0.05) * latent / (30 * mean), rel=1e-6)
    along, *_ = solved(case("tunnel_dryer", {**RATE, "critical_moisture": 0.04}, DRYER, SAND, moisture="water", gas_direction="along"))
    assert along["drying_surface"] == pytest.approx(counter["drying_surface"], rel=1e-9)  # only the falling rate feels the direction


# ---- filter (T449)


def filtered():
    doc = one_unit({"id": "U", "type": "filter", "specs": {"solids_recovery": q(1, "1"), "cake_liquid_fraction": q(0.05, "1")}}, WATER, {"in": st(300, 3e5, 100, W)}, ["filtrate", "cake"], "PR")
    doc["streams"][0]["state"]["solids"] = {"chalk": {"mass_flow": 0.04, "density": 2700, "specific_heat": 800}}
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


def test_filter_constants_of_geankoplis():
    """Examples 14.2-1 to 14.2-4: α 1.79e11 m/kg from Kp of the plot, 264.61 s for 3.37 m³ with Kp 37.93 and B 16.10, 194 s of washing, and 6.66 m² of drum."""
    from opd_engine.calc.filter_cycle import constants, per_area

    K, B, _ = constants(8.937e-4, 338e3, 23.47, 1.863e11, 10.63e10, 0)
    assert K / (20 * 0.873) ** 2 == pytest.approx(37.93, rel=0.02) and B / (20 * 0.873) == pytest.approx(16.10, rel=0.02)
    assert 37.93 / 2 * 3.37**2 + 16.10 * 3.37 == pytest.approx(269.7, rel=1e-3)
    assert per_area(269.7, 37.93, 16.10) == pytest.approx(3.37, rel=1e-3)
    assert 0.337 * 4 * (37.93 * 3.37 + 16.10) == pytest.approx(194.0, rel=1e-3)


def test_filter_cycle():
    doc = filtered()
    request = {"unit": "U", "pressure_drop": 2e5, "cake_resistance": 5e10, "medium_resistance": 1e11, "wash_ratio": 0.1, "wash_rate_share": 0.25, "turnaround_time": 1200, "cake_porosity": 0.4}
    a = calculate("filter_cycle", doc, {**request, "filtration_time": 1800})
    v = {k: x["value"] for k, x in a["values"].items()}
    results = doc["results"]["streams"]
    flow = next(results[s["id"]]["volumetric_flow"]["value"] for s in doc["streams"] if s["from"]["port"] == "filtrate")
    assert v["filtrate_per_cycle"] == pytest.approx(flow * v["cycle_time"]) and v["cake_per_cycle"] == pytest.approx(0.04 * v["cycle_time"])
    back = calculate("filter_cycle", doc, {**request, "filter_area": v["filter_area"] * 1.2})
    assert back["ok"]
    best = calculate("filter_cycle", doc, {**request, "filtration_time": v["best_time"]})["values"]
    assert best["filter_area"]["value"] == pytest.approx(v["least_area"])
    for factor in (0.8, 1.25):
        assert calculate("filter_cycle", doc, {**request, "filtration_time": v["best_time"] * factor})["values"]["filter_area"]["value"] > v["least_area"]
    assert calculate("filter_cycle", doc, {**request, "filter_area": v["least_area"] * 0.9})["issues"][0].code == "filter_cycle_small"
    drum = calculate("filter_cycle", doc, {**{k: request[k] for k in ("unit", "pressure_drop", "cake_resistance")}, "mode": "drum", "drum_turn_time": 250, "submerged_share": 0.33})["values"]
    mu = next(results[s["id"]]["viscosity"]["value"] for s in doc["streams"] if s["from"]["port"] == "filtrate")
    # Geankoplis, eq. 14.2-24 without a medium: V/(A t_c) = sqrt(2 f ΔP/(t_c µ α c))
    assert flow / drum["filter_area"]["value"] == pytest.approx(math.sqrt(2 * 0.33 * 2e5 / (250 * mu * 5e10 * 2**0 * 0.04 / flow)))


# ---- input problems


@pytest.mark.parametrize(("doc", "expected"), [
    (lambda: case("gas_cyclone", {}, LIQUID, ORE), "solids_gas_needed"), (lambda: case("hydrocyclone", HYDRO, GAS, ASH), "solids_liquid_needed"),
    (lambda: case("gas_cyclone", {}, GAS, {}), "solids_missing"), (lambda: case("gas_cyclone", {}, GAS, {"a": {"mass_flow": 1, "density": 2000}}), "solids_psd"),
    (lambda: case("gas_cyclone", {}, GAS, {"a": {"mass_flow": 1, "psd": FINE}}), "solids_density"), (lambda: case("hydrocyclone", HYDRO, LIQUID, {"a": {"mass_flow": 1, "density": 900, "psd": FINE}}), "solids_too_light"),
    (lambda: case("sedimenting_centrifuge", {**TUBE, "inner_radius": 0.3}, LIQUID, ORE), "centrifuge_radii"), (lambda: case("thickener", {"underflow_concentration": 100}, LIQUID, ORE, settling=SETTLING), "thickener_underflow"),
    (lambda: case("thickener", {"underflow_concentration": 2700}, LIQUID, ORE, settling=SETTLING), "thickener_too_thick"), (lambda: case("thickener", {"underflow_concentration": 700}, LIQUID, ORE), "thickener_table"),
    (lambda: case("rotary_dryer", {"outlet_moisture": 0.6, "gas_mass_velocity": 1}, DRYER, SAND, moisture="water"), "dryer_target"), (lambda: case("tunnel_dryer", {**RATE, "outlet_moisture": 0.005}, DRYER, SAND, moisture="water"), "dryer_equilibrium"),
])
def test_input_problems(doc, expected):
    assert expected in code(doc())
