"""Published structured packings and the wetted area of sheets (T393)."""

import math

import pytest

from opd_engine.mass_transfer import sheet_wetted_share
from opd_engine.structured_packings import structured_packings


def test_records_are_complete_and_agree_with_their_shape():
    rows = structured_packings({})["records"]
    assert len({row["name"] for row in rows}) == len(rows) == 10
    whole = [row for row in rows if row["corrugation_base"]]
    assert len(whole) == 2
    for row in rows:
        assert all(row["source"][key] for key in ("publisher", "title", "url", "attribution", "locator"))
        assert row["corrugation_angle"] in (pytest.approx(math.pi / 4), pytest.approx(math.pi / 3))
    for row in whole:
        base, height, side = row["corrugation_base"], row["corrugation_height"], row["corrugation_side"]
        assert side == pytest.approx(math.hypot(base / 2, height), rel=0.01)
        assert 4 * side / (base * height) == pytest.approx(row["specific_area"], rel=0.01)


def test_one_packing_and_unknown_names():
    assert structured_packings({"name": "Mellapak 250.Y"})["records"][0]["voidage"] == 0.98
    for bad in ({"name": "None"}, {"area": 250}, []):
        assert not structured_packings(bad)["ok"]


def test_wetted_share_of_sheets():
    """By hand for water on 250 m²/m³ at 18 m³/(m²·h): 1000/0.072 · √9.80665 · 0.005 / 250^1.5 = 0.05502."""
    assert sheet_wetted_share(0.005, 1000, 0.072, 250) == pytest.approx(1.16 * 0.05502**0.138, rel=1e-4)
    assert sheet_wetted_share(0.005, 1000, 0.072, 250, plastic=True) == pytest.approx(0.62 * sheet_wetted_share(0.005, 1000, 0.072, 250))
