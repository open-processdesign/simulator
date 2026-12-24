"""Shell-and-tube geometry, Kern's method (T24, D030).

Hand calculations use water properties at 300 K from the NIST WebBook (ρ = 996.51 kg/m³,
cp = 4180.6 J/(kg·K), μ = 8.5377e-4 Pa·s, k = 0.61032 W/(m·K)); the engine takes its own
property correlations from `thermo` (k is about 2 % lower), hence 3 % on film coefficients.
F factor: R = 1, P = 0.5 gives F = 0.802 (Bowman et al. 1940; read as ≈ 0.80 from the usual
1–2 chart, e.g. Kern Fig. 18), and the reciprocity F(R, P) = F(1/R, P·R).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import adapter  # noqa: E402
from opd_engine.adapters.hx_geometry import Fluid, f_correction, parse, shell_side  # noqa: E402
from opd_engine.runtime import simulate  # noqa: E402

from test_units_t09 import ENGINE, WATER, one_unit, q, solve, st  # noqa: E402

RHO, CP, MU, K = 996.51, 4180.6, 8.5377e-4, 0.61032
MW_WATER = 18.01528e-3
GEOM = {"tube_outer_diameter": 0.019, "tube_inner_diameter": 0.0148, "tube_length": 4.88,
        "tube_count": 160, "tube_passes": 2, "pitch": 0.0254, "layout": "triangular",
        "shell_inner_diameter": 0.489, "baffle_spacing": 0.2}
# Cold water 298 → 302 K (mean 300 K) against hot water 344 K, equal flows.
F_COLD = 800.0  # mol/s ≈ 14.4 kg/s
BELL = {"crossflow_area": 0.025, "crossflow_tube_fraction": 0.8, "shell_leakage_area": 0.001,
        "tube_leakage_area": 0.002, "bundle_bypass_fraction": 0.12, "seal_strips": 1,
        "crossflow_rows": 8, "total_rows": 200}


def hx(specs, geometry, hot_T=344.0, P=3e5, F_hot=F_COLD):
    unit = {"id": "E-1", "type": "heat_exchanger", "specs": specs, "options": {"geometry": geometry}}
    feeds = {"hot_in": st(hot_T, P, F_hot, {"water": 1.0}), "cold_in": st(298.0, P, F_COLD, {"water": 1.0})}
    return one_unit(unit, WATER, feeds, ["hot_out", "cold_out"], package="IDEAL")


def test_tube_side_matches_hand_calculation_with_nist_water():
    res, _ = solve(hx({"cold_outlet_temperature": q(302.0, "K")}, {**GEOM, "tube_side": "cold"}))
    e = res["units"]["E-1"]
    m = F_COLD * MW_WATER
    di = GEOM["tube_inner_diameter"]
    area = GEOM["tube_count"] / GEOM["tube_passes"] * math.pi * di ** 2 / 4
    v = m / (RHO * area)
    re = RHO * v * di / MU
    h = 0.023 * re ** 0.8 * (CP * MU / K) ** 0.4 * K / di  # Dittus–Boelter, heating
    f = 0.014 + 1.056 * re ** -0.42
    dp = RHO * v ** 2 / 2 * (f * 2 * GEOM["tube_length"] / di + 1.6 * 2)
    assert e["velocity_tube"]["value"] == pytest.approx(v, rel=0.005)
    assert e["reynolds_tube"]["value"] == pytest.approx(re, rel=0.01)
    assert e["h_tube"]["value"] == pytest.approx(h, rel=0.03)
    assert e["pressure_drop_tube"]["value"] == pytest.approx(dp, rel=0.01)
    # The computed tube-side pressure drop is applied to the cold outlet.
    assert res["streams"]["OUT1"]["pressure"]["value"] == pytest.approx(3e5 - e["pressure_drop_tube"]["value"], rel=1e-4)


def test_shell_side_matches_kern_hand_calculation_with_nist_water():
    res, _ = solve(hx({"cold_outlet_temperature": q(302.0, "K")}, {**GEOM, "tube_side": "hot"}))
    e = res["units"]["E-1"]
    m = F_COLD * MW_WATER
    do, pt, ds, b = GEOM["tube_outer_diameter"], GEOM["pitch"], GEOM["shell_inner_diameter"], GEOM["baffle_spacing"]
    a_s = ds * (pt - do) / pt * b
    de = 4 * (0.43 * pt ** 2 - math.pi * do ** 2 / 8) / (math.pi * do / 2)  # Kern (1950), triangular
    v = m / (RHO * a_s)
    re = RHO * v * de / MU
    h = 0.36 * re ** 0.55 * (CP * MU / K) ** (1 / 3) * K / de
    n_b = round(GEOM["tube_length"] / b) - 1
    dp = 1.728 * re ** -0.188 * ds * (n_b + 1) / de * RHO * v ** 2 / 2
    assert e["baffles"]["value"] == n_b
    assert e["velocity_shell"]["value"] == pytest.approx(v, rel=0.005)
    assert e["reynolds_shell"]["value"] == pytest.approx(re, rel=0.01)
    assert e["h_shell"]["value"] == pytest.approx(h, rel=0.03)
    assert e["pressure_drop_shell"]["value"] == pytest.approx(dp, rel=0.01)


def test_overall_coefficient_and_area():
    res, _ = solve(hx({"cold_outlet_temperature": q(302.0, "K")}, {**GEOM, "fouling_tube": 2e-4}))
    e = res["units"]["E-1"]
    do, di = GEOM["tube_outer_diameter"], GEOM["tube_inner_diameter"]
    u = 1 / (do / (di * e["h_tube"]["value"]) + 2e-4 * do / di + do * math.log(do / di) / (2 * 45.0)
             + 1 / e["h_shell"]["value"])
    assert e["u_overall"]["value"] == pytest.approx(u, rel=1e-9)
    assert e["area"]["value"] == pytest.approx(160 * math.pi * do * 4.88)
    # Over-design: U·A·F against the zoned UA the duty needs.
    assert e["overdesign"]["value"] == pytest.approx(
        e["u_overall"]["value"] * e["area"]["value"] * e["f_correction"]["value"] / e["ua"]["value"] - 1)


def test_bell_shell_film_changes_the_overall_coefficient():
    specs = {"cold_outlet_temperature": q(302.0, "K")}
    tight = {**BELL, "shell_leakage_area": 0.0, "tube_leakage_area": 0.0, "bundle_bypass_fraction": 0.0}
    clean, _ = solve(hx(specs, {**GEOM, "bell": tight}))
    leaky, _ = solve(hx(specs, {**GEOM, "bell": BELL}))
    a, b = clean["units"]["E-1"], leaky["units"]["E-1"]
    assert b["h_shell"]["value"] < a["h_shell"]["value"]
    assert b["u_overall"]["value"] < a["u_overall"]["value"]
    assert b["pressure_drop_shell"]["value"] == pytest.approx(a["pressure_drop_shell"]["value"])


def test_bell_shell_film_matches_reference_factors():
    fl = Fluid(m=14.4, rho=RHO, cp=CP, mu=MU, k=K)
    film = shell_side(fl, parse({**GEOM, "bell": BELL}))
    re = fl.m * GEOM["tube_outer_diameter"] / (BELL["crossflow_area"] * MU)
    nu = 0.35 * 0.96 * re ** 0.6 * fl.pr ** 0.36 * (2 / math.sqrt(3)) ** 0.2
    # Hand comparison with the HEDH equations. The engine uses the Bell chart splines.
    window = 0.55 + 0.72 * 0.8
    leakage = 0.44 * (2 / 3) + (1 - 0.44 * (2 / 3)) * math.exp(-2.2 * 0.12)
    bypass = math.exp(-1.25 * 0.12 * (1 - (2 / 8) ** (1 / 3)))
    expected = nu * K / GEOM["tube_outer_diameter"] * window * leakage * bypass
    assert film["h"] == pytest.approx(expected, rel=0.07)


@pytest.mark.parametrize("field, value", [("crossflow_area", 0), ("seal_strips", 0.5),
                                           ("total_rows", 3), ("bundle_bypass_fraction", 1.1)])
def test_invalid_bell_geometry(field, value):
    issues = ENGINE.validate(hx({}, {**GEOM, "bell": {**BELL, field: value}}))
    assert any(i.code == "invalid_option" and i.params["option"] == f"geometry.bell.{field}" for i in issues)


def test_f_correction_reference_values():
    # R = 1, P = 0.5
    assert f_correction(400.0, 350.0, 300.0, 350.0, 2) == pytest.approx(0.8023, abs=5e-4)
    # Reciprocity F(R, P) = F(1/R, P R): swap the roles of the two streams.
    R, P = 2.5, 0.3
    t_ci, t_hi = 300.0, 400.0
    t_co = t_ci + P * (t_hi - t_ci)
    t_ho = t_hi - R * (t_co - t_ci)
    a = f_correction(t_hi, t_ho, t_ci, t_co, 2)
    R2, P2 = 1 / R, P * R
    t_co2 = t_ci + P2 * (t_hi - t_ci)
    t_ho2 = t_hi - R2 * (t_co2 - t_ci)
    assert a == pytest.approx(f_correction(t_hi, t_ho2, t_ci, t_co2, 2), rel=1e-9)
    assert f_correction(400.0, 350.0, 300.0, 350.0, 1) == 1.0
    # Unreachable in a 1–2 exchanger (deep temperature cross).
    assert f_correction(400.0, 310.0, 300.0, 390.0, 2) is None


def test_rating_from_geometry_is_consistent_with_design_check():
    rated, result = solve(hx({}, GEOM, hot_T=360.0, F_hot=500.0))
    e = rated["units"]["E-1"]
    assert e["ua"]["value"] / e["f_correction"]["value"] == pytest.approx(
        e["u_overall"]["value"] * e["area"]["value"], rel=1e-5)
    assert e["overdesign"]["value"] == pytest.approx(0.0, abs=1e-5)
    check, _ = solve(hx({"hot_outlet_temperature": q(e["hot_outlet_temperature"]["value"], "K")},
                        GEOM, hot_T=360.0, F_hot=500.0))
    assert check["units"]["E-1"]["overdesign"]["value"] == pytest.approx(0.0, abs=1e-4)
    assert "low_f_correction" in [i.code for i in result.issues]  # F ≈ 0.67 here
    # One tube pass (counter-current) transfers more than the 1–2 arrangement.
    single, _ = solve(hx({}, {**GEOM, "tube_passes": 1}, hot_T=360.0, F_hot=500.0))
    assert single["units"]["E-1"]["duty"]["value"] > e["duty"]["value"]


def test_specified_pressure_drop_overrides_geometry():
    res, _ = solve(hx({"cold_outlet_temperature": q(302.0, "K"), "cold_pressure_drop": q(1000.0, "Pa")}, GEOM))
    assert res["streams"]["OUT1"]["pressure"]["value"] == pytest.approx(3e5 - 1000.0)


@pytest.mark.parametrize("change", [{"tube_inner_diameter": 0.02}, {"tube_passes": 3}, {"pitch": 0.018},
                                    {"layout": "hexagonal"}, {"colour": "red"}, {"tube_count": 0}])
def test_invalid_geometry_is_reported(change):
    codes = [i.code for i in ENGINE.validate(hx({}, {**GEOM, **change}))]
    assert "invalid_option" in codes


def test_ua_and_geometry_conflict():
    issues = ENGINE.validate(hx({"ua": q(1e4, "W/K")}, GEOM))
    assert "conflicting_specs" in [i.code for i in issues if i.severity is adapter.Severity.ERROR]


@pytest.mark.parametrize("water", [706.0, 718.0, 720.0, 724.0, 726.0])
def test_rating_with_passes_finds_the_duty(water):
    """These flows once ended at a duty of zero: the root search met a huge value where F does not exist."""
    doc = json.loads((Path(__file__).parents[2] / "examples" / "toluene-cooler-shell-and-tube.opd.json").read_text())
    streams = {s["id"]: s for s in doc["streams"]}
    streams["S1"]["state"]["temperature"]["value"] = 368.15
    streams["S2"]["state"]["molar_flow"]["value"] = water
    results = simulate(doc)["document"]["results"]
    duty, feed, out = results["units"]["E-101"]["duty"]["value"], results["streams"]["S1"], results["streams"]["S3"]
    # enthalpy of toluene at 320, 330 and 368.15 K, kJ/kg, from its reference equation of state (Wolfram ThermodynamicData)
    T = out["temperature"]["value"]
    assert 320 < T < 330
    left = -120.1417 + (T - 320) / 10 * (120.1417 - 102.2423)
    assert duty == pytest.approx(feed["mass_flow"]["value"] * 1e3 * (-30.7138 - left), rel=0.005)
    assert 8.1e5 < duty < 8.3e5
