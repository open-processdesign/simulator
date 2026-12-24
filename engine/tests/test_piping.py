"""Pipe sizes, roughness, fittings and the pressure drop of a line (T302, T303, T204, T206)."""

from __future__ import annotations

import copy
import math

import pytest

pytest.importorskip("fluids")

from opd_engine import piping  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter, _Thermo  # noqa: E402
from opd_engine.models import load  # noqa: E402
from opd_engine.runtime import piping as run_piping  # noqa: E402

BT = [{"id": "benzene", "name": "Benzene", "cas": "71-43-2"}, {"id": "toluene", "name": "Toluene", "cas": "108-88-3"}]
WATER = [{"id": "water", "name": "Water", "cas": "7732-18-5"}]


def thermo(components, package="PR"):
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": components,
                         "thermo": {"package": package}, "units": [], "streams": []}))


def q(v, u):
    return {"value": v, "unit": u}


# ---------------------------------------------------------------- data

def test_schedule_40_matches_asme_b36_10m():
    # ASME B36.10M: NPS 2, schedule 40: OD 60.3 mm, wall 3.91 mm, ID 52.48 mm; NPS 6: OD 168.3 mm, wall 7.11 mm.
    two = piping.pipe_size(2, "40")
    assert (two["outer"], two["wall"], two["inner"]) == pytest.approx((0.0603, 0.00391, 0.05248), abs=1e-6)
    six = piping.pipe_size(6, "40")
    assert (six["outer"], six["wall"]) == pytest.approx((0.1683, 0.00711), abs=1e-6)
    assert six["inner"] == pytest.approx(six["outer"] - 2 * six["wall"], abs=1e-6)
    with pytest.raises(Exception):
        piping.pipe_size(2.7, "40")


def test_roughness_and_fittings_tables_have_their_values():
    rows = piping.roughness_table()
    assert len(rows) == 117 and {r["group"] for r in rows} >= {"Seamless steel tubes", "Cast-iron tubes"}
    assert all(any(r[k] is not None for k in ("low", "high", "mean")) for r in rows)
    fittings = piping.fittings_table()
    assert {f["method"] for f in fittings} == {"2K", "3K"}
    assert next(f for f in fittings if f["name"] == "Valve, Globe, Standard") == {
        "method": "2K", "name": "Valve, Globe, Standard", "K1": 1500.0, "Kinf": 4.0}


def test_fitting_coefficients_by_hand():
    # Hooper: K = K1/Re + K∞ (1 + 1/D[in]); Darby: K = K1/Re + Ki (1 + Kd/D[in]^0.3).
    assert piping.fitting_k("2K", "Valve, Globe, Standard", 1e5, 0.0508) == pytest.approx(1500 / 1e5 + 4 * 1.5)
    k1, ki, kd = 800.0, 0.091, 4.0
    D = 0.1016  # 4 in
    assert piping.fitting_k("3K", "Elbow, 90°, flanged, welded, bends, (r/D = 1)", 2e5, D) == pytest.approx(
        k1 / 2e5 + ki * (1 + kd / 4**0.3))


# ---------------------------------------------------------------- lines

def test_water_line_by_hand():
    th = thermo(WATER, "IDEAL")
    D, L, m, eps = 0.05248, 100.0, 3.0, 4.6e-5
    r = piping.line_drop(th, [1.0], 293.15, 5e5, m, length=L, diameter=D, roughness=eps, rise=5.0)
    rho, mu = r["inlet"]["rho_l"], r["inlet"]["mu_l"]
    v = m / (rho * math.pi * D**2 / 4)
    Re = rho * v * D / mu
    f = 0.25 / math.log10(eps / (3.7 * D) + 5.74 / Re**0.9) ** 2  # Swamee and Jain (1976)
    assert rho == pytest.approx(998.2, rel=2e-3) and mu == pytest.approx(1.0e-3, rel=0.03)
    assert r["friction"] == pytest.approx(f * L / D * rho * v**2 / 2, rel=0.02)
    assert r["elevation"] == pytest.approx(rho * 9.80665 * 5.0, rel=1e-9)
    assert r["pressure_drop"] == pytest.approx(r["friction"] + r["elevation"], rel=1e-9)
    assert r["outlet"]["VF"] == 0.0 and r["segments"] == 1


def test_flashing_line_is_isenthalpic_and_marches():
    th = thermo(BT)
    bubble = th.flash_raw([0.5, 0.5], P=1.2e5, VF=0.0)
    r = piping.line_drop(th, [0.5, 0.5], float(bubble.T) - 0.5, 1.2e5, 2.0, length=50, diameter=0.1,
                         roughness=4.6e-5, rise=2.0)
    assert r["segments"] == 20  # a liquid that flashes on the way is solved in steps
    assert r["outlet"]["H"] == pytest.approx(r["inlet"]["H"], abs=1e-6)
    assert 0 < r["outlet"]["VF"] < 0.1 and r["outlet"]["T"] < r["inlet"]["T"]
    pressures = [p["P"] for p in r["profile"]]
    assert all(a > b for a, b in zip(pressures, pressures[1:]))


def test_beggs_brill_segment_is_the_correlation_of_fluids():
    from fluids.two_phase import two_phase_dP

    th = thermo(BT)
    r = piping.line_drop(th, [0.5, 0.5], 0.0, 1.5e5, 1.0, length=10, diameter=0.08, roughness=4.6e-5,
                         rise=1.0, segments=1, VF=0.4)
    st = r["inlet"]
    assert 0 < st["x"] < 1
    expected = two_phase_dP(m=1.0, x=st["x"], rhol=st["rho_l"], D=0.08, L=10, rhog=st["rho_g"], mul=st["mu_l"],
                            mug=st["mu_g"], sigma=st["sigma"], P=1.5e5, roughness=4.6e-5,
                            angle=math.degrees(math.atan2(1.0, math.sqrt(99.0))), Method="Beggs-Brill")
    assert r["friction"] + r["elevation"] == pytest.approx(expected, rel=1e-9)
    assert r["regime"] in {"annular", "bubbly", "intermittent", "stratified smooth", "stratified wavy"}


def test_a_line_that_runs_out_of_pressure_is_reported():
    th = thermo([{"id": "nitrogen", "name": "Nitrogen", "cas": "7727-37-9"}])
    with pytest.raises(Exception) as found:
        piping.line_drop(th, [1.0], 300.0, 2e5, 0.5, length=2000, diameter=0.025)
    assert getattr(found.value, "code", None) == "pipe_pressure"


# ---------------------------------------------------------------- analysis tool

def flash_doc():
    return {"format": "opd-flowsheet", "version": "0.1", "name": "line", "components": BT, "thermo": {"package": "PR"},
            "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
            "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                         "state": {"temperature": q(330.0, "K"), "pressure": q(3e5, "Pa"), "molar_flow": q(20.0, "mol/s"),
                                   "mole_fractions": {"benzene": 0.5, "toluene": 0.5}}}]}


@pytest.fixture(scope="module")
def solved():
    return ReferenceAdapter().simulate(flash_doc()).document


def test_tool_line_with_schedule_and_fittings(solved):
    elbow = "Elbow, 90°, Standard (R/D = 1), Flanged/welded"
    r = run_piping(solved, {"type": "line", "stream": "S1", "length": 80.0, "nps": 3, "schedule": "40",
                            "surface": {"group": "Seamless steel tubes", "surface": "New and unused"},
                            "rise": 6.0, "fittings": [{"method": "2K", "name": elbow, "count": 4}],
                            "entrance": True, "exit": True})
    assert r["ok"], r["issues"]
    v = r["values"]
    assert v["diameter"]["value"] == pytest.approx(piping.pipe_size(3, "40")["inner"])
    assert v["pressure_drop"]["value"] == pytest.approx(
        v["friction"]["value"] + v["fittings"]["value"] + v["elevation"]["value"], rel=1e-9)
    K = 4 * piping.fitting_k("2K", elbow, v["reynolds"]["value"], v["diameter"]["value"]) + 0.57 + 1.0
    assert v["fittings_k"]["value"] == pytest.approx(K, rel=1e-9)
    assert r["columns"]["position"]["values"][-1] == pytest.approx(80.0)
    row = r["fitting_losses"][0]
    assert row["count"] == 4
    assert row["equivalent_length"] == pytest.approx(row["K"] * v["diameter"]["value"] / v["darcy_factor"]["value"])


def test_tool_tables_and_bad_input(solved):
    tables = run_piping({}, {"type": "tables", "schedule": "80"})
    assert tables["ok"] and "40" in tables["schedules"] and tables["sizes"][0]["nps"] > 0
    assert len(tables["fittings"]) > 60 and "Beggs-Brill" in tables["methods"]
    for request, code in [({"type": "line", "stream": "S1", "length": 10.0, "nps": 2.7}, "pipe_size_unknown"),
                          ({"type": "line", "stream": "S1", "length": 10.0, "diameter": 0.05, "rise": 20.0}, "pipe_geometry"),
                          ({"type": "line", "stream": "S1", "length": 10.0, "diameter": 0.05,
                            "fittings": [{"method": "2K", "name": "Wormhole", "count": 1}]}, "pipe_fitting_unknown"),
                          ({"type": "pump"}, "invalid_option")]:
        r = run_piping(solved, request)
        assert not r["ok"] and r["issues"][0]["code"] == code
    unsolved = copy.deepcopy(flash_doc())
    assert run_piping(unsolved, {"type": "line", "stream": "S1", "length": 10.0, "diameter": 0.05})["issues"][0]["code"] == "safety_need_results"


def test_smooth_pipe_is_accepted():
    # Prandtl's equation for smooth pipes: 1/sqrt(f) = 2 log10(Re sqrt(f)) - 0.8.
    doc = {"name": "t", "components": WATER, "thermo": {"package": "PR"}, "units": [], "streams": [], "results": {
        "converged": True, "streams": {"S1": {"temperature": q(298.15, "K"), "pressure": q(1e6, "Pa"), "vapor_fraction": q(0, "1"),
                                             "mass_flow": q(200.0, "kg/s"), "mole_fractions": {"water": 1}}}}}
    request = {"stream": "S1", "length": 10, "diameter": 0.5, "roughness": 0}
    values = run_piping(doc, request)["values"]
    f = values["darcy_factor"]["value"]
    assert 1 / math.sqrt(f) == pytest.approx(2 * math.log10(values["reynolds"]["value"] * math.sqrt(f)) - 0.8, rel=2e-3)
    assert not run_piping(doc, {**request, "roughness": -1e-5})["ok"]
