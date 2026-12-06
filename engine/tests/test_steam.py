"""IAPWS R7-97 numerical verification and a pure-water utility flowsheet."""

import pytest

from opd_engine.adapters.steam import SteamFlasher
from test_reference_adapter import q, run, stream


# T [K], P [Pa], h [J/kg], s [J/(kg K)], v [m³/kg], cp [J/(kg K)].
@pytest.mark.parametrize(
    "T,P,h,s,v,cp",
    [
        (300, 3e6, 115331.273, 392.294792, 0.00100215168, 4173.01218),
        (700, 3500, 3335683.75, 10174.9996, 92.3015898, 2081.41274),
        (650, 25.5837018e6, 1863430.19, 4054.27273, 0.002, 13893.5717),
        (1500, 0.5e6, 5219768.55, 9654.08875, 1.38455090, 2616.09445),
    ],
)
def test_if97_verification_tables(T, P, h, s, v, cp):
    state = SteamFlasher().flash(T=T, P=P)
    phase = state.liquid0 or state.gas
    # Region 3 uses IAPWS's backward density correlations.
    assert state.H() == pytest.approx(h * 0.01801528, rel=6e-5)
    assert state.S() == pytest.approx(s * 0.01801528, rel=6e-5)
    assert 1 / phase.rho_mass() == pytest.approx(v, rel=6e-5)
    assert phase.Cp_mass() == pytest.approx(cp, rel=3e-4)


@pytest.mark.parametrize("P", [1e6, 20e6])
def test_quality_enthalpy_and_entropy_agree_at_saturation(P):
    flasher = SteamFlasher()
    state = flasher.flash(P=P, VF=0.35)
    assert state.liquid0.rho_mass() > state.gas.rho_mass()
    assert state.gas.H() > state.liquid0.H()
    assert flasher.flash(P=P, H=state.H()).VF == pytest.approx(0.35)
    assert flasher.flash(P=P, S=state.S()).VF == pytest.approx(0.35)
    assert flasher.flash(T=state.T, P=P).VF == 0


@pytest.mark.parametrize("T,P", [(450, 5e6), (530, 1e6), (650, 25e6), (1450, 5e6)])
def test_enthalpy_and_entropy_inversion_single_phase(T, P):
    flasher = SteamFlasher()
    state = flasher.flash(T=T, P=P)
    assert flasher.flash(P=P, H=state.H()).T == pytest.approx(T, abs=1e-5)
    assert flasher.flash(P=P, S=state.S()).T == pytest.approx(T, abs=1e-5)


def test_heater_makes_wet_steam_at_the_specified_duty():
    doc = {
        "format": "opd-flowsheet", "version": "0.1", "name": "wet steam",
        "thermo": {"package": "IAPWS97"},
        "components": [{"id": "water", "name": "water", "cas": "7732-18-5"}],
        "units": [{"id": "F", "type": "feed"},
                  {"id": "H", "type": "heater", "specs": {"duty": q(20000, "W")}},
                  {"id": "P", "type": "product"}],
        "streams": [{"id": "in", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H", "port": "in"},
                     "state": {"temperature": q(300, "K"), "pressure": q(1e6, "Pa"),
                               "molar_flow": q(1, "mol/s"), "mole_fractions": {"water": 1}}},
                    {"id": "out", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P", "port": "in"}}],
    }
    result, _ = run(doc)
    assert stream(result, "out")["T"] == pytest.approx(453.035632)
    # At 1 MPa: feed h≈113.49, saturated liquid h≈762.68, steam h≈2777.12 (kJ/kg).
    latent_heat = 2777.12 - 762.68
    expected_quality = (113.49 + 20 / 0.01801528 - 762.68) / latent_heat
    assert stream(result, "out")["VF"] == pytest.approx(expected_quality, abs=2e-5)


def test_if97_rejects_non_water_components():
    from opd_engine.adapters.reference import ReferenceAdapter

    issues = ReferenceAdapter().validate({
        "format": "opd-flowsheet", "version": "0.1", "name": "unsupported component",
        "thermo": {"package": "IAPWS97"},
        "components": [{"id": "methanol", "name": "methanol", "cas": "67-56-1"}],
        "units": [], "streams": [],
    })
    assert any(issue.code == "unknown_component_data" and "water" in issue.params["detail"] for issue in issues)
