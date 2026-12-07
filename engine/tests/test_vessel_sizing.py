"""Check both vessel capacity limits and their use at a solved flash."""

import json
import math
from pathlib import Path

import pytest

from opd_engine.adapters.reference import ReferenceAdapter, _Thermo
from opd_engine.adapters.vessel_sizing import vertical_separator
from opd_engine.models import load


@pytest.mark.parametrize(("gas", "liquid", "controlling"), [(1.0, 0.001, "gas"), (0.02, 0.05, "liquid")])
def test_vertical_separator_meets_both_capacity_limits(gas, liquid, controlling):
    diameter, height, volume, speed = vertical_separator(gas, liquid, 3.0, 600.0, 0.1, 60.0, 3.0, 0.5)
    area = math.pi * diameter**2 / 4
    assert speed == pytest.approx(0.1 * math.sqrt(199))
    assert height == pytest.approx(3 * diameter)
    assert volume == pytest.approx(0.5 * area * height)
    ratios = {"gas": gas / (speed * area), "liquid": (60 * liquid) / volume}
    assert ratios[controlling] == pytest.approx(1.0)
    assert all(value <= 1 + 1e-12 for value in ratios.values())


def test_flash_sizes_the_vessel_from_its_solved_phase_properties():
    path = Path(__file__).resolve().parents[2] / "examples" / "flash-drum.opd.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    vessel = next(u for u in doc["units"] if u["type"] == "flash")
    vessel["options"] = {"vessel_sizing": True}
    vessel["specs"].update({name: {"value": value, "unit": unit} for name, value, unit in (
        ("vessel_k_factor", 0.1, "m/s"), ("vessel_retention_time", 60.0, "s"),
        ("vessel_height_ratio", 3.0, "1"), ("vessel_liquid_level", 0.5, "1"),
    )})
    engine = ReferenceAdapter()
    result = engine.simulate(doc)
    assert result.converged, result.issues
    solved = result.document["results"]
    unit = solved["units"][vessel["id"]]
    th = _Thermo(load(doc))
    for stream in doc["streams"]:
        if stream["from"]["unit"] != vessel["id"]:
            continue
        port = stream["from"]["port"]
        state = solved["streams"][stream["id"]]
        phases = th.flasher.gas if port == "vapor" else th.flasher.liquid
        phase = phases.to(T=state["temperature"]["value"], P=state["pressure"]["value"],
                          zs=[state["mole_fractions"][c] for c in th.ids])
        volume_flow = state["molar_flow"]["value"] * phase.V()
        if port == "vapor":
            area = math.pi * unit["vessel_diameter"]["value"]**2 / 4
            assert volume_flow / area <= unit["vessel_gas_velocity_limit"]["value"] * (1 + 1e-12)
        else:
            assert unit["vessel_liquid_volume"]["value"] >= 60 * volume_flow * (1 - 1e-12)

    vessel["specs"]["temperature"]["value"] = 280
    single_phase = engine.simulate(doc)
    assert single_phase.converged, single_phase.issues
    assert any(issue.code == "vessel_sizing_phases" for issue in single_phase.issues)
    assert "vessel_diameter" not in single_phase.document["results"]["units"][vessel["id"]]
