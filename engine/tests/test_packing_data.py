import json
import pytest
from opd_engine.packing_data import packing_record
from opd_engine.runtime import packings_json


def test_geometry():
    table = json.loads(packings_json())
    assert len({r["id"] for r in table}) == len(table) == 5
    for row in table:
        s = row["settings"]
        assert 0 < s["voidage"] < 1
        assert row["geometric_factor_per_m"] == pytest.approx(s["specific_area"]/s["voidage"]**3)
    assert packing_record("intalox-25")["settings"]["packing_size"] == .025


def test_lookup():
    with pytest.raises(ValueError):
        packing_record("absent")
    packing_record("berl-15")["settings"].clear()
    assert packing_record("berl-15")["settings"]["c1"] == 32
