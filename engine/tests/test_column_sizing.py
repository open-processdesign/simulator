"""Check active internals and vapour capacity on a solved column."""

import math

import pytest

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load

from test_distillation_column import ENGINE, column_doc, q, solve


@pytest.mark.parametrize(("internals", "extra", "height", "trays"), [
    ("trays", {"column_tray_spacing": q(0.45, "m"), "column_tray_efficiency": q(0.8, "1")}, 10.35, 23),
    ("packing", {"column_hetp": q(0.5, "m")}, 9, None),
])
def test_preliminary_column_size(internals, extra, height, trays):
    doc = column_doc(options={"column_internals": internals})
    doc["units"][1]["specs"].update(column_vapor_velocity=q(0.9, "m/s"), **extra)
    output = solve(doc)
    result = output["units"]["T-1"]
    assert result["column_internal_stages"] == q(18, "1")
    assert result["column_active_height"]["value"] == pytest.approx(height)
    if trays is None:
        assert "column_actual_trays" not in result
    else:
        assert result["column_actual_trays"] == q(trays, "1")

    th = _Thermo(load(doc))
    series = output["profiles"]["T-1"]["series"]
    peak = 0.0
    for j in range(1, 20):
        gas = th.flasher.gas.to(T=series["temperature"]["values"][j], P=result["pressure"]["value"],
                               zs=[series[f"y_{cid}"]["values"][j] for cid in th.ids])
        peak = max(peak, gas.V() * series["vapor_flow"]["values"][j])
    area = math.pi * result["column_diameter"]["value"]**2 / 4
    assert peak / area == pytest.approx(0.9)


def test_tray_efficiency_is_validated_before_the_solve():
    doc = column_doc(options={"column_internals": "trays"})
    doc["units"][1]["specs"].update(column_vapor_velocity=q(1, "m/s"), column_tray_spacing=q(0.45, "m"),
                                   column_tray_efficiency=q(1.2, "1"))
    assert any(i.code == "out_of_range" and i.params["spec"] == "column_tray_efficiency" for i in ENGINE.validate(doc))
