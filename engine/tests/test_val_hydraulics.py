"""Pressure changes, pipes and separators against reference equations of state and published examples (T809 to T849).

- `reference_fluids.py`: enthalpy, entropy and density of pure fluids from their reference equations.
- Borgnakke and Sonntag, Fundamentals of Thermodynamics, chapter 11, solutions of the course 24-221 of Carnegie Mellon University.
- G. Bar-Meir, Fundamentals of Compressible Fluid Mechanics, example 11.17 (isothermal pipe flow).
- Two-loop Hardy Cross example of the course CTC 450, SUNY Polytechnic Institute.
- PetroWiki (SPE), Separator sizing, example 1.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.vessel_sizing import vertical_separator  # noqa: E402
from opd_engine.networks import solve_network  # noqa: E402
from opd_engine.piping import fitting_k, pipe_size  # noqa: E402
from opd_engine.pumps import PumpCurve  # noqa: E402
from opd_engine.runtime import simulate, vacuum  # noqa: E402
from reference_fluids import COMPRESSION, EXPANSION, MOLAR_MASS, PUMPING, THROTTLING, component  # noqa: E402
from test_calc_pressure_network import document, node, pipe  # noqa: E402
from test_calc_pressure_network import solved as network  # noqa: E402
from test_units_t09 import one_unit, q, st  # noqa: E402

R, FT, INCH = 8.314462618, 0.3048, 0.0254
AIR = [{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "o2", "name": "Oxygen", "cas": "7782-44-7"}, {"id": "ar", "name": "Argon", "cas": "7440-37-1"}]
AIR_Y = {"n2": 0.7812, "o2": 0.2096, "ar": 0.0092}
M_AIR = 0.0289654


def run(kind, specs, T, P, package, comps, y=None, flow=2.0):
    """Results of one unit and its outlet."""
    out = simulate(one_unit({"id": "U", "type": kind, "specs": specs}, comps, {"in": st(T, P, flow, y or {"f": 1.0})}, ["out"], package=package))
    assert out["converged"], out["issues"]
    results = out["document"]["results"]
    return {k: v["value"] for k, v in results["units"]["U"].items() if isinstance(v, dict) and "value" in v}, results["streams"]["OUT0"]


def packages(fluid, cubic):
    """Property methods for a fluid with their limits: `cubic` gives those of PR and SRK."""
    found = dict(cubic)
    if fluid == "water":
        found = {"IAPWS97": 5e-4}
    elif fluid not in ("ammonia", "benzene", "toluene"):
        found["GERG2008"] = 1e-3
    return found.items()


# ---- machines (T810 to T814)


@pytest.mark.parametrize("fluid,P1,T1,P2,h1,h2s,rho", COMPRESSION)
def test_compressor_against_reference_equations(fluid, P1, T1, P2, h1, h2s, rho):
    for package, limit in packages(fluid, {"PR": 0.016, "SRK": 0.010}):
        for efficiency in (1.0, 0.75):
            values, _ = run("compressor", {"pressure": q(P2, "Pa"), "efficiency": q(efficiency, "1")}, T1, P1, package, component(fluid))
            assert values["power"] / (2 * MOLAR_MASS[fluid] / 1000) == pytest.approx((h2s - h1) / efficiency, rel=limit), (package, efficiency)


@pytest.mark.parametrize("fluid,P1,T1,P2,h1,h2s,rho", EXPANSION)
def test_expander_against_reference_equations(fluid, P1, T1, P2, h1, h2s, rho):
    for package, limit in packages(fluid, {"PR": 0.016, "SRK": 0.010}):
        for efficiency in (1.0, 0.75):
            values, _ = run("expander", {"pressure": q(P2, "Pa"), "efficiency": q(efficiency, "1")}, T1, P1, package, component(fluid))
            assert abs(values["power"]) / (2 * MOLAR_MASS[fluid] / 1000) == pytest.approx((h1 - h2s) * efficiency, rel=limit), (package, efficiency)


@pytest.mark.parametrize("fluid,P1,T1,P2,h1,h2s,rho", PUMPING)
def test_pump_against_reference_equations(fluid, P1, T1, P2, h1, h2s, rho):
    """The pump takes ΔP/ρ of the liquid; the reference is the enthalpy at constant entropy."""
    for package, limit in {"water": {"IAPWS97": 2e-3}, "propane": {"GERG2008": 0.01}}.get(fluid, {"IDEAL": 0.01}).items():
        values, _ = run("pump", {"pressure": q(P2, "Pa"), "efficiency": q(0.7, "1")}, T1, P1, package, component(fluid))
        assert values["power"] / (2 * MOLAR_MASS[fluid] / 1000) == pytest.approx((h2s - h1) / 0.7, rel=limit), package
        assert values["power"] == pytest.approx(2 * MOLAR_MASS[fluid] / 1000 * (P2 - P1) / rho / 0.7, rel=limit)


@pytest.mark.parametrize("P1,celsius,P2,work,quality", [(25e6, 500, 5e3, 3162.4 - 1816, 0.6924), (3.5e6, 450, 9.593e3, 1123, None)])
def test_steam_turbine_of_the_rankine_examples(P1, celsius, P2, work, quality):
    """Problems 11.14 (25 MPa, 500 °C to 5 kPa) and 11.3 (3.5 MPa, 450 °C to saturation at 45 °C)."""
    values, outlet = run("expander", {"pressure": q(P2, "Pa"), "efficiency": q(1, "1")}, celsius + 273.15, P1, "IAPWS97", component("water"))
    assert abs(values["power"]) / 2 / 0.01801528 == pytest.approx(work * 1e3, rel=0.003)
    if quality:
        assert outlet["vapor_fraction"]["value"] == pytest.approx(quality, abs=0.001)


def test_two_stage_air_compressor_with_intercooler():
    """Problem 11.60: 100 kPa and 290 K to 1.6 MPa: 400 kPa between the stages, 141.5 kJ/kg in each and 141.5 kJ/kg to the cooler."""
    values, _ = run("multistage_compressor", {"pressure": q(1.6e6, "Pa"), "efficiency": q(1, "1"), "number_of_stages": q(2, "1"), "intercool_temperature": q(290, "K")}, 290, 1e5, "IDEAL", AIR, AIR_Y)
    assert values["power"] / 2 / M_AIR == pytest.approx(2 * 141.5e3, rel=0.005)
    assert abs(values["intercooling_duty"]) / 2 / M_AIR == pytest.approx(141.5e3, rel=0.005)
    single, _ = run("compressor", {"pressure": q(4e5, "Pa"), "efficiency": q(1, "1")}, 290, 1e5, "IDEAL", AIR, AIR_Y)
    assert values["power"] == pytest.approx(2 * single["power"], rel=1e-6)


def test_many_stages_approach_isothermal_compression():
    """R T ln(P2/P1) is the least work; the excess falls as 1/n with the number of stages."""
    least, excess = R * 300 * math.log(8), []
    for stages in (2, 4, 8):
        values, _ = run("multistage_compressor", {"pressure": q(8e5, "Pa"), "efficiency": q(1, "1"), "number_of_stages": q(stages, "1"), "intercool_temperature": q(300, "K")}, 300, 1e5, "IDEAL", AIR, AIR_Y)
        excess.append(values["power"] / 2 / least - 1)
    assert excess[0] < 0.17 and excess[0] / excess[1] == pytest.approx(2, rel=0.1) and excess[1] / excess[2] == pytest.approx(2, rel=0.05)


def test_polytropic_work_of_a_real_gas():
    """Small isentropic steps of the same efficiency end where the polytropic compressor ends (methane, 30 to 60 bar)."""
    comps, eta, T, P = component("methane"), 0.8, 300.0, 3e6
    whole, outlet = run("polytropic_compressor", {"pressure": q(6e6, "Pa"), "efficiency": q(eta, "1")}, T, P, "SRK", comps)
    power = 0.0
    for _ in range(24):
        P *= 2 ** (1 / 24)
        step, state = run("compressor", {"pressure": q(P, "Pa"), "efficiency": q(eta, "1")}, T, P / 2 ** (1 / 24), "SRK", comps)
        power, T = power + step["power"], state["temperature"]["value"]
    assert whole["power"] == pytest.approx(power, rel=1.2e-3) and outlet["temperature"]["value"] == pytest.approx(T, abs=0.2)


def test_pressure_on_the_wrong_side():
    """Machines that cannot do it refuse; pump, compressor and valve keep their balance (saved files open as before) and warn."""
    def answer(kind, P1, P2, **specs):
        water = kind == "pump"
        out = simulate(one_unit({"id": "U", "type": kind, "specs": {"pressure": q(P2, "Pa"), **specs}}, component("water" if water else "nitrogen"), {"in": st(300, P1, 1, {"f": 1})}, ["out"]))
        return out["converged"], {(i["code"], i["severity"]) for i in out["issues"]}

    stages = {"number_of_stages": q(2, "1"), "intercool_temperature": q(300, "K")}
    for kind, P1, P2, code, more in (("expander", 1e5, 5e5, "expander_pressure", {}), ("polytropic_compressor", 5e5, 1e5, "compressor_pressure", {}), ("multistage_compressor", 5e5, 1e5, "compressor_pressure", stages)):
        assert answer(kind, P1, P2, **more) == (False, {(code, "error")})
    for kind, low, high in (("pump", 1e5, 5e5), ("compressor", 1e5, 5e5), ("valve", 5e5, 1e5)):
        assert answer(kind, high, low) == (True, {("pressure_wrong_way", "warning")})
        assert answer(kind, low, high) == (True, set()) and answer(kind, low, low) == (True, set())


# ---- valve (T809)


@pytest.mark.parametrize("fluid,P1,T1,P2,T2,rho2", THROTTLING)
def test_valve_against_reference_equations(fluid, P1, T1, P2, T2, rho2):
    """Outlet temperature at constant enthalpy. The Peng–Robinson equation cools gases by 1 to 3 K too much and cools hydrogen, which warms."""
    limits = {"IAPWS97": 0.02} if fluid == "water" else {"SRK": 1.1, "PR": 3.5 if fluid == "hydrogen" else 2.5}
    if fluid not in ("water", "ammonia"):
        limits["GERG2008"] = 0.05
    for package, limit in limits.items():
        _, outlet = run("valve", {"pressure": q(P2, "Pa")}, T1, P1, package, component(fluid))
        assert outlet["temperature"]["value"] == pytest.approx(T2, abs=limit), package
        if package in ("IAPWS97", "GERG2008"):
            assert outlet["mass_flow"]["value"] == pytest.approx(2 * MOLAR_MASS[fluid] / 1000, rel=1e-4)


def test_valves_in_series_are_one():
    comps = component("propane")
    _, middle = run("valve", {"pressure": q(8e5, "Pa")}, 310.0, 1.5e6, "PR", comps)
    _, end = run("valve", {"pressure": q(3e5, "Pa")}, 310.0, 1.5e6, "PR", comps)
    doc = one_unit({"id": "U", "type": "valve", "specs": {"pressure": q(3e5, "Pa")}}, comps,
                   {"in": {"pressure": q(8e5, "Pa"), "vapor_fraction": middle["vapor_fraction"], "molar_flow": q(2, "mol/s"), "mole_fractions": {"f": 1.0}}}, ["out"])
    second = simulate(doc)["document"]["results"]["streams"]["OUT0"]
    assert middle["vapor_fraction"]["value"] > 0 and second["vapor_fraction"]["value"] == pytest.approx(end["vapor_fraction"]["value"], abs=1e-6)


# ---- pipes and networks (T816, T819, T833)


def test_isothermal_gas_line_of_bar_meir():
    """4000 m of 0.4 m pipe with 4 f = 0.04, 20 to 2 bar at 300 K: the inlet Mach number is 0.0419 (k = 1.4)."""
    doc = document([{"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}], 300.0, {"n2": 1.0}, "IDEAL")
    roughness = 0.4 * 3.7 * 10 ** (-0.5 / math.sqrt(0.04))  # fully rough: 1/√f = −2 log(ε/(3.7 D))
    flows, _, _, _ = network(doc, [node("A", 20e5), node("B", 2e5)], [pipe("1", "A", "B", 4000.0, 0.4, roughness)])
    sound = math.sqrt(1.4 * R / 0.0280134 * 300)
    velocity = flows["1"][0] / (math.pi * 0.04) / (20e5 * 0.0280134 / R / 300)
    assert velocity / sound == pytest.approx(0.0419, rel=0.005)


def test_two_loops_of_the_hardy_cross_example():
    """Six pipes with f = 0.02; 1.5 ft³/s enter at A, 1.0 leave at C and 0.5 at E: flows printed after three corrections."""
    pipes = [("AB", 2500, 0.33, 0.78), ("BC", 3500, 0.42, 0.45), ("DC", 6000, 0.50, 0.55), ("BD", 2000, 0.67, 0.33), ("ED", 1500, 0.67, 0.22), ("AE", 3000, 0.33, 0.72)]
    rough = 3.7 * 10 ** (-0.5 / math.sqrt(0.02))
    nodes = [{"id": "A", "pressure": 3e7}, {"id": "B"}, {"id": "C", "demand": FT**3}, {"id": "D"}, {"id": "E", "demand": 0.5 * FT**3}]
    s = solve_network(nodes, [{"id": n, "from": n[0], "to": n[1], "length": L * FT, "diameter": D * FT, "roughness": rough * D * FT} for n, L, D, _ in pipes], 1000.0, 1e-9)
    flow = {p[0]: Q / FT**3 for p, Q in zip(pipes, s["flows"])}
    for name, _, _, printed in pipes:
        assert flow[name] == pytest.approx(printed, abs=0.02)
    # exact closure of both loops with h ~ L Q²/D⁵
    loss = {n: L * flow[n] ** 2 / D**5 for n, L, D, _ in pipes}
    assert loss["AB"] + loss["BD"] == pytest.approx(loss["AE"] + loss["ED"], rel=1e-4) and loss["BC"] == pytest.approx(loss["BD"] + loss["DC"], rel=1e-4)


def test_pipe_and_its_halves():
    """A gas line in two halves gives the pressure of the whole."""
    comps, T, P = component("methane"), 300.0, 2e6
    specs = {"pipe_diameter": q(0.1, "m"), "pipe_roughness": q(4.6e-5, "m")}
    _, whole = run("pipe", {**specs, "pipe_length": q(2000, "m")}, T, P, "PR", comps, flow=70.0)
    _, first = run("pipe", {**specs, "pipe_length": q(1000, "m")}, T, P, "PR", comps, flow=70.0)
    _, second = run("pipe", {**specs, "pipe_length": q(1000, "m")}, first["temperature"]["value"], first["pressure"]["value"], "PR", comps, flow=70.0)
    assert 2e6 - whole["pressure"]["value"] > 2e5
    assert 2e6 - second["pressure"]["value"] == pytest.approx(2e6 - whole["pressure"]["value"], rel=1e-3)


@pytest.mark.parametrize("T,P,flow", [(298.15, 5e5, 280.0), (520.0, 2e6, 60.0), (453.03, 1e6, 40.0)])
def test_water_and_steam_lines_with_if97(T, P, flow):
    """The pipe unit stopped with this property method. Darcy's law with the density of IF97 and the IAPWS viscosity."""
    from chemicals.iapws import iapws97_rho
    from chemicals.viscosity import mu_IAPWS
    from fluids.friction import friction_factor

    values, outlet = run("pipe", {"pipe_diameter": q(0.1, "m"), "pipe_length": q(50, "m"), "pipe_roughness": q(4.6e-5, "m")}, T, P, "IAPWS97", component("water"), flow=flow)
    rho = iapws97_rho(T, P)
    flux = flow * 0.01801528 / (math.pi * 0.0025)
    f = friction_factor(Re=flux * 0.1 / mu_IAPWS(T, rho), eD=4.6e-4)
    assert values["pressure_drop"] == pytest.approx(f * 500 * flux**2 / 2 / rho, rel=0.01)
    assert outlet["pressure"]["value"] == pytest.approx(P - values["pressure_drop"])


def test_line_velocities():
    """Speed from the phases of a flash, API RP 14E's 100/√ρ ft/s (ρ in lb/ft³), and commercial steel when no roughness is given."""
    from opd_engine.piping import line_drop
    from opd_engine.runtime import piping
    from test_piping import BT, thermo

    r = line_drop(thermo(BT), [0.5, 0.5], 0.0, 1.5e5, 1.0, length=10, diameter=0.08, roughness=4.6e-5, rise=0.0, segments=4, VF=0.4)
    s, area = r["inlet"], math.pi * 0.0016
    volume = s["x"] / s["rho_g"] + (1 - s["x"]) / s["rho_l"]
    assert r["velocity_in"] == pytest.approx(volume / area, rel=1e-9)
    assert r["velocity_max"] == pytest.approx(r["profile"][-1]["velocity"]) and r["velocity_max"] > r["velocity_in"]
    doc = {"name": "t", "components": component("water"), "thermo": {"package": "IDEAL"}, "units": [], "streams": [], "results": {"converged": True, "streams": {"S": {
        "temperature": q(298.15, "K"), "pressure": q(5e5, "Pa"), "vapor_fraction": q(0, "1"), "mass_flow": q(5.0, "kg/s"), "mole_fractions": {"f": 1}}}}}
    line = {"type": "line", "stream": "S", "length": 50.0, "diameter": 0.05}
    fast = line_drop(thermo(component("water"), "IAPWS97"), [1.0], 298.15, 5e5, 5.0, length=10, diameter=0.05)
    assert fast["erosional_velocity"] == pytest.approx(100 / math.sqrt(997.2 / 16.018463) * FT, rel=0.002)
    assert piping(doc, line)["values"]["pressure_drop"] == piping(doc, {**line, "roughness": 4.6e-5})["values"]["pressure_drop"]


def test_fitting_far_from_the_wall_of_the_correlation():
    """Limits of the 2-K form: K₁/Re alone in creeping flow, K∞(1 + 1/D) alone in fast flow."""
    name = "Valve, Globe, Standard"
    assert fitting_k("2K", name, 1.0, 0.05) == pytest.approx(1500, rel=0.01)
    assert fitting_k("2K", name, 1e12, 10 * INCH) == pytest.approx(4 * 1.1, rel=1e-6)


def test_sizes_of_other_schedules():
    """ASME B36.10M: NPS 4 schedule 80 has 114.3 mm outside and 8.56 mm of wall, NPS 12 STD 323.8 and 9.53 mm."""
    for nps, schedule, outer, wall in ((4, "80", 0.1143, 0.00856), (12, "STD", 0.3238, 0.00953)):
        size = pipe_size(nps, schedule)
        assert (size["outer"], size["wall"]) == pytest.approx((outer, wall), abs=1.2e-4)


# ---- separator, pump, vacuum (T826, T823, T828)


def test_separator_of_petrowiki():
    """10 MMscf/d (z = 0.84, 1000 psia, 60 °F), 3.7 and 50 lb/ft³, K = 0.35 ft/s: 1.15 ft² of mesh, 15 in."""
    gas = 10e6 / 86400 * 14.696 / 1000 * 0.84 * FT**3
    diameter, *_, speed = vertical_separator(gas, 1e-6, 3.7 * 16.018463, 50 * 16.018463, 0.35 * FT, 60.0, 4.0, 0.5)
    assert math.pi * diameter**2 / 4 / FT**2 == pytest.approx(1.15, abs=0.01)
    assert math.ceil(diameter / INCH) == 15
    # one minute of 2000 bbl/d in 24 in stands 74 in high less the 12 in it shares with the inlet; the volume itself is exact
    liquid = 2000 * 0.1589873 / 86400
    wide = vertical_separator(gas, liquid, 3.7 * 16.018463, 50 * 16.018463, 0.35 * FT, 60.0, 4.0, 0.5)
    assert wide[2] == pytest.approx(60 * liquid) and wide[0] > diameter


def test_speed_and_curve_shift_together():
    """Affinity: the shaft power goes with the cube of the speed at corresponding points."""
    curve = [{"flow": 0.0, "head": 50.0, "efficiency": 0.01}, {"flow": 0.02, "head": 45.0, "efficiency": 0.6}, {"flow": 0.04, "head": 30.0, "efficiency": 0.7}]
    base, fast = PumpCurve(curve), PumpCurve(curve, 1.25)
    for Q in (0.01, 0.03):
        power = [c.head(s * Q) * s * Q / c.efficiency(s * Q) for c, s in ((base, 1.0), (fast, 1.25))]
        assert power[1] / power[0] == pytest.approx(1.25**3, rel=1e-12)


def test_leak_grows_with_the_volume_as_published():
    """Ryans and Croll: V^0.6 at every depth of vacuum, and a constant leak above critical pressure ratio."""
    def leak(volume, pressure):
        return vacuum({"volume": volume, "pressure": pressure, "correlation": "Ryans_Croll", "saturated": False})["values"]["air_leak"]["value"]

    assert leak(20.0, 5000.0) / leak(5.0, 5000.0) == pytest.approx(4**0.6)
    assert leak(10.0, 1000.0) == pytest.approx(leak(10.0, 50.0), rel=1e-9) and leak(10.0, 90000.0) < leak(10.0, 1000.0)


def test_curve_between_its_points():
    """Points of H = 50 − 10⁴ Q² at equal steps: the interpolation is exact between inner points, and head, NPSH and efficiency differ in scale only."""
    def parabola(Q):
        return 50 - 1e4 * Q**2

    curve = PumpCurve([{"flow": 0.01 * k, "head": parabola(0.01 * k), "npsh": parabola(0.01 * k) / 10, "efficiency": parabola(0.01 * k) / 100} for k in range(7)])
    for Q in (0.0123, 0.0251, 0.0377, 0.0449):
        assert curve.head(Q) == pytest.approx(parabola(Q), rel=1e-12)
        assert curve.npsh(Q) == pytest.approx(parabola(Q) / 10, rel=1e-12) and curve.efficiency(Q) == pytest.approx(parabola(Q) / 100, rel=1e-12)


def test_loss_coefficient_alone_and_roughness_not_given():
    """One pipe between two pressures. Large K: Q = A √(2 ΔP/(ρ K)); no roughness given: smooth."""
    from opd_engine.networks import _Pipe

    line = {"id": "1", "from": "A", "to": "B", "length": 0.01, "diameter": 0.1, "fittings": [{"method": "2K", "name": "Valve, Globe, Standard", "count": 50}]}
    K = 50 * 4 * (1 + INCH / 0.1)
    s = solve_network([{"id": "A", "pressure": 3e5}, {"id": "B", "pressure": 1e5}], [line], 1000.0, 1e-7)
    assert s["flows"][0] == pytest.approx(math.pi * 0.0025 * math.sqrt(2 * 2e5 / 1000 / K), rel=1e-3)
    bare = {"id": "1", "from": "A", "to": "B", "length": 100, "diameter": 0.1}
    assert _Pipe(bare, 997.0, 8.9e-4).head_loss(0.01) == _Pipe({**bare, "roughness": 0.0}, 997.0, 8.9e-4).head_loss(0.01)
    pipe_specs = {"pipe_diameter": q(0.1, "m"), "pipe_length": q(100, "m")}
    empty, _ = run("pipe", pipe_specs, 298.15, 5e5, "IAPWS97", component("water"), flow=500.0)
    smooth, _ = run("pipe", {**pipe_specs, "pipe_roughness": q(0.0, "m")}, 298.15, 5e5, "IAPWS97", component("water"), flow=500.0)
    steel, _ = run("pipe", {**pipe_specs, "pipe_roughness": q(4.6e-5, "m")}, 298.15, 5e5, "IAPWS97", component("water"), flow=500.0)
    assert empty == smooth and empty["roughness"] == 0.0 and steel["roughness"] == 4.6e-5
    assert empty["pressure_drop"] < 0.9 * steel["pressure_drop"]


def test_margin_against_cavitation():
    """The pump warns below 1.1 times the NPSH required or 0.6 m of margin."""
    from opd_engine.runtime import pumps

    doc = {"name": "t", "components": component("water"), "thermo": {"package": "IDEAL"}, "units": [], "streams": [], "results": {"converged": True, "streams": {"S": {
        "temperature": q(298.15, "K"), "pressure": q(1e5, "Pa"), "vapor_fraction": q(0, "1"), "mass_flow": q(5.0, "kg/s"), "mole_fractions": {"f": 1}}}}}
    for required, margin, warned in ((2.0, 0.55, True), (2.0, 0.65, False), (8.0, 0.75, True), (8.0, 0.85, False)):
        curve = [{"flow": f, "head": h, "npsh": required, "efficiency": 0.7} for f, h in ((0.0, 50.0), (0.01, 45.0), (0.02, 30.0))]
        request = {"type": "operating_point", "stream": "S", "curve": curve, "static_head": 40.0, "suction": {"pressure": 1e5}}
        found = pumps(doc, request)["values"]["npsh_available"]["value"]
        out = pumps(doc, {**request, "suction": {"pressure": 1e5, "height": required + margin - found}})
        assert out["values"]["npsh_margin"]["value"] == pytest.approx(margin)
        assert bool(out["issues"]) is warned, (required, margin, out["issues"])


def test_limits_of_the_orifice_standard():
    """ISO 5167-2: bore from 12.5 mm, pipe 50 to 1000 mm, β 0.1 to 0.75, Re from 5000 (from 16 000 β² above β = 0.56), 250 kPa at most."""
    from opd_engine.calc import run as calc

    base = {"meter": "orifice", "taps": "corner", "fluid": "liquid", "pipe_diameter": 0.1, "bore": 0.05, "pressure_difference": 2e4, "inlet_pressure": 1e6, "density": 1000.0, "viscosity": 1e-3}

    def meter(**change):
        out = calc("flow_meter", None, {**base, **change})
        assert out["ok"], out["issues"]
        return {k: v["value"] for k, v in out["values"].items()}, bool(out["issues"])

    v, warned = meter()
    assert not warned and v["reynolds"] == pytest.approx(4 * v["mass_flow"] / math.pi / 0.1 / 1e-3) and v["pipe_velocity"] == pytest.approx(v["mass_flow"] / 1000 / (math.pi * 0.0025))
    for beta, least in ((0.5, 5000), (0.7, 16000 * 0.49)):
        for share, outside in ((0.98, True), (1.02, False)):
            Re = meter(bore=0.1 * beta)[0]["reynolds"]
            # the flow hardly changes with the viscosity, so two corrections reach the wanted Reynolds number
            mu = 1e-3
            for _ in range(8):
                mu *= Re / (share * least)
                (v, warned) = meter(bore=0.1 * beta, viscosity=mu)
                Re = v["reynolds"]
            assert Re == pytest.approx(share * least, rel=1e-3) and warned is outside, (beta, share)
    for change, outside in (({"pipe_diameter": 0.049, "bore": 0.02}, True), ({"pipe_diameter": 0.051, "bore": 0.02}, False), ({"bore": 0.0755}, True), ({"bore": 0.0745}, False), ({"bore": 0.0122}, True),
                            ({"bore": 0.0128}, False), ({"pressure_difference": 2.52e5}, True), ({"pressure_difference": 2.48e5}, False)):
        assert meter(**change)[1] is outside, change


def test_choked_gas_valve_with_an_opening():
    """IEC 60534: the flow does not grow beyond x = F_γ x_T, F_γ = γ/1.4, so the coefficient stays the same when the outlet pressure falls further."""
    from test_unit_models import rated_valve

    argon = [{"id": "ar", "name": "Argon", "cas": "7440-37-1"}]
    base = {"comps": argon, "fractions": {"ar": 1}, "flow": 30, "package": "IDEAL", "valve_xt": q(0.5, "1")}
    choke = 6e5 * (1 - 5 / 3 / 1.4 * 0.5)
    kv = {}
    for P2 in (choke * 1.1, choke * 0.99, choke * 0.5):
        out = simulate(rated_valve(**base, pressure=q(P2, "Pa")))
        values = out["document"]["results"]["units"]["U"]
        kv[P2] = values["valve_kv"]["value"]
        assert ("rated_valve_choked" in {i["code"] for i in out["issues"]}) is (P2 < choke)
    a, b, c = kv.values()
    assert a > b == pytest.approx(c, rel=1e-3)
