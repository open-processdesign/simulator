import json

import pytest

from opd_engine.catalyst_data import catalyst_data


def test_catalogue_provenance_and_reactor_units():
    result = catalyst_data({})
    records = result["records"]
    assert result["ok"] and len({row["id"] for row in records}) == len(records) == 8
    for row in records:
        assert all(row["source"][key] for key in (
            "publisher", "title", "year", "url", "licence", "attribution", "locator"))
        if row["bulk_density"] is not None:
            assert 0 < row["particle_porosity"] < 1 and 0 < row["voidage"] < 1
            assert 0 < row["bulk_density"] < row["true_density"]
        assert row["particle_density"] is None
    ir, pd = records[:2]
    # 3 mm is 0.003 m, 30 wt% is 0.30, 90 m²/g is 90,000 m²/kg.
    assert ir["reactor_inputs"]["packed_bed"] == {
        "particle_diameter": 0.003, "voidage": 0.730, "catalyst_density": 1300}
    assert ir["active_mass_fraction"] == 0.30
    assert ir["bet_surface_area"] == 90000
    assert pd["reactor_inputs"]["trickle_bed"] == {"catalyst_density": 442}
    # 80 °C + 273.15 = 353.15 K.
    assert ir["conditions"]["validity"]["temperature"][0] == 353.15
    json.dumps(result, allow_nan=False)


def test_filters_and_range():
    selection = {"form": "spheres", "reaction": "carbon_tetrachloride_hydrodechlorination"}
    result = catalyst_data({**selection, "conditions": {"temperature": 433.15}})
    assert [row["id"] for row in result["records"]] == ["pd_activated_carbon"]
    assert result["records"][0]["within_reported_range"]
    outside = catalyst_data({**selection, "conditions": {"temperature": 440}})
    assert outside["issues"][0]["code"] == "out_of_range"
    assert outside["issues"][0]["severity"] == "warning"
    assert not outside["records"][0]["within_reported_range"]
    assert "reactor_inputs" not in outside["records"][0]
    assert catalyst_data({"reaction": selection["reaction"], "form": "powder"})["issues"][0]["params"]["available"] == ["cylinders", "spheres"]


@pytest.mark.parametrize("request_value", [
    None, {"id": []}, {"conditions": []}, {"conditions": {"temperature": float("inf")}},
])
def test_bad_input_is_json(request_value):
    result = catalyst_data(request_value)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)

def test_new_catalyst_units_and_missing_properties():
    reforming = catalyst_data({"id": "atr_ni_caal"})["records"][0]
    # 24.239 m?/g = 24,239 m?/kg, and 0.355 mm = 0.000355 m.
    assert reforming["bet_surface_area"] == 24239
    assert reforming["particle_diameter_range"] == [0.000355, 0.001]
    assert reforming["active_component_mass_fractions"] == {"NiO": 0.15}
    assert reforming["reactor_inputs"] == {"packed_bed": {}, "trickle_bed": {}}
    methanation = catalyst_data({"reaction": "carbon_dioxide_methanation"})
    assert len(methanation["records"]) == 3
    assert methanation["records"][-1]["active_mass_fraction"] == pytest.approx(0.095)
