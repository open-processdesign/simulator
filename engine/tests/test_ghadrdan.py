"""Focused check of the D978 replay and its recorded gaps."""

from pathlib import Path

import pytest


def test_ghadrdan_shortcut(monkeypatch):
    pytest.importorskip("thermo")
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from validation.t1511.ghadrdan import allowance, minimum_boilup, printed_values, ranking, replay

    # Equimolar binary, alpha=2, saturated liquid: theta=4/3 and V_min=1.35 mol/s.
    assert minimum_boilup([2, 1], 0, 1, [0.5, 0.5], [0.475, 0.025]) == pytest.approx(1.35)

    printed = printed_values()
    assert printed["Direct"] == ("1.2109", "0.6984", "0.6133", "2.5227")
    replayed = replay()
    misses = {
        name: [i for i, (ref, actual) in enumerate(zip(values, replayed[name]), start=1)
               if abs(float(ref) - actual) > allowance(float(ref))]
        for name, values in printed.items()
    }
    assert misses == {
        "Direct": [1, 2, 3, 4],
        "Indirect": [],
        "Direct-indirect": [1, 2, 3, 4],
        "Indirect-direct": [2, 3],
        "Prefractionator": [2],
    }
    source_totals = {name: float(values[-1]) for name, values in printed.items()}
    replay_totals = {name: values[-1] for name, values in replayed.items()}
    bands = {name: allowance(total) for name, total in source_totals.items()}
    _, source_winners, source_pairs = ranking(source_totals, bands)
    _, replay_winners, replay_pairs = ranking(replay_totals, bands)
    assert set(source_winners) - set(replay_winners) == {"Indirect-direct"}
    assert set(replay_winners) - set(source_winners) == {"Direct-indirect"}
    assert source_pairs - replay_pairs == {
        ("Direct", "Direct-indirect"),
        ("Prefractionator", "Direct-indirect"),
        ("Indirect-direct", "Indirect"),
    }
