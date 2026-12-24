import json

import pytest

from opd_engine.fouling import fouling


def test_fouling_records():
    result = fouling({})
    json.dumps(result, allow_nan=False)
    assert result["ok"] and result["records"]
    records = result["records"]
    assert len({r["id"] for r in records}) == len(records)
    for record in records:
        source = record["source"]
        assert all(source[k] for k in ("publisher", "title", "year", "url", "attribution", "location"))
        assert source["license"] == "CC BY 4.0"
        assert all(record[k] for k in ("side", "service", "conditions", "published_resistance", "resistance"))
        assert set(record["validity"]) == {"temperature", "velocity"}


def test_fouling_conversion_and_filters():
    # Tube area = 3.14159e-4 m²; 0.3 m³/h = 8.33333e-5 m³/s, hence u = 0.265258 m/s.
    # Table 3's 10.15 in units of 10^-5 m² K/W is 0.0001015 m² K/W.
    result = fouling({"service": "Calcium carbonate scaling water", "side": "tube",
                      "temperature": 303.15, "velocity": 0.265258})
    assert result["ok"] and not result["issues"]
    record = result["records"][0]
    assert record["conditions"]["velocity"]["value"] == pytest.approx(0.265258, rel=1e-6)
    assert record["resistance"]["value"] == pytest.approx(0.0001015)


def test_fouling_outside_range():
    result = fouling({"temperature": 310, "velocity": 0.5})
    assert result["ok"] and result["records"][0]["resistance"] is None
    assert result["records"][0]["published_resistance"]["value"] == 10.15
    assert len(result["issues"]) == 2 * len(result["records"])
    assert all(i["severity"] == "warning" and i["code"] == "out_of_range" for i in result["issues"])
    json.dumps(result, allow_nan=False)


def test_treated_fouling_units():
    records = fouling({"side": "tube"})["records"]
    assert len(records) == 6
    treated = {r["conditions"]["frequency"]["value"]: r for r in records[1:]}
    # Experiment 3: 1.5 kHz = 1500 Hz and 2.93 × 10^-5 m² K/W = 0.0000293 m² K/W.
    assert treated[1500]["resistance"]["value"] == pytest.approx(0.0000293)
    assert treated[1500]["conditions"]["voltage"] == {"value": 40, "unit": "V"}


@pytest.mark.parametrize("request_data", [None, {"velocity": float("inf")}, {"side": "shell"}, {"temperature": True}])
def test_fouling_bad_input(request_data):
    result = fouling(request_data)
    json.dumps(result, allow_nan=False)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    if request_data and "side" in request_data:
        assert "tube" in result["issues"][0]["params"]["option"]
