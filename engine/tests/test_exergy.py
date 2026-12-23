"""Independent stream exergy checks (T251)."""

import json
import math

import pytest

from opd_engine.adapters.steam import SteamFlasher
from opd_engine.exergy import exergy
from opd_engine.runtime import simulate

T0, P0, R = 298.15, 101325.0, 8.314462618
CAS = {"N2": "7727-37-9", "O2": "7782-44-7", "CO2": "124-38-9",
       "H2O": "7732-18-5", "Ar": "7440-37-1", "CH4": "74-82-8", "He": "7440-59-7",
       "CH3OH": "67-56-1"}


def q(value, unit):
    return {"value": value, "unit": unit}


def state(zs, T=T0, P=P0, flow=1.0):
    return {"temperature": q(T, "K"), "pressure": q(P, "Pa"),
            "molar_flow": q(flow, "mol/s"), "mole_fractions": zs}


def document(streams, species=None, package="IDEAL"):
    if species is None:
        species = sorted({c for st in streams.values() for c in st["mole_fractions"]})
    return {"name": "Exergy test", "components": [{"id": c, "name": c, "cas": CAS[c]} for c in species],
            "thermo": {"package": package}, "results": {"converged": True, "streams": streams}}


def run(doc, request=None):
    result = exergy(doc, request or {})
    assert result["ok"], result["issues"]
    json.dumps(result, allow_nan=False)
    return result


@pytest.mark.parametrize(("component", "package"), [("N2", "IDEAL"), ("H2O", "PR"), ("H2O", "IAPWS97")])
def test_physical_exergy_zero_at_dead_state(component, package):
    doc = document({"dead": state({component: 1})}, package=package)
    assert run(doc)["streams"]["dead"]["physical"] == {"molar": q(0.0, "J/mol"), "flow": q(0.0, "W")}


def test_ideal_gas_pressure_exergy():
    doc = document({"compressed": state({"N2": 1}, P=3 * P0, flow=2)})
    physical = run(doc)["streams"]["compressed"]["physical"]
    # At fixed T, delta H = 0 and delta S = -R ln(3). Two mol/s double the rate.
    assert physical["molar"]["value"] == pytest.approx(R * T0 * math.log(3))
    assert physical["flow"] == q(pytest.approx(2 * R * T0 * math.log(3)), "W")


def test_heated_monatomic_ideal_gas():
    doc = document({"hot": state({"Ar": 1}, T=2 * T0)})
    physical = run(doc)["streams"]["hot"]["physical"]
    # Monatomic ideal gas: integral Cp dT = (5R/2)*T0; integral Cp/T dT = (5R/2)*ln(2).
    assert physical["molar"]["value"] == pytest.approx(2.5 * R * T0 * (1 - math.log(2)), rel=1e-5)


def test_saturated_water_preserves_solved_phase():
    streams = {}
    for label, vf in (("liquid", 0), ("steam", 1)):
        sat = SteamFlasher().flash(P=P0, VF=vf)
        streams[label] = {**state({"H2O": 1}, T=sat.T), "molar_enthalpy": q(sat.H(), "J/mol"),
                          "vapor_fraction": q(vf, "1")}
        if vf == 0:
            streams[label]["molar_entropy"] = q(sat.S(), "J/(mol*K)")
    result = run(document(streams, package="IAPWS97"))["streams"]
    liquid, steam = (result[s]["physical"]["molar"]["value"] for s in ("liquid", "steam"))
    # Near 100 C the IAPWS water/steam tables give latent heat about 2257 kJ/kg.
    # At coexistence delta S = latent heat / Tsat, with 0.018015 kg/mol of water.
    assert steam - liquid == pytest.approx(2257000 * 0.018015 * (1 - T0 / 373.15), rel=0.001)


def test_reference_gases_and_default_humidity():
    gases = ("N2", "O2", "CO2", "Ar")
    result = run(document({gas: state({gas: 1}) for gas in gases}))
    # Water saturation pressure is about 3169 Pa at 25 C (IAPWS-IF97).
    water = 3169 / 2
    dry_pressure = P0 - water
    partial = {"N2": .7808 * dry_pressure, "O2": .2095 * dry_pressure, "CO2": .0004 * dry_pressure,
               "Ar": .0093 * dry_pressure, "H2O": water}
    assert result["environment"]["partial_pressures"] == pytest.approx(partial, rel=5e-4)
    assert sum(result["environment"]["partial_pressures"].values()) == pytest.approx(P0)
    for gas in gases:
        # Isothermal reversible expansion of the pure gas from P0 to its partial pressure.
        chemical = result["streams"][gas]["chemical"]["molar"]["value"]
        assert chemical == pytest.approx(R * T0 * math.log(P0 / partial[gas]), abs=1.0)


@pytest.mark.parametrize(("package", "rh", "tolerance"), [
    ("IDEAL", 0.5, 0.2), ("IAPWS97", 0.5, 1e-8), ("PR", 0.5, 450),
    ("IDEAL", 1.0, 0.2), ("IAPWS97", 1.0, 1e-8),
])
def test_liquid_water_chemical_exergy(package, rh, tolerance):
    doc = document({"water": state({"H2O": 1})}, species=["H2O", "N2"] if package == "IDEAL" else ["H2O"],
                   package=package)
    water = run(doc, {"relative_humidity": rh})["streams"]["water"]
    # At 25 C, f_liquid ~= Psat, and water in air is at RH*Psat.
    # Allow 0.2 J/mol for different Psat correlations and 450 J/mol for PR's liquid fugacity.
    expected = R * T0 * math.log(1 / rh)
    assert water["chemical_components"]["H2O"]["value"] == pytest.approx(expected, abs=tolerance)
    assert water["chemical"]["molar"]["value"] == pytest.approx(expected, abs=tolerance)


def test_ideal_liquid_mixture_chemical_exergy():
    streams = {"mix": state({"CH3OH": 0.3, "H2O": 0.7}), "methanol": state({"CH3OH": 1})}
    result = run(document(streams))
    # Raoult: f_water = 0.7*Psat_water, and p_w = 0.5*Psat_water.
    water = R * T0 * math.log(0.7 / 0.5)
    # At the same T and P, the reference potentials and Psat_methanol cancel
    # between pure and mixed methanol. Its change is RT*ln(0.3*Psat/Psat).
    pure = result["streams"]["methanol"]["chemical"]["molar"]["value"]
    methanol = pure + R * T0 * math.log(0.3)
    mix = result["streams"]["mix"]
    assert mix["chemical_components"]["H2O"]["value"] == pytest.approx(water, abs=0.2)
    assert mix["chemical_components"]["CH3OH"]["value"] == pytest.approx(methanol, abs=1e-8)
    assert mix["chemical"]["molar"]["value"] == pytest.approx(0.7 * water + 0.3 * methanol, abs=0.2)


def test_methane_chemical_exergy_from_its_combustion():
    dry_air = {"N2": 0.79, "O2": 0.20, "CO2": 0.01}
    result = run(document({"fuel": state({"CH4": 1}, P=100000)}),
                 {"P0": 100000, "relative_humidity": 0.8, "dry_air_mole_fractions": dry_air})
    # CH4 + 2 O2 -> CO2 + 2 H2O(g). NIST-JANAF gas formation Gibbs energies
    # near 298 K give delta G° = -394.4 + 2*(-228.6) - (-50.8) = -800.8 kJ/mol.
    # At 1 bar use pH2O ≈ 0.8*3169 Pa and Q = yCO2*yH2O²/yO2² (pure CH4).
    y_water = 0.8 * 3169 / 100000
    quotient = 0.01 * (1 - y_water) * y_water**2 / (0.20 * (1 - y_water))**2
    expected = 800800 - R * T0 * math.log(quotient)
    fuel = result["streams"]["fuel"]
    assert fuel["chemical"]["molar"]["value"] == pytest.approx(expected, abs=600)
    assert fuel["total"]["flow"]["value"] == pytest.approx(fuel["chemical"]["molar"]["value"])


def test_solved_adiabatic_mixer():
    inlet_a, inlet_b = state({"N2": 1}), state({"O2": 1})
    doc = document({"A": inlet_a, "B": inlet_b})
    del doc["results"]
    doc["units"] = [{"id": uid, "type": kind} for uid, kind in
                    [("A", "feed"), ("B", "feed"), ("M", "mixer"), ("P", "product")]]
    doc["streams"] = [
        {"id": "S1", "from": {"unit": "A", "port": "out"}, "to": {"unit": "M", "port": "in1"}, "state": inlet_a},
        {"id": "S2", "from": {"unit": "B", "port": "out"}, "to": {"unit": "M", "port": "in2"}, "state": inlet_b},
        {"id": "S3", "from": {"unit": "M", "port": "out"}, "to": {"unit": "P", "port": "in"}},
    ]
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    streams = run(solved["document"])["streams"]
    a, b, mixed = (streams[s]["total"]["flow"]["value"] for s in ("S1", "S2", "S3"))
    # Rates of the pure-component contributions add across the mixer.
    # For two mol/s at x=1/2 each, entropy of mixing is 2 R ln(2) J/(s K).
    assert a + b >= mixed
    assert a + b - mixed == pytest.approx(2 * R * T0 * math.log(2), abs=1e-5)


def test_missing_chemical_values_preserve_physical():
    doc = document({"mixed": state({"He": 0.2, "N2": 0.8}, P=2 * P0),
                    "dry": state({"H2O": 1}), "pure": state({"N2": 1})})
    result = run(doc, {"relative_humidity": 0})
    mixed, dry, pure = (result["streams"][s] for s in ("mixed", "dry", "pure"))
    assert mixed["physical"]["molar"]["value"] == pytest.approx(R * T0 * math.log(2))
    assert mixed["chemical"] == mixed["total"] == {"molar": None, "flow": None}
    assert mixed["chemical_components"]["He"] is None
    assert mixed["missing_components"] == ["He"]
    assert dry["missing_components"] == ["H2O"]
    assert pure["missing_components"] == []
    assert [i["severity"] for i in result["issues"]] == ["warning", "warning"]


def test_empty_stream_has_zero_rates_and_no_molar_values():
    doc = document({"S": {"molar_flow": q(0, "mol/s")}}, species=["N2"])
    stream = run(doc)["streams"]["S"]
    for part in ("physical", "chemical", "total"):
        assert stream[part] == {"molar": None, "flow": q(0, "W")}


@pytest.mark.parametrize(("options", "code"), [
    ({"T0": 330}, "out_of_range"), ({"P0": 500}, "out_of_range"),
    ({"relative_humidity": float("nan")}, "out_of_range"),
    ({"relative_humidity": True}, "out_of_range"),
    ({"dry_air_mole_fractions": {"N2": 1}}, "invalid_option"),
    ({"dry_air_mole_fractions": {"N2": 0.79, "O2": 0.20, "CO2": 0.02}}, "fractions_not_normalized"),
])
def test_bad_environment(options, code):
    result = exergy(document({"S": state({"N2": 1})}), options)
    assert not result["ok"] and result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)


def test_bad_results_are_json():
    doc = document({"S": state({"N2": 1})})
    doc["results"]["streams"]["S"]["molar_flow"]["value"] = float("inf")
    result = exergy(doc, {})
    assert not result["ok"] and result["issues"][0]["code"] == "out_of_range"
    json.dumps(result, allow_nan=False)
    result = exergy({"results": {"converged": False}}, {})
    assert not result["ok"] and result["issues"][0]["code"] == "utilities_need_results"
