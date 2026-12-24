import json

import pytest

from opd_engine.gerg2008 import properties


_CAS = (
    "74-82-8", "7727-37-9", "124-38-9", "74-84-0", "74-98-6", "75-28-5", "106-97-8",
    "78-78-4", "109-66-0", "110-54-3", "142-82-5", "111-65-9", "111-84-2", "124-18-5",
    "1333-74-0", "7782-44-7", "630-08-0", "7732-18-5", "7783-06-4", "7440-59-7", "7440-37-1",
)
_REFERENCE = {
    "temperature": 400,
    "pressure": 50e6,
    "composition": dict(zip(_CAS, (
        0.77824, 0.02, 0.06, 0.08, 0.03, 0.0015, 0.003, 0.0005, 0.00165, 0.00215,
        0.00088, 0.00024, 0.00015, 0.00009, 0.004, 0.005, 0.002, 0.0001, 0.0025, 0.007, 0.001,
    ))),
}


def test_nist_reference():
    # NIST usnistgov/AGA8, AGA8CODE/C/GERG2008_test_01.cpp, its only case:
    # the 21-component mixture at 400 K and 50,000 kPa.
    # mol/L * 1000 -> mol/m³, g/mol / 1000 -> kg/mol, K/kPa / 1000 -> K/Pa.
    # The factors for dP/dρ, d²P/dρ², and dP/dT are 1, 1/1000, and 1000.
    expected = {
        "molar_mass": 20.5427445016 / 1000,
        "molar_density": 12.79828626082062 * 1000,
        "pressure": 50000.0 * 1000,
        "z": 1.174690666383717,
        "dp_drho": 7000.694030193327,
        "d2p_drho2": 1129.526655214841 / 1000,
        "dp_dt": 235.9832292593096 * 1000,
        "internal_energy": -2746.492901212530,
        "enthalpy": 1160.280160510973,
        "entropy": -38.57590392409089,
        "cv": 39.02948218156372,
        "cp": 58.45522051000366,
        "speed_of_sound": 714.4248840596024,
        "gibbs_energy": 16590.64173014733,
        "joule_thomson": 7.155629581480913e-05 / 1000,
        "isentropic_exponent": 2.683820255058032,
    }
    result = properties(_REFERENCE)
    assert result["ok"], result
    # Binary64 operation order differs from C++; constrain round-off separately
    # from the reference program's much looser absolute checks.
    assert {key: result[key] for key in expected} == pytest.approx(expected, rel=1e-12, abs=0)
    assert result["issues"][0]["severity"] == "warning"
    json.dumps(result, allow_nan=False)


def test_methane_ideal_limit():
    result = properties({"temperature": 300, "pressure": 1, "composition": {"methane": 1}})
    assert result["ok"]
    # At 1 Pa, the ideal molar density is 1 / (8.314472 * 300) mol/m³,
    # and the ideal heat capacities differ by the gas constant.
    assert result["molar_density"] == pytest.approx(1 / (8.314472 * 300), rel=1e-7)
    assert result["z"] == pytest.approx(1, abs=1e-7)
    assert result["cp"] - result["cv"] == pytest.approx(8.314472, rel=1e-7)
    assert result["phase"] in ("vapor", "vapor_like")


def test_subcritical_density_branches():
    request = {"temperature": 150, "composition": {"methane": 1}}
    vapor = properties({**request, "pressure": 1e5})
    liquid = properties({**request, "pressure": 5e6})
    assert vapor["ok"] and liquid["ok"]
    assert vapor["phase"] == "vapor"
    assert liquid["phase"] == "liquid"
    assert vapor["molar_density"] < liquid["molar_density"]
    assert vapor["dp_drho"] > 0 and liquid["dp_drho"] > 0
    assert not liquid["two_phase_calculated"]


def test_thermodynamic_derivatives():
    base = {**_REFERENCE, "pressure": 5e6}
    state = properties(base)
    assert state["ok"]
    dt = 0.001
    low, high = (properties({**base, "temperature": 400 + sign*dt}) for sign in (-1, 1))
    assert (high["enthalpy"] - low["enthalpy"]) / (2*dt) == pytest.approx(state["cp"], rel=1e-7)
    rho = state["molar_density"]
    drho = 0.01
    low, high = (properties({"temperature": 400, "composition": base["composition"],
                             "molar_density": rho + sign*drho}) for sign in (-1, 1))
    # P = -∂A/∂V at fixed T and composition, and V = 1/ρ on a molar basis.
    derivative = (high["helmholtz_energy"] - low["helmholtz_energy"]) / (2*drho)
    assert rho**2 * derivative == pytest.approx(base["pressure"], rel=1e-7)


@pytest.mark.parametrize(("changes", "code"), [
    ({"composition": {"methane": 0.9}}, "out_of_range"),
    ({"composition": {"unobtainium": 1}}, "invalid_option"),
    ({"temperature": float("nan")}, "invalid_option"),
    ({"temperature": 59}, "out_of_range"),
    ({"pressure": 70e6 + 1}, "out_of_range"),
    ({"pressure": -1}, "out_of_range"),
    ({"pressure": True}, "invalid_option"),
    ({"molar_density": 5}, "invalid_option"),
])
def test_bad_input(changes, code):
    result = properties({**_REFERENCE, **changes})
    assert result["ok"] is False
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)
