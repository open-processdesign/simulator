"""Original and Dortmund UNIFAC against the experimental VLE used in test_nrtl."""

import pytest

pytest.importorskip("thermo")

from test_nrtl import ENGINE, EW, MW, bubble, q  # noqa: E402

PACKAGES = ("UNIFAC", "UNIFAC_DORTMUND")


@pytest.mark.parametrize("package", PACKAGES)
@pytest.mark.parametrize("x,y,t_c", [(0.10, 0.418, 87.7), (0.30, 0.665, 78.0),
                                     (0.50, 0.779, 73.1), (0.80, 0.915, 67.6)])
def test_unifac_methanol_water_vle(package, x, y, t_c):
    temperature, vapour, _ = bubble(MW, {"methanol": x, "water": 1 - x}, package=package)
    assert temperature == pytest.approx(t_c + 273.15, abs=0.7)
    assert vapour["methanol"] == pytest.approx(y, abs=0.02)


@pytest.mark.parametrize("package", PACKAGES)
def test_unifac_ethanol_water_azeotrope_temperature(package):
    temperature, _, _ = bubble(EW, {"ethanol": 0.894, "water": 0.106}, package=package)
    assert temperature == pytest.approx(78.15 + 273.15, abs=0.6)


@pytest.mark.parametrize("package", PACKAGES)
def test_unifac_explains_a_missing_database_group_assignment(package):
    doc = {
        "format": "opd-flowsheet", "version": "0.1", "name": "missing group assignment",
        "components": [{"id": "helium", "name": "helium", "cas": "7440-59-7"}, MW[1]],
        "thermo": {"package": package},
        "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
        "streams": [{"id": "S", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                     "state": {"temperature": q(300, "K"), "pressure": q(101325, "Pa"),
                               "molar_flow": q(1, "mol/s"), "mole_fractions": {"helium": 0.1, "water": 0.9}}}],
    }
    result = ENGINE.simulate(doc)
    assert not result.converged
    assert any(issue.code == "unknown_component_data" and "helium" in issue.params["detail"]
               for issue in result.issues)
