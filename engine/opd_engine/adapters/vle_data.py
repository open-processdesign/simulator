"""Binary parameters fitted to measured vapour–liquid equilibria (T360–T364, T367).

`data/vle_parameters.py` holds them with their temperature range, deviations and articles. They come
after a value in the document and after ChemSep's tables, and before any estimate. The table has a
pair of ChemSep only where ChemSep's entry misses the measurements (see the build script); there it
takes the place of that entry.

Conventions: NRTL τ_ij = b_ij/T, or a_ij + b_ij/T for the pairs of `data/nrtl_temperature.py` (T366),
which come first; Wilson Λ_ij = exp(a_ij + b_ij/T) with a_ij = ln(V_j/V_i) at 25 °C;
UNIQUAC τ_ij = exp(b_ij/T) with the r and q of `reference._uniquac_size`; k_ij does not depend on
temperature. The parameters hold in the range of the measurements, which the reference names; the
solver warns when a separation is more than `FAR` outside it.
"""

from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

from ..data import nrtl_temperature, vle_parameters as data


# K. With b_ij alone, matched at one end of the 182 pairs of `nrtl_temperature` measured over 50 K or more, γ is off
# by 5 % at 20 K, 10 % at 40 K, 13 % at 50 K and 23 % at 75 K from there (median of the rms error; D812).
FAR = 50.0


class Measured(NamedTuple):
    b: tuple[float, float]  # b_ij, b_ji in K
    a: tuple[float, float]  # a_ij, a_ji of Wilson and NRTL
    alpha: float
    reference: str
    span: tuple[float, float]  # lowest and highest temperature of the measurements, K


@lru_cache(maxsize=1)
def _rows() -> dict[tuple[str, str, str], str]:
    return {(i, j, model): rest for line in data.ROWS.splitlines()
            for head, _, rest in [line.partition("|")] for i, j, model in [head.split()]}


@lru_cache(maxsize=1)
def _articles() -> list[str]:
    return data.ARTICLES.splitlines()


@lru_cache(maxsize=1)
def _wide() -> tuple[dict[tuple[str, str], str], list[str]]:
    rows = {(i, j): rest for line in nrtl_temperature.ROWS.splitlines() for head, _, rest in [line.partition("|")] for i, j in [head.split()]}
    return rows, nrtl_temperature.ARTICLES.splitlines()


def _reference(low: str, high: str, articles: str, dois: list[str] | None = None) -> str:
    names = [(dois or _articles())[int(k)] for k in articles.split()]
    span = f"{low} K" if low == high else f"{low}–{high} K"
    return f"NIST ThermoML, {span}, doi {', '.join(names[:2])}" + (f" + {len(names) - 2}" if len(names) > 2 else "")


def _find(model: str, cas_i: str, cas_j: str) -> tuple[list[str], str] | None:
    row = _rows().get((*sorted((cas_i, cas_j)), model))
    if row is None:
        return None
    numbers, articles = row.split("|")
    return numbers.split(), articles


@lru_cache(maxsize=4096)
def activity(model: str, cas_i: str | None, cas_j: str | None, wide: bool = True) -> Measured | None:
    """Parameters of "NRTL", "Wilson" or "UNIQUAC", or None. `wide=False` leaves out the NRTL pairs with a_ij."""
    if not cas_i or not cas_j:
        return None
    if wide and model == "NRTL" and (row := _wide()[0].get((min(cas_i, cas_j), max(cas_i, cas_j)))):
        numbers, _, articles = row.partition("|")
        first, second, alpha, a12, a21, _, low, high, *_ = numbers.split()
        turn = 1 if cas_i <= cas_j else -1
        return Measured((float(first), float(second))[::turn], (float(a12), float(a21))[::turn], float(alpha),
                        _reference(low, high, articles, _wide()[1]), (float(low), float(high)))
    found = _find(model, cas_i, cas_j)
    if found is None:
        return None
    (first, second, third, _, low, high, *_), articles = found
    turn = 1 if cas_i <= cas_j else -1
    b = (float(first), float(second))[::turn]
    a = (float(third), -float(third))[::turn] if model == "Wilson" else (0.0, 0.0)
    return Measured(b, a, float(third) if model == "NRTL" else 0.0, _reference(low, high, articles), (float(low), float(high)))


@lru_cache(maxsize=4096)
def kij(package: str, cas_i: str, cas_j: str) -> tuple[float, str] | None:
    """k_ij of "PR", "SRK", "PCSAFT" or "CPA" and its reference, or None."""
    found = _find(package, cas_i, cas_j)
    if found is None:
        return None
    (value, _, low, high, *_), articles = found
    return float(value), _reference(low, high, articles)
