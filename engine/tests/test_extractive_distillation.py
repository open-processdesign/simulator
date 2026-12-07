"""Verify solvent-assisted distillation and the ternary VLE used by the example."""

import json
from pathlib import Path

import pytest

from opd_engine.adapters.reference import ReferenceAdapter, _Thermo
from opd_engine.models import load

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "ethanol-extractive-distillation.opd.json"


@pytest.mark.parametrize(("x_ethanol_solvent_free", "w_glycol", "temperature", "y_ethanol"), [
    (0.2003, 0.2005, 358.66, 0.5438),
    (0.9505, 0.4021, 359.87, 0.9636),
])
def test_ternary_bubble_points_against_zhang(x_ethanol_solvent_free, w_glycol, temperature, y_ethanol):
    # Zhang et al., J. Chem. Eng. Data 61 (2016); doi:10.1021/acs.jced.6b00264.
    th = _Thermo(load(json.loads(EXAMPLE.read_text(encoding="utf-8"))))
    m_ethanol, m_water, m_glycol = th.constants.MWs
    x = x_ethanol_solvent_free
    ethanol_water = (1 - w_glycol) / (x * m_ethanol + (1 - x) * m_water)
    overall = [x * ethanol_water, (1 - x) * ethanol_water, w_glycol / m_glycol]
    flash = th.flash_raw([n / sum(overall) for n in overall], P=101300, VF=0)
    assert flash.T == pytest.approx(temperature, abs=2.5)
    assert flash.gas.zs[0] == pytest.approx(y_ethanol, abs=0.025)


def test_solvent_column_outperforms_the_binary_column_and_closes_balances():
    case = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    engine = ReferenceAdapter()
    with_solvent = engine.simulate(case)
    assert with_solvent.converged, with_solvent.issues
    solved = with_solvent.document["results"]["streams"]
    dry = solved["S3"]["mole_fractions"]["ethanol"]
    assert dry > 0.895  # Atmospheric binary azeotropic ethanol mole fraction (Perry, 7th ed., Table 13-1).
    assert solved["S4"]["molar_flow"]["value"] * solved["S4"]["mole_fractions"]["eg"] > 0.999 * 150

    for cid in ("ethanol", "water", "eg"):
        rates = {sid: state["molar_flow"]["value"] * state["mole_fractions"].get(cid, 0)
                 for sid, state in solved.items()}
        assert rates["S1"] + rates["S2"] == pytest.approx(rates["S3"] + rates["S4"], abs=6e-5)

    th = _Thermo(load(case))
    enthalpy_rates = {}
    for sid, state in solved.items():
        zs = [state["mole_fractions"].get(cid, 0) for cid in th.ids]
        enthalpy_rates[sid] = state["molar_flow"]["value"] * th.flasher.liquid.to(
            T=state["temperature"]["value"], P=state["pressure"]["value"], zs=zs).H()
    duties = with_solvent.document["results"]["units"]["T-1"]
    assert enthalpy_rates["S1"] + enthalpy_rates["S2"] + sum(
        duties[k]["value"] for k in ("condenser_duty", "reboiler_duty")) == pytest.approx(
        enthalpy_rates["S3"] + enthalpy_rates["S4"], abs=0.1)

    case["units"] = [u for u in case["units"] if u["id"] != "SOLVENT"]
    case["streams"] = [s for s in case["streams"] if s["id"] != "S2"]
    baseline = engine.simulate(case)
    assert baseline.converged, baseline.issues
    assert dry > baseline.document["results"]["streams"]["S3"]["mole_fractions"]["ethanol"] + 0.1
