"""Large flowsheets with coupled recycles (T518, T535, T1024) against balances that are solved without the engine.

The plants come from `engine/scripts/large_flowsheets.py`, which also prints the times for 50, 100 and 200 units;
the numbers are in `docs/VALIDATION.md`.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

pytest.importorskip("thermo")

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))

from large_flowsheets import error, exact, loops, plant  # noqa: E402
from opd_engine.adapters.recycle import PATIENCE, Accelerator, falling  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter, _flash_near, _Thermo  # noqa: E402
from opd_engine.models import load  # noqa: E402
from opd_engine.simultaneous import simultaneous  # noqa: E402


def solve(doc, method="wegstein", **options):
    result = ReferenceAdapter(recycle_method=method, **options).simulate(doc)
    assert result.converged, [i for i in result.issues if i.severity.value == "error"]
    return result, next(i.params for i in result.issues if i.code == "recycle_converged")


def codes(result):
    return [i.code for i in result.issues if i.severity.value == "error"]


@pytest.mark.parametrize("sections, units, limit", [(5, 48, 25), (10, 98, 35), (20, 198, 45)])
def test_plants_of_50_100_and_200_units(sections, units, limit):
    """The limit on the passes is what keeps the time down: a pass solves every unit once."""
    doc = plant(sections)
    assert len(doc["units"]) == units
    result, loop = solve(doc)
    assert error(result.document, exact(sections)) < 1e-6
    assert loop["passes"] <= limit
    overall = result.document["results"]["balance"]["overall"]
    assert abs(overall["mass_error"]["value"]) < 1e-6 and abs(overall["energy_error"]["value"]) < 1e-5


@pytest.mark.parametrize("method", ["wegstein", "broyden", "direct"])
@pytest.mark.parametrize("shares", [{"inner": 0.75, "back": 0.2}, {"inner": 0.3, "back": 0.65, "onward": 0.9}])
def test_strong_recycles_end_at_the_exact_flows(method, shares):
    result, _ = solve(plant(4, **shares), method)
    assert error(result.document, exact(4, **shares)) < 1e-6


def test_an_extrapolated_stream_that_cannot_exist_is_not_the_end():
    """Wegstein extrapolates flows and enthalpy on their own. In this plant one pair had no temperature, and the
    run stopped with "enthalpy below the temperature range" although nothing was wrong with the flowsheet."""
    shares = {"inner": 0.75, "back": 0.2}
    doc = plant(6, single_mixer=True, **shares)
    result, loop = solve(doc)
    assert len(loop["streams"]) == 11
    assert error(result.document, exact(6, **shares)) < 1e-6


def test_the_way_the_streams_are_cut_and_the_order_of_the_units_do_not_matter():
    known = exact(4)
    for doc in (plant(4, single_mixer=True), plant(4)):
        turned = copy.deepcopy(doc)
        turned["units"].reverse()
        turned["streams"].reverse()
        for d in (doc, turned):
            assert error(solve(d)[0].document, known) < 1e-6


def test_the_simultaneous_solver_finds_the_exact_flows():
    r = simultaneous(plant(3, inner=0.75))
    assert r["ok"] and r["values"]["iterations"]["value"] <= 3
    assert error(r["document"], exact(3, inner=0.75)) < 1e-9


def test_coupled_loops_with_flashes_and_compressors():
    """Two hydrodealkylation loops that feed each other: no exact answer, but one answer and closed balances."""
    found = [solve(loops(2), "wegstein")[0].document, solve(loops(2), "broyden")[0].document, simultaneous(loops(2))["document"]]
    first = found[0]["results"]
    assert abs(first["balance"]["overall"]["mass_error"]["value"]) < 1e-6
    for other in found[1:]:
        for sid, state in first["streams"].items():
            assert other["results"]["streams"][sid]["molar_flow"]["value"] == pytest.approx(state["molar_flow"]["value"], rel=1e-5)
            assert other["results"]["streams"][sid]["temperature"]["value"] == pytest.approx(state["temperature"]["value"], rel=1e-6)
    # Atoms, from the feeds alone: carbon rings leave as benzene or toluene.
    rings = sum(first["streams"][s]["molar_flow"]["value"] * sum(first["streams"][s]["mole_fractions"].get(c, 0.0) for c in ("benzene", "toluene"))
                for s in ("liquid0", "liquid1", "vent"))
    assert rings == pytest.approx(70.0, rel=1e-6)


@pytest.mark.parametrize("method", ["wegstein", "broyden", "direct"])
def test_a_loop_that_loses_pressure_is_named(method):
    """Without a compressor on the way back each round costs 1 bar. Before, only the reactor that got less than
    no pressure in the end was reported."""
    result = ReferenceAdapter(recycle_method=method).simulate(loops(2, booster=False))
    assert not result.converged and codes(result) == ["recycle_pressure_falls"]
    assert result.issues[-1].target.id == "gases0"


def test_falling_pressure_needs_a_constant_loss():
    assert falling([{"S": 1e5}] * 4) == "S"
    assert falling([{"S": 1e5}] * 3) is None  # too few passes to say so
    assert falling([{"S": 1e5 * 0.9**k} for k in range(20)]) is None  # comes to rest
    assert falling([{"S": 0.0, "T": -1e5}] * 9) is None
    assert falling([]) is None


def test_wegstein_hands_a_loop_that_stays_open_to_broyden():
    """Two variables that feed each other: x = 0.95 y + 1, y = 0.95 x + 1, so x = y = 20."""
    def passes(patience):
        acc, x = Accelerator("wegstein", patience=patience), [0.0, 5.0]
        for k in range(400):
            g = [0.95 * x[1] + 1, 0.95 * x[0] + 1]
            if max(abs(a - b) for a, b in zip(x, g)) < 1e-9:
                assert x == pytest.approx([20, 20], abs=1e-6)
                return k
            x = acc.next(x, g)
        return 400
    assert passes(PATIENCE) <= PATIENCE + 8 < passes(10_000)


def test_flash_from_a_near_temperature_is_the_general_flash():
    th = _Thermo(load(loops(1)))
    for zs, T, vf in (([0.2, 0.4, 0.2, 0.2], 380.0, None), ([0.0, 0.7, 0.05, 0.25], 700.0, 1.0), ([0.8, 0.0, 0.2, 0.0], 300.0, 0.0)):
        known = th.flash(zs, T=T, P=2.5e6)
        assert vf is None and 0 < known.VF < 1 or known.VF == vf
        near = _flash_near(th, zs, 2.5e6, known.H, T + 4.0)
        assert near is not None
        assert near.T == pytest.approx(T, abs=1e-5) and near.VF == pytest.approx(known.VF, abs=1e-6)
    assert _flash_near(th, [1.0, 0.0, 0.0, 0.0], 2.5e6, 0.0, 300.0) is None  # a pure stream may stand at its boiling point
    assert _flash_near(th, [0.2, 0.4, 0.2, 0.2], 2.5e6, 1e9, 300.0) is None  # out of reach: left to the general flash
