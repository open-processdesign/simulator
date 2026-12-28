"""T1510: compare every screening figure with ordinary full simulations."""

import pytest

from test_sequences import case, generate, load
from opd_engine.synthesis.screening import _Thermo, _estimate, SeparationStore


@pytest.mark.parametrize("size,count", [(4, 13), (5, 40)])
def test_exact_reuse(size, count, monkeypatch):
    from opd_engine.synthesis import separation_store

    solve = separation_store._solve_shortcut_column
    calls = []

    def counted(*args):
        calls.append(1)
        return solve(*args)

    monkeypatch.setattr(separation_store, "_solve_shortcut_column", counted)
    comparison = generate(*case(size))
    fs = load(comparison.candidates[0].document)
    th = _Thermo(fs)
    store = SeparationStore(fs, comparison.problem, th)
    for candidate in comparison.candidates:
        expected = _estimate(candidate, comparison, th)
        assert _estimate(candidate, comparison, th, store) == expected
    assert len(calls) == len(store.entries) == count
    changed = comparison.candidates[0].model_copy(deep=True)
    changed.document["streams"][0]["state"]["molar_flow"]["value"] *= 2
    assert store.estimate(changed) is None
