"""T1523. Scaling checks on the saved problems, no external validation claim."""
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate


@pytest.mark.parametrize("name", ["benzene-toluene-column", "hda-benzene-plant-template"])
def test_half_load(name):
    doc = json.loads((Path(__file__).resolve().parents[2] / "examples" / (name+".opd.json")).read_text())
    column = next(u["id"] for u in doc["units"] if u["type"] == "shortcut_column")
    top = next(s["id"] for s in doc["streams"] if s["from"] == {"unit": column, "port": "distillate"})

    def run():
        answer = simulate(doc)
        assert answer["converged"], answer["issues"]
        results = answer["document"]["results"]
        product = results["streams"][top]
        values = results["units"][column]
        assert values["pressure"]["value"] > 0 and values["reflux_ratio"]["value"] > 0
        assert product["temperature"]["value"] > 0
        return (product["mole_fractions"]["benzene"], values["stages"]["value"],
                product["molar_flow"]["value"], values["reboiler_duty"]["value"])

    x, stages, rate, heat = run()
    for stream in doc["streams"]:
        if "molar_flow" in stream.get("state", {}):
            stream["state"]["molar_flow"]["value"] /= 2
    assert run() == pytest.approx((x, stages, rate/2, heat/2))
