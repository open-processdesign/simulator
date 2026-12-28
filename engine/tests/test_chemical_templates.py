"""D963. Use the same criteria as the original cases."""
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load
from opd_engine.runtime import simulate

ROOT = Path(__file__).resolve().parents[2]


def outlet(name, stream):
    doc = json.loads((ROOT / "examples" / (name+".opd.json")).read_text())
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    return doc, answer["document"]["results"]["streams"][stream]


def test_methanol_flowsheet():
    case = json.loads((ROOT / "validation/methanol-packed-bed.case.json").read_text())
    doc, product = outlet("templates/methanol-bed", "OUT0")
    feed = doc["streams"][0]["state"]
    for component, rate in case["request"]["inlet_flows"].items():
        assert feed["mole_fractions"][component]*feed["molar_flow"]["value"] == pytest.approx(rate)
    target = case["checks"][0]
    rate = product["mole_fractions"]["methanol"]*product["molar_flow"]["value"]
    assert rate == pytest.approx(target["reference"], rel=target["tolerance"])


def test_mtbe_activity_balance():
    doc, product = outlet("mtbe-liquid-equilibrium", "S2")
    th = _Thermo(load(doc))
    t, p = product["temperature"]["value"], product["pressure"]["value"]
    xs = [product["mole_fractions"][key] for key in th.ids]
    gammas = th.flasher.liquid.to(T=t, P=p, zs=xs).gammas()
    a = {key: x*g for key, x, g in zip(th.ids, xs, gammas, strict=True)}
    assert a["mtbe"]/(a["methanol"]*a["isobutene"]) == pytest.approx(math.exp(4703/t-10.3), rel=1e-6)
