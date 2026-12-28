"""D971 distinguishes source agreement from numerical conservation."""

from pathlib import Path

import pytest

pytest.importorskip("thermo")

REPLAY = Path(__file__).resolve().parents[2] / "validation" / "templates"


def test_rossetti_flash_and_bed_diagnostics(monkeypatch):
    monkeypatch.syspath_prepend(str(REPLAY))
    from rossetti import beds, flash, table4

    table = table4()
    checks, balance, parameters = flash(table)
    assert sum(independent for _, _, _, _, independent in checks) == 6
    assert {name for name, reference, value, limit, _ in checks if abs(value - reference) > limit} == {
        "Liquid N2, kg/h", "Liquid CH4, kg/h",
    }
    assert all(abs(residual) <= limit for residual, limit in balance.values())
    assert len(parameters) == 10
    assert all(row["source"] != "missing" for row in parameters)
    diagnostics = list(beds(table))
    assert [number for number, *_ in diagnostics] == list(range(1, 7))
    assert all(0 < reference < equilibrium and vapour_fraction == pytest.approx(1)
               for _, reference, equilibrium, vapour_fraction in diagnostics)
