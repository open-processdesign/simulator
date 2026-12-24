"""Solids units and calculators at second conditions, against sums and limits worked out here (T913 to T939).

Nothing below reads a coefficient or an equation from the module under test: the numbers are entered again from the cited works."""

import copy
import math
import random

import numpy as np
import pytest

from opd_engine.calc import run as calculate
from opd_engine.runtime import simulate, solids
from opd_engine.unit_models import particles
from test_solids import CRYSTAL as BATCH
from test_solids import FILTER
from test_solids import run as calculator
from test_solids_units import (AIR, ASH, CURVE, DISCS, DRYER, EXAMPLES, FINE, GAS, HYDRO, LIQUID, MOVING, ORE, RATE, ROCK, SAND, SETTLING, TUBE, W, case, code, crystals, filtered, humid, psd,
                               solved)
from test_units_t09 import WATER, one_unit, q, st

TWO = {"sand": {"mass_flow": 3.0, "density": 2650, "specific_heat": 800, "psd": FINE}, "lime": {"mass_flow": 1.0, "density": 2300, "specific_heat": 900, "psd": psd((1e-5, 0.5), (1e-4, 1))}}


def total(states, name):
    return sum(s.get("solids", {}).get(name, {}).get("mass_flow", 0) for s in states.values())


def unit(uid, kind, **specs):
    return {"id": uid, "type": kind, "specs": specs}


def link(sid, a, b):
    (ua, pa), (ub, pb) = a, b
    return {"id": sid, "from": {"unit": ua, "port": pa}, "to": {"unit": ub, "port": pb}}


def plant(units, links, feeds):
    """Water package; `feeds` gives the state of each stream that leaves a feed."""
    base = one_unit({"id": "U", "type": "heater", "specs": {"temperature": q(300, "K")}}, WATER, {"in": st(300, 2e5, 100, W)}, ["out"], "PR")
    links = copy.deepcopy(links)
    for s in links:
        if s["id"] in feeds:
            s["state"] = copy.deepcopy(feeds[s["id"]])
    doc = {**base, "units": units, "streams": links}
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]["results"]


def with_solids(state, solid):
    return {**state, "solids": solid}


def single(kind, specs, feeds, solid):
    """One unit of the reference engine between a feed and its products."""
    units = {"temperature": "K", "pressure": "Pa"}
    doc = one_unit(unit("U", kind, **{k: q(x, units.get(k, "1")) for k, x in specs.items()}), WATER, copy.deepcopy(feeds), ["filtrate", "cake"] if kind == "filter" else ["out"], "PR")
    if solid:
        doc["streams"][0]["state"]["solids"] = copy.deepcopy(solid)
    result = simulate(doc)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    values = {k: x["value"] for k, x in results["units"].get("U", {}).items()}
    return values, {s["from"]["port"]: results["streams"][s["id"]] for s in doc["streams"][1:]}, result


# ---- solids that pass through (T913 to T918)


def test_sensible_heat_of_two_solids():
    """4 kg/s of solids from 300 to 340 K take 40 (3·800 + 900) W more than the water alone; the outlet mass counts both."""
    dry, *_ = single("heater", {"temperature": 340}, {"in": st(300, 2e5, 100, W)}, {})
    wet, states, _ = single("heater", {"temperature": 340}, {"in": st(300, 2e5, 100, W)}, TWO)
    assert wet["duty"] - dry["duty"] == pytest.approx(40 * (3 * 800 + 900))
    assert total(states, "sand") == 3 and total(states, "lime") == 1 and states["out"]["solids"]["sand"]["psd"] == FINE


def test_mixer_warms_solids_and_water_to_one_temperature():
    """Hot sand and cold water: the heat balance with the water's own enthalpy difference from a heater."""
    feeds = {"A": with_solids(st(360, 2e5, 20, W), {"sand": TWO["sand"]}), "B": with_solids(st(300, 2e5, 80, W), {"lime": TWO["lime"]})}
    r = plant([unit("FA", "feed"), unit("FB", "feed"), unit("M", "mixer"), unit("P", "product")],
              [link("A", ("FA", "out"), ("M", "in1")), link("B", ("FB", "out"), ("M", "in2")), link("C", ("M", "out"), ("P", "in"))], feeds)
    T = r["streams"]["C"]["temperature"]["value"]
    water = lambda T0, n: single("heater", {"temperature": T}, {"in": st(T0, 2e5, n, W)}, {})[0]["duty"]  # noqa: E731
    assert 300 < T < 360
    assert water(360, 20) + water(300, 80) + 3 * 800 * (T - 360) + 900 * (T - 300) == pytest.approx(0, abs=1)


@pytest.mark.parametrize("share", [0.0, 0.3, 1.0])
def test_splitter_gives_every_solid_the_same_share(share):
    feeds = {"A": with_solids(st(300, 2e5, 100, W), TWO)}
    r = plant([unit("F", "feed"), unit("S", "splitter", split_out1=q(share, "1")), unit("P", "product"), unit("Q", "product")],
              [link("A", ("F", "out"), ("S", "in")), link("B", ("S", "out1"), ("P", "in")), link("C", ("S", "out2"), ("Q", "in"))], feeds)["streams"]
    for sid, part in (("B", share), ("C", 1 - share)):
        for name, flow in (("sand", 3), ("lime", 1)):
            found = r[sid].get("solids", {}).get(name, {})
            assert found.get("mass_flow", 0) == pytest.approx(part * flow)
            assert not found.get("mass_flow") or found["psd"] == TWO[name]["psd"]


def test_pump_and_valve_carry_solids():
    """Neither unit changes the solids, and the pump's power is that of the liquid: 3 bar on 100 mol/s of water at 75 %."""
    for kind, specs in (("pump", {"pressure": 5e5, "efficiency": 0.75}), ("valve", {"pressure": 1.5e5})):
        clear, a, _ = single(kind, specs, {"in": st(300, 2e5, 100, W)}, {})
        slurry, b, _ = single(kind, specs, {"in": st(300, 2e5, 100, W)}, TWO)
        assert b["out"]["solids"] == TWO and b["out"]["molar_flow"]["value"] == a["out"]["molar_flow"]["value"]
        if kind == "pump":
            assert clear["power"] == pytest.approx(3e5 * 1.801528 / a["out"]["density"]["value"] / 0.75, rel=0.01)


@pytest.mark.parametrize("recovery, wet", [(1.0, 0.0), (0.6, 0.25), (0.0, 0.1)])
def test_filter_shares(recovery, wet):
    _, states, _ = single("filter", {"solids_recovery": recovery, "cake_liquid_fraction": wet}, {"in": st(300, 2e5, 100, W)}, TWO)
    cake, clear = states["cake"], states["filtrate"]
    for name, flow in (("sand", 3), ("lime", 1)):
        assert cake.get("solids", {}).get(name, {}).get("mass_flow", 0) == pytest.approx(recovery * flow)
        assert clear.get("solids", {}).get(name, {}).get("mass_flow", 0) == pytest.approx((1 - recovery) * flow)
    assert cake["molar_flow"]["value"] == pytest.approx(100 * wet, abs=1e-9) and clear["molar_flow"]["value"] == pytest.approx(100 * (1 - wet))


@pytest.mark.parametrize("back, recovery", [(0.5, 0.5), (0.8, 0.3), (0.9, 0.9)])
def test_filtrate_recycle_is_a_geometric_series(back, recovery):
    """Of what enters the filter, (1 − recovery) leaves with the filtrate and `back` of that returns: feed / (1 − back (1 − recovery))."""
    feeds = {"A": with_solids(st(300, 2e5, 100, W), {"sand": TWO["sand"]})}
    r = plant([unit("F", "feed"), unit("M", "mixer"), unit("X", "filter", solids_recovery=q(recovery, "1"), cake_liquid_fraction=q(0.1, "1")), unit("S", "splitter", split_out1=q(back, "1")), unit("K", "product"), unit("L", "product")],
              [link("A", ("F", "out"), ("M", "in1")), link("B", ("M", "out"), ("X", "in")), link("C", ("X", "cake"), ("K", "in")), link("D", ("X", "filtrate"), ("S", "in")), link("E", ("S", "out1"), ("M", "in2")), link("G", ("S", "out2"), ("L", "in"))], feeds)["streams"]
    into = 3 / (1 - back * (1 - recovery))
    assert r["B"]["solids"]["sand"]["mass_flow"] == pytest.approx(into, rel=1e-6)
    assert r["C"]["solids"]["sand"]["mass_flow"] == pytest.approx(recovery * into, rel=1e-6)
    assert r["B"]["molar_flow"]["value"] == pytest.approx(100 / (1 - back * 0.9), rel=1e-6)


# ---- calculators (T919 to T922)


@pytest.mark.parametrize("k", range(6))
def test_crystals_from_two_linear_balances(k):
    """Solute and solvent balances solved as two equations for the crystals and the solvent of the liquor."""
    rnd = random.Random(k)
    feed, x, s, e, R = rnd.uniform(100, 1e4), rnd.uniform(0.3, 0.45), rnd.uniform(0.05, 0.3), rnd.uniform(0, 0.1), rnd.uniform(1, 1.8)
    solvent = feed * (1 - x)
    crystals_, left = np.linalg.solve([[1 / R, s], [1 - 1 / R, 1]], [feed * x, solvent * (1 - e)])
    v, _ = calculator({**BATCH, "feed": feed, "solute_fraction": x, "solubility": s, "evaporated": e, "hydrate_ratio": R})
    assert v["crystals"] == pytest.approx(crystals_) and v["liquor"] == pytest.approx(left * (1 + s))


def test_filter_time_by_integration():
    """dt/dV = µ/(A ΔP) (α c V/A + R) added up in small steps, at another area and pressure."""
    area, drop = 8.0, 1.5e5
    v, r = calculator({**FILTER, "area": area, "pressure_drop": drop})
    c = FILTER["solids_per_filtrate"]
    V = (np.arange(20000) + 0.5) * 3.37 / 20000
    time = np.sum(8.937e-4 / (area * drop) * (1.863e11 * c * V / area + 10.63e10)) * 3.37 / 20000
    assert v["time"] == pytest.approx(time, rel=1e-6)
    no_cloth, _ = calculator({**FILTER, "area": area, "pressure_drop": drop, "medium_resistance": 0.0})
    half, _ = calculator({**FILTER, "area": area, "pressure_drop": drop, "medium_resistance": 0.0, "filtrate_volume": 3.37 / 2})
    assert no_cloth["time"] == pytest.approx(4 * half["time"])


def test_cyclone_laws_of_similarity():
    """Lapple: d50 = (9 µ b / (2 π N v Δρ))^½. Four times the flow in a body twice as wide keeps the speed, so the cut grows by √2 and the pressure drop stays."""
    gas = lambda n: {"in": st(400, 1.2e5, n, {"n2": 0.79, "o2": 0.21})}  # noqa: E731
    a, *_ = solved(case("gas_cyclone", {"cyclone_diameter": 0.5}, gas(40), ASH))
    b, *_ = solved(case("gas_cyclone", {"cyclone_diameter": 1.0}, gas(160), ASH))
    c, *_ = solved(case("gas_cyclone", {"cyclone_diameter": 0.5}, gas(80), ASH))
    assert b["cut_size"] / a["cut_size"] == pytest.approx(math.sqrt(2)) and b["pressure_drop"] == pytest.approx(a["pressure_drop"])
    assert c["cut_size"] / a["cut_size"] == pytest.approx(1 / math.sqrt(2)) and c["pressure_drop"] / a["pressure_drop"] == pytest.approx(4)
    assert a["collection_efficiency"] < c["collection_efficiency"] < 1


# ---- sizes (T923, T924)


def test_mixed_sizes_are_the_weighted_curve():
    from opd_engine.flowsheet_solids import _mix

    a, b = TWO["sand"], {**TWO["sand"], "mass_flow": 1.0, "psd": psd((3e-6, 0.3), (3e-5, 1))}
    mixed = _mix([{"sand": a}, {"sand": b}])["sand"]
    assert mixed["mass_flow"] == 4
    for d in (2e-6, 3e-6, 1e-5, 3e-5, 1e-4):
        assert particles.finer(mixed, d) == pytest.approx((3 * particles.finer(a, d) + particles.finer(b, d)) / 4)


@pytest.mark.parametrize("name", ["gas_cyclone", "electrostatic_precipitator", "bag_filter", "hydrocyclone", "sedimenting_centrifuge", "thickener", "screen"])
def test_every_separator_keeps_every_class(name):
    doc = EXAMPLES[name]()
    feed = next(s for s in doc["streams"] if s.get("state", {}).get("solids"))["state"]["solids"]
    _, states, result = solved(doc)
    for key, solid in feed.items():
        outs = [s["solids"][key] for s in states.values() if s.get("solids", {}).get(key, {}).get("mass_flow")]
        assert sum(o["mass_flow"] for o in outs) == pytest.approx(solid["mass_flow"], rel=1e-9)
        for row in solid["psd"]:
            kept = sum(o["mass_flow"] * particles.finer(o, row["size"]) for o in outs)
            assert kept == pytest.approx(solid["mass_flow"] * row["passing"], rel=1e-6, abs=1e-9)
    assert abs(result["document"]["results"]["balance"]["overall"]["mass_error"]["value"]) < 1e-8


# ---- crystalliser and dryers of the flowsheet (T925 to T928)


@pytest.mark.parametrize("T", [295.0, 305.0, 310.0])
def test_crystalliser_at_other_temperatures(T):
    """Straight line of the solubility table; anhydrous crystals: what the water cannot hold."""
    v, states, _ = solved(crystals(temperature=T))
    limit = 1.08 + (1.67 - 1.08) * (T - 293.15) / 20
    assert v["mother_liquor_solubility"] == pytest.approx(limit)
    assert v["crystal_flow"] == pytest.approx(40 * 0.0600553 - limit * 60 * 0.01801528, rel=1e-4)
    slurry = states["slurry"]
    assert slurry["mass_flow"]["value"] + v["crystal_flow"] == pytest.approx(40 * 0.0600553 + 60 * 0.01801528, rel=1e-5)


@pytest.mark.parametrize("kind, specs", [("rotary_dryer", {"gas_mass_velocity": 1}), ("tunnel_dryer", RATE), ("batch_dryer", {**RATE, "batch_mass": 500, "turnaround_time": 1800})])
def test_water_balance_of_every_dryer(kind, specs):
    feeds = {"in": st(300, 1.01325e5, 0.3 * 0.5 / 0.01801528, W), "gas_in": humid(8, 0.008, 390)}
    v, states, _ = solved(case(kind, {**specs, "outlet_moisture": 0.08}, feeds, SAND, moisture="water"))
    gone = 0.3 * (0.5 - 0.08)
    assert v["evaporated_mass_flow"] == pytest.approx(gone, rel=1e-5)
    assert v["outlet_humidity"] == pytest.approx(0.008 + gone / 8, rel=1e-3)
    assert states["solid"]["solids"]["sand"]["mass_flow"] == 0.3 and states["solid"]["mass_flow"]["value"] == pytest.approx(0.3 * 0.08, rel=1e-5)
    assert states["gas"]["temperature"]["value"] < 390


def test_dryer_cools_the_gas_by_the_latent_heat():
    """Adiabatic: 8 kg/s of air at about 1.02 kJ/(kg K) gives the 0.126 kg/s of water about 2.4 MJ/kg."""
    feeds = {"in": st(300, 1.01325e5, 0.3 * 0.5 / 0.01801528, W), "gas_in": humid(8, 0.008, 390)}
    _, states, result = solved(case("rotary_dryer", {"gas_mass_velocity": 1, "outlet_moisture": 0.08}, feeds, SAND, moisture="water"))
    assert 390 - states["gas"]["temperature"]["value"] == pytest.approx(0.126 * 2.45e6 / (8 * 1020), rel=0.08)
    assert abs(result["document"]["results"]["balance"]["overall"]["energy_error"]["value"]) < 1


def test_batch_size_sets_chambers_and_holdup():
    small, *_ = solved(EXAMPLES["batch_dryer"]())
    large, *_ = solved(case("batch_dryer", {**RATE, "batch_mass": 1000, "turnaround_time": 1800}, DRYER, SAND, moisture="water"))
    assert large["drying_time"] == pytest.approx(small["drying_time"]) and large["cycle_time"] == pytest.approx(large["drying_time"] + 1800)
    assert large["chambers"] == math.ceil(0.3 * large["cycle_time"] / 1000) <= small["chambers"]


# ---- gas cleaning (T929, T932, T933)


def test_cyclones_in_parallel_and_in_series():
    one, first, _ = solved(EXAMPLES["gas_cyclone"]())
    # the gas of the first cyclone goes through a second one like it: what is left is the product of the penetrations, class by class
    left = first["gas"]["solids"]["ash"]
    by_hand = sum(f * (1 - 1 / (1 + (one["cut_size"] / d) ** 2)) ** 2 for _, d, f in particles.classes(ASH["ash"]))
    _, second, _ = solved(case("gas_cyclone", {"cyclone_diameter": one["equipment_diameter"]}, GAS, {"ash": left}))
    assert second["gas"]["solids"]["ash"]["mass_flow"] / 0.01 == pytest.approx(by_hand, rel=0.02)


def test_bag_filter_sizes():
    """Area = flow / speed; the cake's drop grows with the time between pulses and the square of the speed."""
    base = {"cloth_velocity": 0.02, "pulse_pressure": 6e5, "dust_cake_resistance": 1e5, "cleaning_interval": 600, "dust_efficiency": 0.999}
    a, states, result = solved(case("bag_filter", base, GAS, ASH))
    b, *_ = solved(case("bag_filter", {**base, "cleaning_interval": 1200}, GAS, ASH))
    feed = next(s for s in result["document"]["streams"] if s["to"]["unit"] == "U")
    flow = result["document"]["results"]["streams"][feed["id"]]["volumetric_flow"]["value"]
    assert a["filter_area"] == pytest.approx(flow / 0.02, rel=1e-6)
    assert b["fabric_drop"] - a["fabric_drop"] == pytest.approx(1e5 * 0.01 / flow * 0.02**2 * 600, rel=1e-6)
    assert states["gas"]["solids"]["ash"]["mass_flow"] == pytest.approx(1e-5)


def test_precipitator_law_of_deutsch():
    """Twice the plates square the penetration (one migration velocity for all sizes)."""
    a, *_ = solved(case("electrostatic_precipitator", {"dust_efficiency": 0.9, "migration_velocity": 0.1}, GAS, ASH))
    b, *_ = solved(case("electrostatic_precipitator", {"collecting_area": 2 * a["plate_area"], "migration_velocity": 0.1}, GAS, ASH))
    assert b["collection_efficiency"] == pytest.approx(0.99)
    assert a["specific_collecting_area"] == pytest.approx(math.log(10) / 0.1)


# ---- solids in liquids (T930, T931, T937, T938)


def test_hydrocyclones_in_parallel():
    """The same slurry over four cyclones instead of two: half the flow each, Plitt's cut grows by 2^0.45 and the drop falls by about 2^1.78."""
    two, *_ = solved(EXAMPLES["hydrocyclone"]())
    four, *_ = solved(case("hydrocyclone", {**HYDRO, "count": 4}, LIQUID, ORE))
    assert two["pressure_drop"] / four["pressure_drop"] == pytest.approx(2**1.78, rel=0.02)
    assert four["cut_size"] / two["cut_size"] == pytest.approx(2**0.45, rel=0.02)


@pytest.mark.parametrize("specs, options", [(TUBE, {}), (DISCS, {"bowl": "disc"})])
def test_centrifuge_speed(specs, options):
    """Σ goes with the square of the speed, so the critical size goes with its inverse."""
    slow, a, _ = solved(case("sedimenting_centrifuge", specs, LIQUID, ORE, **options))
    fast, b, _ = solved(case("sedimenting_centrifuge", {**specs, "rotation_speed": 2 * specs["rotation_speed"]}, LIQUID, ORE, **options))
    assert fast["sigma_area"] / slow["sigma_area"] == pytest.approx(4)
    assert slow["critical_size"] / fast["critical_size"] == pytest.approx(2, rel=0.06)  # the faster bowl warms the liquid more
    assert total(b, "ore") == pytest.approx(10) and b["cake"]["solids"]["ore"]["mass_flow"] > a["cake"]["solids"]["ore"]["mass_flow"]


def test_thickener_area_from_the_flux_curve():
    """Largest G (1/C − 1/C_u)/v over the table between feed and underflow; twice the solids at the same strength need twice the area."""
    v, *_ = solved(EXAMPLES["thickener"]())
    rows = [10 * (1 / r["concentration"] - 1 / 700) / r["velocity"] for r in SETTLING]
    assert v["thickener_area"] >= max(rows) * (1 - 1e-9) or v["thickener_area"] == pytest.approx(max(rows), rel=0.05)
    double, *_ = solved(case("thickener", {"underflow_concentration": 700}, {"in": st(300, 3e5, 4000, W)}, {"ore": {**ORE["ore"], "mass_flow": 20}}, settling=SETTLING))
    assert double["thickener_area"] == pytest.approx(2 * v["thickener_area"], rel=1e-6)


@pytest.mark.parametrize("n, wash", [(1, 5.0), (2, 20.0), (3, 15.0)])
def test_washing_stage_by_stage(n, wash):
    """Counter-current stages as linear equations in the strength of the liquid; 10 kg/s of solids keep 5 kg/s of liquid."""
    held, feed = 5.0, 5.0
    A, b = np.zeros((n, n)), np.zeros(n)
    for i in range(n):  # stage i gets solids from i − 1 and liquid from i + 1
        A[i, i] = held + wash
        if i:
            A[i, i - 1] = -held
        else:
            b[i] = feed
        if i + 1 < n:
            A[i, i + 1] = -wash
    left = held * np.linalg.solve(A, b)[-1] / feed
    doc = case("washing_thickeners", {"underflow_liquid_ratio": 0.5, "wash_stages": n}, {"in": st(300, 3e5, feed / 0.01801528, W), "wash_in": st(300, 3e5, wash / 0.01801528, W)}, ORE)
    v, states, _ = solved(doc)
    assert 1 - v["washed_out"] == pytest.approx(left, rel=1e-4)
    assert sum(s["mass_flow"]["value"] for s in states.values()) == pytest.approx(feed + wash, rel=1e-6)


# ---- sizes made smaller (T934 to T936)


@pytest.mark.parametrize("target", [0.002, 0.01])
def test_crusher_work_of_bond(target):
    """W = 10 W_i (1/√P − 1/√F) with sizes in µm; the feed's 80 % size read from its curve."""
    v, states, _ = solved(case("crusher", {"product_size": target, "work_index": 46800}, MOVING, ROCK))
    F = particles.passing_size(ROCK["ore"], 0.8)
    assert v["specific_work"] == pytest.approx(46800 * 10 * (1 / math.sqrt(target * 1e6) - 1 / math.sqrt(F * 1e6)), rel=1e-6)
    assert particles.passing_size(states["out"]["solids"]["ore"], 0.8) == pytest.approx(target, rel=0.01)


def test_mill_grinds_finer_with_time():
    feed = {"ore": {**ROCK["ore"], "psd": psd((0.001, 0.4), (0.004, 1))}}
    sizes = []
    for t in (0.001, 300, 600, 1200):
        _, states, _ = solved(case("ball_mill", {"residence_time": t, "work_index": 46800}, MOVING, feed))
        assert total(states, "ore") == pytest.approx(10)
        sizes.append(particles.passing_size(states["out"]["solids"]["ore"], 0.8))
    assert sizes[0] == pytest.approx(particles.passing_size(feed["ore"], 0.8), rel=0.05)
    assert sizes == sorted(sizes, reverse=True) and sizes[-1] < 0.7 * sizes[0]


def test_two_screens_in_a_row():
    """At the limit of many chances a screen cuts at its opening: 70 % is finer than 20 mm and 20 % than 5 mm."""
    first, a, _ = solved(case("screen", {"screen_opening": 0.02, "wire_diameter": 0.003, "chances": 1e5}, MOVING, ROCK))
    second, *_ = solved(case("screen", {"screen_opening": 0.005, "wire_diameter": 0.001, "chances": 1e5}, MOVING, a["undersize"]["solids"]))
    assert first["undersize_flow"] == pytest.approx(7, rel=0.02) and second["undersize_flow"] == pytest.approx(2, rel=0.02)


# ---- filter cycle (T939)


def test_filter_cycle_by_hand():
    """V²K/2A² + V B/A = t without washing, at three pressures; an incompressible cake halves its time at twice the pressure."""
    doc = filtered()
    streams = doc["results"]["streams"]
    clear = next(streams[s["id"]] for s in doc["streams"] if s["from"]["port"] == "filtrate")
    flow, mu = clear["volumetric_flow"]["value"], clear["viscosity"]["value"]
    for drop in (1e5, 2e5, 4e5):
        v = calculate("filter_cycle", doc, {"unit": "U", "pressure_drop": drop, "cake_resistance": 5e10, "medium_resistance": 1e11, "filtration_time": 1800, "turnaround_time": 1200, "wash_ratio": 0.0})["values"]
        per_area = v["filtrate_per_cycle"]["value"] / v["filter_area"]["value"]
        assert mu / drop * (5e10 * 0.04 / flow * per_area**2 / 2 + 1e11 * per_area) == pytest.approx(1800, rel=1e-6)
        assert v["cycle_time"]["value"] == pytest.approx(3000)


# ---- nothing to separate, or impossible (all units)


@pytest.mark.parametrize("name", ["gas_cyclone", "bag_filter", "electrostatic_precipitator", "hydrocyclone", "sedimenting_centrifuge", "thickener", "washing_thickeners", "crusher", "ball_mill", "screen", "rotary_dryer", "tunnel_dryer",
                                  "batch_dryer"])
def test_without_solids_the_unit_says_so(name):
    doc = EXAMPLES[name]()
    for s in doc["streams"]:
        s.get("state", {}).pop("solids", None)
    assert "solids_missing" in code(doc)


def test_calculators_refuse_impossible_numbers():
    for request in ({**BATCH, "solute_fraction": 1.2}, {**FILTER, "area": -1.0}):
        answer = solids({}, request)
        assert not answer["ok"] and answer["issues"]
