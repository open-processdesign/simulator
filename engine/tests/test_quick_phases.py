"""The short calculations of `quick_phases.py` and `phase_split.py` give the numbers of the long ones to the last bit (T1313, T1314)."""

import json
import math
import random
from pathlib import Path

import numpy as np
import pytest
from thermo import CEOSGas, CEOSLiquid, FlashVL, GibbsExcessLiquid

from opd_engine.adapters import phase_split
from opd_engine.adapters.quick_phases import QuickFlash, QuickGas, QuickLiquid, activity_ln_phi
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def thermo_of(name, package=None):
    doc = json.loads((EXAMPLES / f"{name}.opd.json").read_text(encoding="utf-8"))
    if package:
        doc["thermo"] = {"package": package}
    return _Thermo(load(doc))


def mixtures(n, count, seed=1, absent=True):
    draw = random.Random(seed)
    for k in range(count):
        zs = [draw.random() ** 4 for _ in range(n)]
        if absent and k % 4 == 0:  # a component that is not there
            zs[draw.randrange(n)] = 0.0
        yield [z / sum(zs) for z in zs], draw


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_cubic_fugacities_are_those_of_thermo(package):
    flasher = thermo_of("hda-chemcad-validation", package).flasher
    seen = set()
    for quick, plain in ((flasher.gas, CEOSGas), (flasher.liquid, CEOSLiquid)):
        assert type(quick) in (QuickGas, QuickLiquid)
        for zs, draw in mixtures(quick.N, 150):
            T, P = draw.uniform(120.0, 1000.0), 10 ** draw.uniform(3.0, 7.5)
            at = quick.to_TP_zs(T, P, [1.0 / quick.N] * quick.N)
            long = plain(quick.eos_class, quick.eos_kwargs, HeatCapacityGases=quick.HeatCapacityGases, T=T, P=P, zs=at.zs)
            assert at.lnphis_at_zs(zs) == long.lnphis_at_zs(zs)
            seen.add(at.to_TP_zs(T, P, zs).eos_mix.phase)
    assert seen == {"l/g", "l", "g"}  # one root and two


@pytest.mark.parametrize("name, package", [("butanol-water-decanter", None), ("ethanol-extractive-distillation", None),
                                           ("methanol-water-column-nrtl", "WILSON"), ("methanol-water-column-nrtl", "UNIQUAC")])
def test_activity_fugacities_are_those_of_thermo(name, package):
    liquid = thermo_of(name, package).flasher.liquid
    for zs, draw in mixtures(liquid.N, 60, absent=package != "UNIQUAC"):  # `thermo` divides by a zero share there
        T, P = draw.uniform(280.0, 450.0), 10 ** draw.uniform(4.0, 6.0)
        at = liquid.to_TP_zs(T, P, [1.0 / liquid.N] * liquid.N)
        assert activity_ln_phi(at) is not None
        assert at.lnphis_at_zs(zs) == liquid.to_TP_zs(T, P, zs).lnphis() == GibbsExcessLiquid.lnphis_at_zs(at, zs)


def test_dissolved_gases_stay_with_thermo():
    """A Henry constant depends on the solvent, so it cannot be kept for other compositions."""
    doc = json.loads((EXAMPLES / "butanol-water-decanter.opd.json").read_text(encoding="utf-8"))
    doc["components"].append({"id": "nitrogen", "name": "Nitrogen", "cas": "7727-37-9"})
    doc["thermo"]["henry_components"] = ["nitrogen"]
    liquid = _Thermo(load(doc)).flasher.liquid
    assert liquid.has_henry_components and activity_ln_phi(liquid.to_TP_zs(300.0, 1e5, [0.3, 0.69, 0.01])) is None


@pytest.mark.parametrize("name, package, temperatures", [("hda-chemcad-validation", "SRK", (250.0, 700.0)), ("hda-chemcad-validation", "PR", (150.0, 400.0)),
                                                         ("ethanol-extractive-distillation", None, (330.0, 400.0))])
def test_the_stability_test_answers_as_the_one_of_thermo(name, package, temperatures):
    flasher = thermo_of(name, package).flasher
    assert isinstance(flasher, QuickFlash)
    answers = []
    for zs, draw in mixtures(flasher.N, 60):
        T, P = draw.uniform(*temperatures), 10 ** draw.uniform(4.5, 7.0)
        gas, liquid = (p.to_TP_zs(T, P, zs) for p in (flasher.gas, flasher.liquid))
        for pair in ((gas, liquid), (liquid, gas)):
            found = flasher.stability_test_Michelsen(T, P, zs, *pair)
            assert found == FlashVL.stability_test_Michelsen(flasher, T, P, zs, *pair)
            answers.append(found[0])
    assert {True, False} == set(answers)


def test_amounts_without_solids_are_those_of_the_general_function(monkeypatch):
    """A ceiling that no component reaches leads through the general function."""
    draw = np.random.default_rng(3)
    for _ in range(300):
        n, phases = int(draw.integers(2, 6)), int(draw.integers(1, 4))
        z = draw.random(n) + 1e-3
        z /= z.sum()
        ln_phi = draw.normal(0.0, 2.0, (phases, n))
        start = draw.random(phases)
        short = phase_split._amounts(z, ln_phi, start, np.full(n, math.inf))
        with monkeypatch.context() as m:
            m.setattr(phase_split, "_fluid_amounts", None)
            m.setattr(phase_split.np, "isinf", lambda x: np.zeros(1, dtype=bool))
            long = phase_split._amounts(z, ln_phi, start, np.full(n, math.inf))
        assert np.array_equal(short, long)


def test_the_split_need_not_be_calculated_only_where_it_lies_outside():
    from chemicals.rachford_rice import flash_inner_loop

    from opd_engine.adapters.quick_phases import _outside

    draw, seen = random.Random(5), set()
    for zs, _ in mixtures(4, 400):
        Ks = [math.exp(draw.gauss(0.0, 1.5)) for _ in zs]
        try:
            share = flash_inner_loop(zs, Ks)[0]
        except Exception:  # noqa: BLE001 — every K on one side of 1
            continue
        outside = _outside(zs, Ks)
        seen.add(outside)
        assert not outside or not -1e-6 <= share <= 1.0 + 1e-6
    assert seen == {True, False}
