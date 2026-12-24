"""Equipment against measurements and prices that the engine was not built from (T529 to T533, T536).

Every number of a reference was read in the source named beside it. A miss is stated in the test with its size, so
that a change for the better or the worse shows; docs/VALIDATION.md explains them.
"""

import math
import statistics

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.hx_geometry import Fluid, overall_u, parse, shell_side, tube_side
from opd_engine.costing import _DATA, _base_cost
from opd_engine.fluidised_bed import fluidised_bed
from opd_engine.packed_bed import packed_bed
from opd_engine.piping import TWO_PHASE_METHODS, _two_phase
from opd_engine.pumps import PumpCurve, _Monotone
from opd_engine.runtime import compressor_map, shell_tube
from opd_engine.unit_models.slurry import plitt
from opd_engine.calc import run as calculate
from test_solids_units import AIR, DRY, case, solved
from test_units_t09 import one_unit, q, st

R, INCH, FOOT, POUND, GPM, PSI, HP = 8.314462618, 0.0254, 0.3048, 0.45359237, 6.30902e-5, 6894.757293, 745.69987
BTU = 5.678263  # W/(m² K) in one Btu/(h ft² °F)


# ---- packed bed (T529)

# Ammonia over an iron catalyst: 80, 45 and 10 bar gauge; H2/N2 of the feed; °C; mole fraction of NH3 0.046, 0.115, 0.183, 0.251,
# 0.320 and 0.363 m into the bed. Sustainable Energy & Fuels (2024), doi 10.1039/d4se00254g, table S3.
DEPTH = (0.046, 0.115, 0.183, 0.251, 0.320, 0.363)
AMMONIA = [
    (10, 1.5, 346, 0.0070, 0.0122, 0.0155, 0.0182, 0.0204, 0.0212), (10, 3, 346, 0.0064, 0.0116, 0.0146, 0.0174, 0.0197, 0.0205),
    (10, 1.5, 396, 0.0146, 0.0222, 0.0256, 0.0283, 0.0306, 0.0314), (10, 3, 396, 0.0142, 0.0219, 0.0258, 0.0287, 0.0312, 0.0320),
    (45, 1.5, 346, 0.0164, 0.0273, 0.0338, 0.0401, 0.0454, 0.0470), (45, 3, 346, 0.0137, 0.0248, 0.0309, 0.0368, 0.0423, 0.0442),
    (45, 1.5, 396, 0.0352, 0.0522, 0.0611, 0.0680, 0.0743, 0.0764), (45, 1.5, 447, 0.0496, 0.0668, 0.0724, 0.0762, 0.0783, 0.0789),
    (45, 3, 450, 0.0498, 0.0684, 0.0759, 0.0809, 0.0840, 0.0851), (80, 1.5, 346, 0.0170, 0.0306, 0.0384, 0.0472, 0.0576, 0.0608),
    (80, 3, 346, 0.0099, 0.0230, 0.0306, 0.0415, 0.0516, 0.0550), (80, 1.5, 396, 0.0471, 0.0706, 0.0828, 0.0925, 0.1002, 0.1029),
    (80, 3, 396, 0.0429, 0.0653, 0.0764, 0.0853, 0.0935, 0.0967), (80, 3, 446, 0.0707, 0.0991, 0.1124, 0.1215, 0.1273, 0.1293)]
BED, CATALYST, FEED = 0.363, 0.0094, 2.8 / 3600  # m, kg, mol/s


def ammonia_request(gauge, ratio, celsius):
    """The paper's own rate for N2 + 3 H2 = 2 NH3, r = k [K a_N2^0.5 (a_H2^1.5/a_NH3)^0.5 − (a_NH3/a_H2^1.5)^0.5]/(1 + K3 a_NH3^0.261).

    Written with positive orders: both sides times p_H2^0.75 p_NH3^0.5, and a factor so large that the 1 of the denominator no longer counts.
    K of half a mole of nitrogen from Gillespie and Beattie (1930). Pressures in Pa, constants in bar."""
    T, P, bar, large = celsius + 273.15, (gauge + 1.01325) * 1e5, 1e-5, 1e4
    K = 10 ** (-2.691122 * math.log10(T) - 5.519265e-5 * T + 1.848863e-7 * T * T + 2001.6 / T + 2.6899) / 1.01325
    k = 3.35e9 * math.exp(-1.44e5 / (R * T))
    held = math.exp(-24.4 / R + 1.56e4 / (R * T))
    law = {"stoichiometry": {"n2": -1, "h2": -3, "nh3": 2}, "per": "catalyst_mass", "basis": "partial_pressure",
           "k0": large * k * K * bar**2, "orders": {"n2": 0.5, "h2": 1.5}, "reverse": {"k0": large * k * bar, "orders": {"nh3": 1}},
           "adsorption": {"terms": [{"K0": large * bar**1.25, "orders": {"h2": 0.75, "nh3": 0.5}},
                                    {"K0": large * held * bar**1.511, "orders": {"h2": 0.75, "nh3": 0.761}}]}}
    flows = {"n2": FEED / (1 + ratio), "h2": FEED * ratio / (1 + ratio), "nh3": 0}
    return {"length": BED, "diameter": 0.008, "particle_diameter": 3.75e-4, "voidage": 0.4, "inlet_flows": flows, "temperature": T, "pressure": P,
            "mass_flow": flows["n2"] * 0.0280134 + flows["h2"] * 0.00201588, "viscosity": 2.5e-5, "molar_cp": 31, "pressure_drop": False,
            "isothermal": True, "catalyst_density": CATALYST / (math.pi * 0.008**2 / 4 * BED), "reactions": [law]}


def ammonia_profile(*conditions):
    result = packed_bed(ammonia_request(*conditions))
    assert result["ok"], result["issues"]
    flows = result["profiles"]["flows"]
    share = [flows["nh3"][k] / sum(f[k] for f in flows.values()) for k in range(41)]
    line = _Monotone(result["profiles"]["position"], share)
    return [line(z) for z in DEPTH]


def test_ammonia_along_a_packed_bed():
    """The authors state a root mean square error of 0.43 % NH3 with their own program over all points."""
    errors = [p - m for row in AMMONIA for p, m in zip(ammonia_profile(*row[:3]), row[3:])]
    assert math.sqrt(statistics.mean(e * e for e in errors)) == pytest.approx(0.0047, abs=0.0002)
    assert max(map(abs, errors)) < 0.013  # 80 bar and 396 °C, first sample: 3.5 % where 4.7 % was measured


# Oxygen and ammonia over a catalyst of 105 µm in a bed of 11.4 cm (Massimilla and Johnstone, 1961), data as in Fogler, Elements of Chemical Reaction Engineering, example R12-2.
# The shape factor of 0.6 enters by the size of the sphere with the same surface per volume.
OXIDATION = {"superficial_velocity": 0.0801, "bed_height": 0.632, "bed_area": math.pi * 0.114**2 / 4, "particle_diameter": 0.6 * 1.05e-4, "bubble_diameter": 0.0487,
             "particle_density": 2060, "gas_density": 0.785, "gas_viscosity": 2.98e-5, "minimum_voidage": 0.657, "rate_constant": 0.0858 / 2060, "gas_diffusivity": 0.61e-4}


def test_ammonia_oxidation_in_a_fluidised_bed():
    """Measured conversion 22 %; Fogler's hand calculation, with some catalyst in bubbles and clouds, gives 20 %. This model keeps all of it in the emulsion."""
    result = fluidised_bed(OXIDATION)
    assert result["ok"] and result["regime"] == "bubbling"
    assert result["minimum_fluidisation_velocity"] == pytest.approx(0.0148, rel=0.01)  # Fogler
    assert result["bubble_velocity"] == pytest.approx(0.556, rel=0.01)
    assert result["catalyst_mass"] == pytest.approx(4, rel=0.02)
    assert result["conversion"] == pytest.approx(0.174, abs=0.002)  # 0.22 measured: 21 % too low


# ---- heat exchangers (T530)

# Primary exchanger of the Molten Salt Reactor Experiment: 159 U-tubes, fuel salt in the shell, coolant salt in the tubes. Area, flows, salt
# properties and measured coefficient: Gabbard, ORNL-TM-3002 (1970), tables II and IV; tube, pitch, shell and baffles: chinaRxiv 202405.00114, table 1;
# wall: Hastelloy N at 600 °C, Haynes International.
_SALT = lambda gpm, rho, cp, mu, k: Fluid(gpm * GPM * rho * 16.018463, rho * 16.018463, cp * 4186.8, mu * POUND / FOOT / 3600, k * 1.730735)  # noqa: E731
FUEL, COOLANT = _SALT(1200, 141.2, 0.473, 18.7, 0.832), _SALT(850, 123.1, 0.577, 23.6, 0.659)
MSRE = {"shell_inner_diameter": 0.4064, "tube_outer_diameter": 0.0127, "tube_inner_diameter": 0.0127 - 2 * 0.001067, "tube_count": 318,
        "tube_length": 25.9 / (318 * math.pi * 0.0127), "pitch": 0.019685, "layout": "triangular", "baffle_spacing": 0.3048}


def test_overall_coefficient_of_a_reactor_heat_exchanger():
    """Measured: 646 to 675, on average 656 Btu/(h ft² °F) in eight measurements at 8 MW. The laboratory's own design equations gave 618."""
    exchanger = parse({**MSRE, "tube_passes": 2, "wall_conductivity": 20.3})
    tubes, shell = tube_side(COOLANT, exchanger, True)["h"], shell_side(FUEL, exchanger)["h"]
    assert overall_u(exchanger, tubes, shell) / BTU == pytest.approx(656, rel=0.07)  # Kern: 5 % low
    assert overall_u(exchanger, tubes, shell) / BTU == pytest.approx(618, rel=0.02)
    fluid = {"mass_flow": FUEL.m, "density": FUEL.rho, "viscosity": FUEL.mu, "heat_capacity": FUEL.cp, "conductivity": FUEL.k}
    bell = shell_tube({"geometry": {**MSRE, "baffle_cut": 0.25}, "shell_fluid": fluid, "tube_fluid_density": COOLANT.rho})  # cut of 25 % assumed
    assert bell["ok"], bell["issues"]
    assert overall_u(exchanger, tubes, bell["values"]["h"]["value"]) / BTU == pytest.approx(656, rel=0.10)  # Bell and Delaware: 8 % high


def test_warm_water_in_plain_titanium_tubes():
    """Evaporator of 388 tubes in four passes, 3200 gal/min of water at 80 °F: 1295 Btu/(h ft² °F) and 4.0 psi over the whole unit. Argonne, OSTI 5908907, table 3.

    The film is the authors' split of the measured overall coefficient."""
    exchanger = parse({"tube_outer_diameter": 1.5 * INCH, "tube_inner_diameter": 1.43 * INCH, "tube_length": 55 * INCH, "tube_count": 388, "tube_passes": 4, "pitch": 2 * INCH,
                       "shell_inner_diameter": 1, "baffle_spacing": 0.5, "tube_side": "hot"})
    side = tube_side(Fluid(3200 * GPM * 996.5, 996.5, 4181, 8.51e-4, 0.6106), exchanger, False)
    assert side["velocity"] / FOOT == pytest.approx(6.5, rel=0.02)
    assert side["h"] / BTU == pytest.approx(1019, rel=0.01)  # 21 % below the measurement, on the safe side
    assert side["pressure_drop"] / PSI == pytest.approx(2.90, rel=0.01)  # nozzles and heads are not in it


# ---- pumps and compressors (T531)

# Air through one transonic stage at 100 % speed, from choke to stall, then the point nearest stall at 80, 60 and 50 %: speed in rev/min, flow in kg/s,
# total pressure ratio, total temperature ratio, adiabatic efficiency. Moore and Reid, NASA TP-1974 (1982), table IV.
STAGE = [(17188.7, 20.94, 1.730, 1.207, 0.818), (17188.7, 20.83, 1.817, 1.227, 0.821), (17188.7, 20.69, 1.852, 1.235, 0.821), (17188.7, 20.46, 1.874, 1.240, 0.818),
         (17188.7, 20.26, 1.887, 1.244, 0.815), (13737.4, 16.10, 1.509, 1.147, 0.846), (10293.3, 10.84, 1.253, 1.083, 0.801), (8624.9, 9.03, 1.170, 1.058, 0.794)]


def air(unit=None, flow=1000.0):
    outlets = ["out"]
    return one_unit(unit or {"id": "U", "type": "valve", "specs": {"pressure": q(101300, "Pa")}}, AIR[:2], {"in": st(288.15, 101325, flow, DRY)}, outlets, "PR")


@pytest.mark.parametrize("speed, flow, ratio, warmer, efficiency", STAGE)
def test_temperature_behind_a_compressor_stage(speed, flow, ratio, warmer, efficiency):
    unit = {"id": "U", "type": "compressor", "specs": {"pressure": q(ratio * 101325, "Pa"), "efficiency": q(efficiency, "1")}}
    values, states, _ = solved(air(unit))
    assert states["out"]["temperature"]["value"] / 288.15 == pytest.approx(warmer, abs=0.0015)


def test_compressor_at_another_speed():
    """The full-speed line alone, moved to 80 % speed by the similarity laws, against the point measured there."""
    document = solved(air(flow=16.10 / 0.0288504))[2]["document"]
    gas, cp = R / 0.0288504, 3.5 * R / 0.0288504  # J/(kg K), air of the test
    points = []
    for _, flow, ratio, warmer, _ in reversed(STAGE[:5]):
        polytropic = math.log(ratio) / 3.5 / math.log(warmer)
        points.append({"flow": flow * gas * 288.15 / 101325, "head": polytropic * cp * 288.15 * (warmer - 1), "efficiency": polytropic})
    lines = [{"speed": 17188.7 * s, "points": [{**p, "flow": p["flow"] * s, "head": p["head"] * s * s} for p in points]} for s in (0.5, 1)]
    speed, _, ratio, warmer, _ = STAGE[5]
    result = compressor_map(document, {"type": "rate", "stream": "IN0", "speed": speed, "lines": lines})
    assert result["ok"], result["issues"]
    values = {k: x["value"] for k, x in result["values"].items()}
    assert values["flow"] == pytest.approx(values["surge_flow"], rel=0.01)  # the point is the one nearest stall
    assert values["pressure_ratio"] == pytest.approx(ratio, rel=0.015)  # 1.0 % high
    assert values["discharge_temperature"] / 288.15 - 1 == pytest.approx(warmer - 1, rel=0.07)  # 5.8 % high


# Centrifugal pump with an 11-inch impeller in water, two speeds: gal/min, ft, efficiency. Smith, ORNL-TM-79 (1962), table III, no prerotation baffle; only rows whose flow,
# head and water power agree. The speeds are not readable in the scan, so their ratio is found from the heads (one number from four points).
FAST = [(831, 57.68, 0.661), (1160, 56.93, 0.768), (1409, 55.24, 0.836), (1558, 52.50, 0.846), (1746, 48.05, 0.845), (1932, 43.57, 0.809)]
SLOW = [(753, 45.73, 0.659), (1097, 44.55, 0.797), (1598, 36.51, 0.857), (1696, 34.48, 0.835)]


def test_affinity_laws_against_a_pump_at_two_speeds():
    from scipy.optimize import minimize_scalar

    curve = [{"flow": a * GPM, "head": b * FOOT, "efficiency": c} for a, b, c in FAST]
    miss = lambda r: [PumpCurve(curve, r).head(a * GPM) / (b * FOOT) - 1 for a, b, _ in SLOW]  # noqa: E731
    ratio = minimize_scalar(lambda r: sum(e * e for e in miss(r)), bounds=(0.85, 0.9), method="bounded").x
    assert ratio == pytest.approx(1150 / 1300, rel=0.005)  # two of the speeds the report names; not used above
    assert max(map(abs, miss(ratio))) < 0.01
    assert max(abs(PumpCurve(curve, ratio).efficiency(a * GPM) - c) for a, _, c in SLOW) < 0.025


# ---- two phases in a pipe (T532)

# Air and water in 19 1/4 in. of level 1 inch schedule 40 iron pipe. Water in gal/min: air in lb/s, mean pressure in psia, measured drop in 0.001 psi/ft.
# Gossage, Two-phase pressure losses in valves, M.S. thesis, Georgia Institute of Technology (1957), table 1, runs 10 to 67. Left out: runs 15, 16, 28, 30 and 31,
# where the printed drop is not the printed multiplier times the liquid's drop.
AIR_WATER = {
    2: [(0.0031, 14.9, 12.44), (0.0056, 14.9, 18.7), (0.0086, 14.9, 25.53), (0.0125, 14.9, 34.05), (0.0166, 15.7, 41.6)],
    4: [(0.0032, 14.6, 27.88), (0.006, 16.0, 40.57), (0.0094, 16.0, 55.81), (0.0131, 17.5, 69.15), (0.0178, 18.5, 85.1), (0.0225, 18.5, 102.5), (0.0285, 18.6, 123.47)],
    6: [(0.0036, 15.1, 48.61), (0.0065, 17.5, 66.7), (0.0101, 18.7, 87.14), (0.0138, 19.3, 108.0), (0.0245, 20.3, 163.47)],
    8: [(0.0068, 18.4, 95.55), (0.0107, 18.5, 128.38), (0.0152, 18.9, 162.26), (0.0202, 21.3, 191.67), (0.0266, 24.8, 221.87), (0.0342, 25.3, 266.86)],
    10: [(0.0038, 18.2, 91.65), (0.0073, 20.0, 128.24), (0.0112, 19.6, 169.52), (0.0165, 21.2, 214.53), (0.022, 26.7, 241.7), (0.0283, 28.1, 285.2), (0.0354, 30.5, 327.42)],
    12: [(0.0041, 18.7, 121.25), (0.0077, 21.3, 164.09), (0.0127, 23.7, 215.28), (0.0179, 26.5, 260.04), (0.0245, 28.0, 317.79), (0.0306, 33.6, 349.28), (0.0382, 34.9, 405.7)],
    14: [(0.0041, 20.5, 147.38), (0.0078, 22.3, 199.78), (0.0127, 25.0, 256.36), (0.0181, 26.4, 316.76), (0.0243, 31.9, 362.4), (0.0311, 35.3, 415.44), (0.0382, 37.7, 471.04)],
    20: [(0.0049, 24.3, 256.33), (0.0094, 26.5, 339.82), (0.0146, 30.7, 415.13), (0.0217, 35.7, 503.85), (0.0285, 39.8, 580.56), (0.036, 44.4, 654.96), (0.0443, 47.1, 741.88)],
    30: [(0.0059, 32.8, 482.44), (0.011, 36.3, 606.51)],
}


def test_air_and_water_in_a_level_pipe():
    bore = 1.049 * INCH
    ratios = {m: [] for m in TWO_PHASE_METHODS}
    for gallons, rows in AIR_WATER.items():
        for gas, psia, measured in rows:
            water, wind, P = gallons * GPM * 998, gas * POUND, psia * PSI
            state = {"x": wind / (water + wind), "rho_l": 998, "rho_g": P * 0.02896 / (R * 293), "mu_l": 1e-3, "mu_g": 1.82e-5, "sigma": 0.0728, "P": P}
            for m in ratios:
                ratios[m].append(_two_phase(state, water + wind, bore, 4.6e-5, FOOT, 0, m)["friction"] / (measured * 1e-3 * PSI))
    assert {m: round(statistics.mean(r), 2) for m, r in ratios.items()} == {
        "Beggs-Brill": 1.34, "Lockhart_Martinelli": 0.82, "Friedel": 1.38, "Muller_Steinhagen_Heck": 1.57, "Chisholm": 1.52}
    assert min(ratios["Beggs-Brill"]) > 1 and max(ratios["Beggs-Brill"]) < 2  # the method the app opens with is on the safe side
    assert min(ratios["Lockhart_Martinelli"]) > 0.6 and max(ratios["Lockhart_Martinelli"]) < 1.1


# ---- solids (T533)

# Pressure drop of a 0.15 m cyclone 2D2D, whose inlet, outlet, barrel and cone have Lapple's proportions: m/s, Pa. L. Wang, Theoretical study of cyclone design,
# dissertation, Texas A&M University (2004), table 14.
CYCLONE = [(4.1, 56), (5.0, 100), (7.9, 199), (9.4, 249), (9.8, 299), (10.6, 405), (11.4, 498), (12.8, 623), (13.6, 697), (14.7, 784), (15.2, 909), (16.0, 1046), (17.1, 1220), (17.7, 1320), (18.5, 1444)]


def dusty(velocity):
    flow = velocity * 0.125 * 0.15**2 * 101325 / (R * 294.15)
    dust = {"d": {"mass_flow": 1e-5, "density": 1000, "psd": [{"size": 1e-6, "passing": 0.1}, {"size": 1e-5, "passing": 1}]}}
    return solved(case("gas_cyclone", {"cyclone_diameter": 0.15}, {"in": st(294.15, 101325, flow, DRY)}, dust))[0]


def test_measured_drop_and_cut_of_a_cyclone():
    values = [(dusty(v), p) for v, p in CYCLONE]
    ratios = [x["pressure_drop"] / p for x, p in values]
    assert all(1.1 < r < 1.35 for (v, _), r in zip(CYCLONE, ratios) if v > 10)  # eight velocity heads against 6.0 to 7.0 measured
    assert max(ratios) == pytest.approx(1.70, abs=0.01)  # 9.4 m/s, below the range of use
    # Cut size as an aerodynamic diameter near the design velocity of 15 m/s, four dusts of table 16: 2.74, 3.75, 3.60 and 4.40 µm
    assert values[10][0]["cut_size"] == pytest.approx(3.28e-6, rel=0.01)
    assert values[10][0]["cut_size"] == pytest.approx(statistics.mean([2.74, 3.75, 3.60, 4.40]) * 1e-6, rel=0.10)


# Water with 10 % limestone in a 250 mm hydrocyclone: feed and underflow in kg/min, outlets in m, drop in kPa. Rajamani and Devulapalli, KONA 12 (1994), tables I and II.
# Free height: below the vortex finder (160 of 412.5 mm of cylinder) to the apex, cone of 12°. Limestone taken as 2700 kg/m³.
@pytest.mark.parametrize("feed, underflow, overflow, apex, drop, predicted", [(550, 74, 0.1, 0.05, 21, (1.11, 0.255)), (557, 132, 0.0625, 0.04375, 28, (1.64, 0.406))])
def test_measured_drop_and_split_of_a_hydrocyclone(feed, underflow, overflow, apex, drop, predicted):
    density = 1 / (0.1 / 2700 + 0.9 / 998)
    height = 0.4125 - 0.16 + (0.25 - apex) / 2 / math.tan(math.radians(6))
    one = plitt(feed / 60 / density, 100 * 0.1 / 2700 * density, 0.25, 0.075, overflow, apex, height, density)
    assert one["drop"] / 1000 / drop == pytest.approx(predicted[0], abs=0.01)
    assert one["underflow_share"] == pytest.approx(predicted[1], abs=0.001)
    assert 1.7 < one["underflow_share"] / (underflow / feed) < 1.95  # Plitt sends almost twice the measured flow to the underflow


# ---- prices (T536)

# Prices of engineering contractors in 2002 dollars: Nexant for NREL, SR-510-39943 (2006), equipment lists. Turton's equations are for 2001; the index was not adjusted.
@pytest.mark.parametrize("item, size, quoted, ratio", [
    ("centrifugal_compressor", 1600 * HP / 1000, 600000, 0.53),  # combustion air, 7,000 ft³/min
    ("centrifugal_compressor", 3000, 2375879, 0.25),  # 4,113 hp to 1,100 psig, 2 % above the range of the equation, taken at its end
    ("vertical_vessel", math.pi / 4 * (15.5 * FOOT) ** 2 * 62 * FOOT, 214020, 0.95),  # catalyst drum, 50 psig
    ("vertical_vessel", math.pi / 4 * (3.5 * FOOT) ** 2 * 12 * FOOT, 36900, 0.15)])  # the same, 3.3 m³
def test_turton_prices_against_contractors(item, size, quoted, ratio):
    data = _DATA[item]
    assert data["range"][0] <= size <= data["range"][1]
    assert _base_cost(data, size) / quoted == pytest.approx(ratio, abs=0.01)


def test_open_table_against_a_contractor():
    """The smaller drum by the DOE/NETL table: a third of the quotation, whose drum weighs 9 t and is therefore a much heavier vessel."""
    answer = calculate("equipment_price", {}, {"equipment": "vertical_vessel", "size_m3": 3.269, "design_pressure": 101325 + 50 * PSI})
    assert answer["values"]["purchase_cost"]["value"] / 36900 == pytest.approx(0.355, abs=0.005)
