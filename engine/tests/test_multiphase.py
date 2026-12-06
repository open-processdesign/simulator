"""Tie-line and material-balance verification for liquid–liquid and three-phase units."""

import pytest

from test_nrtl import ENGINE, EW, q


BUTANOL = {"id": "butanol", "name": "1-butanol", "cas": "71-36-3"}
WATER = EW[1]
ETHANOL = EW[0]
LIQUID_PORTS = ["light_liquid", "heavy_liquid"]


def separation(unit, package, composition, *, temperature, pressure, binary_parameters=()):
    comps = [c for c in (BUTANOL, WATER, ETHANOL) if c["id"] in composition]
    ports = LIQUID_PORTS if unit == "decanter" else ["vapor", *LIQUID_PORTS]
    specs = {"temperature": q(temperature, "K"), "pressure": q(pressure, "Pa")}
    return {
        "format": "opd-flowsheet", "version": "0.1", "name": unit,
        "components": comps, "thermo": {"package": package, "binary_parameters": list(binary_parameters)},
        "units": [{"id": "F", "type": "feed"}, {"id": "D", "type": unit, "specs": specs},
                  *({"id": "P_" + port, "type": "product"} for port in ports)],
        "streams": [{"id": "feed", "from": {"unit": "F", "port": "out"}, "to": {"unit": "D", "port": "in"},
                     "state": {"temperature": q(temperature, "K"), "pressure": q(pressure, "Pa"),
                               "molar_flow": q(1.0, "mol/s"), "mole_fractions": composition}},
                    *({"id": port, "from": {"unit": "D", "port": port},
                       "to": {"unit": "P_" + port, "port": "in"}} for port in ports)],
    }


def test_decanter_reproduces_the_fitted_butanol_water_tie_line():
    # NRTL b [K], regressed against the IUPAC–NIST pair at 298.15 K with alpha = 0.3.
    params = [
        {"i": "butanol", "j": "water", "name": "nrtl_b", "value": -56.13948499, "source": "regression"},
        {"i": "water", "j": "butanol", "name": "nrtl_b", "value": 1224.10866077, "source": "regression"},
        {"i": "butanol", "j": "water", "name": "nrtl_alpha", "value": 0.3, "source": "regression"},
    ]
    doc = separation("decanter", "NRTL", {"butanol": 0.25, "water": 0.75},
                     temperature=298.15, pressure=1e5, binary_parameters=params)
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    outlets = result.document["results"]["streams"]
    assert outlets["heavy_liquid"]["mole_fractions"]["butanol"] == pytest.approx(0.0191, abs=1e-6)
    assert outlets["light_liquid"]["mole_fractions"]["butanol"] == pytest.approx(0.488, abs=1e-6)
    expected_light = (0.25 - 0.0191) / (0.488 - 0.0191)
    assert outlets["light_liquid"]["molar_flow"]["value"] == pytest.approx(expected_light, abs=1e-6)


def test_three_phase_flash_closes_all_three_component_balances():
    composition = {"butanol": 0.25, "water": 0.70, "ethanol": 0.05}
    doc = separation("three_phase_flash", "UNIFAC", composition, temperature=361, pressure=86250)
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    streams = result.document["results"]["streams"]
    outlets = [streams[p] for p in ["vapor", *LIQUID_PORTS]]
    for outlet in outlets:
        assert outlet["molar_flow"]["value"] > 0.01
    assert outlets[0]["vapor_fraction"]["value"] == 1
    assert outlets[1]["mole_fractions"]["butanol"] > outlets[2]["mole_fractions"]["butanol"]
    for comp, feed in composition.items():
        assert sum(s["molar_flow"]["value"] * s["mole_fractions"][comp] for s in outlets) == pytest.approx(feed, abs=1e-7)


def test_decanter_reports_when_vapour_needs_a_third_outlet():
    doc = separation("decanter", "UNIFAC", {"butanol": 0.25, "water": 0.75},
                     temperature=410, pressure=1e5)
    result = ENGINE.simulate(doc)
    assert not result.converged
    assert any(issue.code == "decanter_vapour" for issue in result.issues)


@pytest.mark.parametrize("composition", [{"water": 1},
                                        {"butanol": 0, "water": 1},
                                        {"butanol": 0, "water": 0.99, "ethanol": 0.01}])
def test_single_liquid_uses_only_the_heavy_outlet(composition):
    doc = separation("decanter", "UNIFAC", composition, temperature=298.15, pressure=1e5)
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    streams = result.document["results"]["streams"]
    assert streams["heavy_liquid"]["molar_flow"]["value"] == pytest.approx(1)
    assert streams["light_liquid"]["molar_flow"]["value"] == 0
