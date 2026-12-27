"""Finders for recycles, balances and data (T1429, D912). The diagnosis is that of `diagnostics.py`, the parameters are those of `evidence/origins.py`."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from .find import Candidate, Plant, finder, spec


def loop_of(doc: Mapping[str, Any]) -> dict[str, int]:
    """The number of the loop of every unit that lies in one."""
    from ..adapters.recycle import _strongly_connected

    units = [u["id"] for u in doc["units"]]
    after: dict[str, list[str]] = {u: [] for u in units}
    for s in doc["streams"]:
        after[s["from"]["unit"]].append(s["to"]["unit"])
    return {u: k for k, members in enumerate(_strongly_connected(units, after)) if len(members) > 1 for u in members}


def _inside(plant: Plant, loop: Mapping[str, int]) -> list[dict[str, Any]]:
    return [s for s in plant.doc["streams"] if s["from"]["unit"] in loop and loop[s["from"]["unit"]] == loop.get(s["to"]["unit"])]


@finder("slow_recycle")
def _slow_recycle(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    from ..diagnostics import diagnose

    if not loop_of(plant.doc):
        return
    for loop in diagnose(plant.doc, {})["loops"]:  # type: ignore[arg-type]
        if loop["converged"]:
            yield {"units": sorted(loop["units"]), "values": {"passes": (loop["passes"], "1")}, "change": [{"op": "start"}], "estimate": {}}


@finder("build_up")
def _build_up(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    loop, balance = loop_of(plant.doc), (plant.doc["results"].get("balance") or {}).get("components") or {}
    streams = _inside(plant, loop)
    if not streams:
        return
    results, names = plant.doc["results"]["streams"], {c["id"]: c.get("name", c["id"]) for c in plant.doc["components"]}
    purges = []
    for u in plant.of_type("splitter"):
        out = [s for s in plant.doc["streams"] if s["from"]["unit"] == u["id"]]
        leaves = [s for s in out if loop.get(s["to"]["unit"]) != loop.get(u["id"], -1)]
        if u["id"] in loop and len(out) == 2 and len(leaves) == 1:
            given = next(k for k in u["specs"] if k.startswith("split_"))
            share = u["specs"][given]["value"]
            purge = share if given == f"split_{leaves[0]['from']['port']}" else 1 - share
            purges.append((u["id"], given, purge, share))
    for cid, row in balance.items():
        leaving, generated = row["out"]["value"], row["generated"]["value"]
        if leaving <= 0 or generated < -1e-6 * leaving:  # what reacts away in the loop has its way out there
            continue
        flow, fraction = max(((plant.stream(s["id"], "molar_flow") or 0.0) * results[s["id"]]["mole_fractions"].get(cid, 0.0), results[s["id"]]["mole_fractions"].get(cid, 0.0)) for s in streams)
        for unit, given, purge, share in purges:
            wider = min(purge * limits["wider"], 0.9)
            yield {"units": [unit], "about": names.get(cid, cid), "values": {"turns": (flow / leaving, "1"), "fraction": (fraction, "1"), "purge": (purge, "1"), "proposed_purge": (wider, "1")},
                   "change": [spec(unit, given, wider if math.isclose(purge, share) else 1 - wider)], "estimate": {}}


@finder("open_balance")
def _open_balance(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for unit, row in ((plant.doc["results"].get("balance") or {}).get("units") or {}).items():
        errors = [abs((row.get(k) or {}).get("value") or 0.0) for k in ("mass_error", "energy_error")]
        yield {"units": [unit], "values": {"share_of_limit": (max(errors[0] / limits["mass"], errors[1] / limits["energy"]), "1"), "mass_error": (errors[0], "1"), "energy_error": (errors[1], "1")},
               "change": [{"op": "tighter"}], "estimate": {}}


@finder("uncertain_pair")
def _uncertain_pair(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    from ..evidence.origins import origins

    # The parameters describe how the two meet in a liquid; in a gas at the usual pressures they hardly count.
    states = [s for s in plant.doc["results"]["streams"].values() if s.get("mole_fractions") and (s.get("vapor_fraction") or {}).get("value", 1.0) < 1e-6]
    for line in origins(plant.doc):
        if line["kind"] != "pair" or line["enters"] != "balance" or line["units"] or not (line["origin"] in ("estimate", "missing") or line["beyond"]):
            continue
        if line["origin"] not in ("estimate", "missing") and sum(line["beyond"].values()) < limits["far"]:
            continue
        i, j = line["components"]
        name, value = next(((n, v) for n, v in line["values"] if n == "kij" or n.endswith("_b")), (None, None))
        if name is None:
            continue
        now = value or 0.0
        other = now + limits["kij_step"] if name == "kij" else now * (1 + limits["energy_share"]) if now else limits["energy_step"]
        yield {"units": [], "about": "–".join(line["names"]),
               "values": {"together": (max((min(s["mole_fractions"].get(i, 0.0), s["mole_fractions"].get(j, 0.0)) for s in states), default=0.0), "1"),
                          "beyond": (sum((line["beyond"] or {}).values()), "K"), "value": (now, "1"), "tried_value": (other, "1")},
               "change": [{"op": "pair", "i": i, "j": j, "name": name, "value": other}], "estimate": {}}
