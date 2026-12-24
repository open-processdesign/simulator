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


def specified(composition, package="UNIFAC", pressure=101325, **spec):
    doc = separation("three_phase_flash", package, composition, temperature=300, pressure=pressure)
    doc["streams"][0]["state"]["pressure"] = q(101325, "Pa")
    unit = doc["units"][1]
    del unit["specs"]["temperature"]
    unit["specs"].update({name: q(value, "W" if name == "duty" else "1") for name, value in spec.items()})
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    streams = result.document["results"]["streams"]
    return result.document["results"]["units"]["D"], {p: streams[p] for p in ["vapor", *LIQUID_PORTS]}


@pytest.mark.parametrize("composition", [{"butanol": 0.25, "water": 0.70, "ethanol": 0.05}, {"butanol": 0.10, "water": 0.90}])
def test_vapour_fraction_and_duty_give_the_same_three_phases(composition):
    unit, streams = specified(composition, vapor_fraction=0.15)
    flows = {p: s["molar_flow"]["value"] for p, s in streams.items()}
    assert flows["vapor"] == pytest.approx(0.15, abs=1e-9)
    assert min(flows.values()) > 0.01
    for comp, feed in composition.items():
        assert sum(flows[p] * s["mole_fractions"][comp] for p, s in streams.items()) == pytest.approx(feed, abs=1e-9)
    # The heat of that state, given as the specification, must lead back to it.
    again, same = specified(composition, duty=unit["duty"]["value"])
    assert again["temperature"]["value"] == pytest.approx(unit["temperature"]["value"], abs=1e-6)
    for port in flows:
        assert same[port]["molar_flow"]["value"] == pytest.approx(flows[port], abs=1e-6)
        assert same[port]["mole_fractions"] == pytest.approx(streams[port]["mole_fractions"], abs=1e-6)


def test_two_components_boil_at_one_temperature_while_both_liquids_last():
    composition = {"butanol": 0.10, "water": 0.90}
    found = [specified(composition, vapor_fraction=share) for share in (0.05, 0.20)]
    (low, a), (high, b) = found
    assert high["temperature"]["value"] == pytest.approx(low["temperature"]["value"], abs=1e-6)
    for port in ["vapor", *LIQUID_PORTS]:
        assert a[port]["mole_fractions"] == pytest.approx(b[port]["mole_fractions"], abs=1e-6)
    # Lever rule for the liquids left beside 0.2 mol of vapour.
    y, light, heavy = (b[p]["mole_fractions"]["butanol"] for p in ["vapor", *LIQUID_PORTS])
    assert b["light_liquid"]["molar_flow"]["value"] == pytest.approx((0.10 - 0.20 * y - 0.80 * heavy) / (light - heavy), abs=1e-7)


@pytest.mark.parametrize("share,port", [(0.0, "heavy_liquid"), (1.0, "vapor")])
def test_one_component_leaves_as_one_phase(share, port):
    unit, streams = specified({"water": 1}, vapor_fraction=share)
    assert unit["temperature"]["value"] == pytest.approx(373.15, abs=0.1)
    assert streams[port]["molar_flow"]["value"] == pytest.approx(1)


def test_adiabatic_three_phase_flash_keeps_the_heat_of_the_feed():
    unit, _ = specified({"butanol": 0.25, "water": 0.75}, pressure=2000, duty=0.0)
    assert unit["duty"]["value"] == pytest.approx(0, abs=1e-3)
    assert unit["temperature"]["value"] < 300
    assert unit["vapor_fraction"]["value"] > 0


@pytest.mark.parametrize("specs", [{}, {"temperature": 350, "duty": 0}])
def test_the_three_phase_flash_takes_one_thermal_specification(specs):
    doc = separation("three_phase_flash", "UNIFAC", {"butanol": 0.25, "water": 0.75}, temperature=350, pressure=101325)
    unit = doc["units"][1]
    del unit["specs"]["temperature"]
    unit["specs"].update({k: q(v, {"temperature": "K", "duty": "W"}[k]) for k, v in specs.items()})
    assert ENGINE.validate(doc)
    assert not ENGINE.simulate(doc).converged


@pytest.mark.parametrize("spec", [{"temperature": 300}, {"duty": 0.0}])
def test_a_gas_above_its_critical_point_leaves_as_vapour(spec):
    doc = separation("three_phase_flash", "PR", {"water": 1}, temperature=300, pressure=5e6)
    doc["components"] = [{"id": "h2", "name": "hydrogen", "cas": "1333-74-0"}, {"id": "ch4", "name": "methane", "cas": "74-82-8"}]
    doc["streams"][0]["state"]["mole_fractions"] = {"h2": 0.5, "ch4": 0.5}
    doc["units"][1]["specs"] = {"pressure": q(5e6, "Pa"), **{k: q(v, "K" if k == "temperature" else "W") for k, v in spec.items()}}
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    assert result.document["results"]["streams"]["vapor"]["molar_flow"]["value"] == pytest.approx(1)
