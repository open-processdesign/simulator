"""The theory manual covers every property method and unit, with the same equations in both languages (T1021)."""

import re
from pathlib import Path
from typing import get_args

import pytest

from opd_engine.models import ThermoPackage, UnitType

DOCS = Path(__file__).resolve().parents[2] / "docs"


def _text(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("suffix", ["md", "tr.md"])
@pytest.mark.parametrize("part, names", [("PHASE_EQUILIBRIUM", get_args(ThermoPackage)), ("UNITS", get_args(UnitType))])
def test_nothing_is_missing(part, names, suffix):
    text = _text(f"THEORY_{part}.{suffix}")
    assert not [n for n in names if f"`{n}`" not in text]


@pytest.mark.parametrize("part", ["THEORY_PHASE_EQUILIBRIUM", "THEORY_UNITS"])
def test_both_languages_have_the_same_equations(part):
    english, turkish = (re.findall(r"^\$\$.*\$\$$", re.sub(r"\\text\{.*?\}", "", _text(f"{part}.{s}")), re.M) for s in ("md", "tr.md"))
    assert english and english == turkish
