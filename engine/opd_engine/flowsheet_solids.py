"""Inert solids carried beside a fluid stream (T159B2).

Mass and sensible-energy balances follow Felder & Rousseau, Elementary
Principles of Chemical Processes. Solids share the carrier temperature. Constant
specific heat, additive particle volume, no solid pressure enthalpy, reaction,
dissolution or particle growth. Pump hydraulics use carrier volume only.
A PSD is mixed on a mass basis at the union of sizes; between two sizes it is
linear in the logarithm of the size, as in the solids units (D561).

The isothermal, isobaric filter partitions a single-liquid carrier. Recovery
applies to every particle size and solid species. Cake liquid is specified as
a fraction of entering liquid. Dry cake is recovered solid mass, the same
balance as in solids.py. Ruth sizing needs separate cycle and resistance data.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.recycle import Edge, solve_plan
from .unit_models.particles import finer

FRACTIONS = ("solids_recovery", "cake_liquid_fraction")
CARRIERS = {"mixer", "splitter", "valve", "pump", "heater", "filter", "product"}


class SolidsError(ValueError):
    """`text` names the message shown in the app; without one it shows `detail` as it is."""

    def __init__(self, uid: str, detail: str, text: str = "calculation_failed"):
        super().__init__(detail)
        self.issue = Issue(Severity.ERROR, "calculation_failed", f"issues.{text}",
                           Target("unit", uid), {"target": uid, "detail": detail})


def _filter_issues(unit: Any, ins: dict, outs: dict) -> list[Issue]:
    issues = []

    def add(code, **params):
        issues.append(Issue(Severity.ERROR, code, f"issues.{code}", Target("unit", unit.id),
                            {"target": unit.id, **params}))

    for connected, expected in ((ins, {"in"}), (outs, {"filtrate", "cake"})):
        for port in sorted(expected - connected.keys()):
            add("unconnected_port", port=port)
        for port in sorted(connected.keys() - expected):
            add("unknown_port", port=port, type=unit.type)
    for name in sorted(unit.specs.keys() - set(FRACTIONS)):
        add("unknown_spec", spec=name)
    for name in FRACTIONS:
        q = unit.specs.get(name)
        if q is None:
            add("missing_spec", spec=name)
        elif q.unit != "1":
            add("non_si_unit", spec=name, unit=q.unit, expected="1")
        elif not math.isfinite(q.value) or not 0 <= q.value <= 1:
            add("out_of_range", spec=name, min=0, max=1)
    return issues


def _mix(parts: list[dict]) -> dict:
    if len(parts) == 1:
        return parts[0]
    grouped: dict[str, list[dict]] = {}
    for part in parts:
        for cid, solid in part.items():
            grouped.setdefault(cid, []).append(solid)
    mixed = {}
    for cid, solids in grouped.items():
        if len(solids) == 1:
            mixed[cid] = solids[0]
            continue
        mass = math.fsum(s["mass_flow"] for s in solids)
        fractions = [s["mass_flow"] / mass for s in solids]
        entry = {"mass_flow": mass}
        if all("specific_heat" in s for s in solids):
            entry["specific_heat"] = math.fsum(x * s["specific_heat"] for x, s in zip(fractions, solids))
        if all("density" in s for s in solids):
            entry["density"] = 1 / math.fsum(x / s["density"] for x, s in zip(fractions, solids))
        if all("psd" in s for s in solids):
            sizes = sorted({p["size"] for s in solids for p in s["psd"]})
            entry["psd"] = [
                {"size": size, "passing": min(1.0, math.fsum(x * finer(s, size) for x, s in zip(fractions, solids)))}
                for size in sizes
            ]
            entry["psd"][-1]["passing"] = 1.0
        mixed[cid] = entry
    return mixed


def _fractions(unit, ports):
    uid = unit.id
    if unit.type == "splitter":
        if any(name.startswith(("molar_flow_", "mass_flow_")) for name in unit.specs):
            raise SolidsError(uid, "Specified splitter outlet flows require a feed without carried solids.")
        fractions = {p: unit.specs[f"split_{p}"].value for p in ports if f"split_{p}" in unit.specs}
        rest = next(p for p in ports if p not in fractions)
        fractions[rest] = max(0.0, 1.0 - sum(fractions.values()))
    elif unit.type == "filter":
        recovery = unit.specs["solids_recovery"].value
        fractions = {"cake": recovery, "filtrate": 1.0 - recovery}
    else:
        fractions = {"out": 1.0}
    if any(not 0 <= f <= 1 for f in fractions.values()) or abs(sum(fractions.values()) - 1) > 1e-12:
        raise SolidsError(uid, "The split fractions do not conserve solid mass.")
    return fractions


def _loop(block, fs, ins, outs, flows, custom):
    """Solve X = A X + B per entering stream, preserving its property contribution."""
    import numpy as np

    ids = {uid: i for i, uid in enumerate(block.units)}
    feeds = [sid for uid in ids for sid in ins.get(uid, {}).values() if sid in flows]
    matrix = np.eye(len(ids))
    rhs = np.zeros((len(ids), len(feeds)))
    paths = []
    for uid, i in ids.items():
        unit = fs.unit(uid)
        if uid in custom or unit.type not in CARRIERS:
            raise SolidsError(uid, "A recycle receiving solids contains an unsupported unit.",
                              "solids_unit")
        for sid in ins.get(uid, {}).values():
            if sid in flows:
                rhs[i, feeds.index(sid)] = 1
        ports = outs[uid]
        for port, fraction in _fractions(unit, ports).items():
            sid = ports[port]
            dest = fs.stream(sid).to.unit
            if dest in ids:
                matrix[ids[dest], i] -= fraction
            paths.append((sid, i, fraction))

    failure = SolidsError(block.units[0], "A recycle receiving solids needs a finite purge.",
                          "solids_recycle")
    try:
        if np.linalg.cond(matrix) > 1e12:
            raise failure
        factors = np.linalg.solve(matrix, rhs)
        if (not np.isfinite(factors).all() or factors.min() < -1e-12
                or not np.allclose(matrix @ factors, rhs, atol=1e-10, rtol=1e-10)):
            raise failure
        for sid, i, fraction in paths:
            parts = []
            for feed, factor in zip(feeds, factors[i]):
                scale = float(factor) * fraction
                if scale > 0:
                    parts.append({cid: {**solid, "mass_flow": solid["mass_flow"] * scale}
                                  for cid, solid in flows[feed].items()})
            if parts:
                mixed = _mix(parts)
                if not all(math.isfinite(s["mass_flow"]) and s["mass_flow"] > 0 for s in mixed.values()):
                    raise failure
                flows[sid] = mixed
    except (np.linalg.LinAlgError, ArithmeticError) as exc:
        raise failure from exc


def feeds(fs: Any) -> dict:
    """The solids that the feeds bring in, by stream."""
    flows = {
        s.id: {cid: solid.model_dump(exclude_none=True) for cid, solid in s.state.solids.items()
               if solid.mass_flow > 0}
        for s in fs.streams if s.state and s.state.solids and fs.unit(s.from_.unit).type == "feed"
    }
    return {sid: part for sid, part in flows.items() if part}


def carry(unit: Any, incoming: list[dict], ports: dict[str, str], custom: bool = False) -> dict[str, dict]:
    """Solids leaving through each port of a unit that only mixes and splits them."""
    if custom:
        raise SolidsError(unit.id, "This custom unit cannot carry solids.", "solids_unit")
    if unit.type not in CARRIERS:
        raise SolidsError(unit.id, "This unit cannot carry solids.", "solids_unit")
    if unit.type == "product":
        return {}
    try:
        mixed, out = _mix(incoming), {}
        for port, fraction in _fractions(unit, ports).items():
            part = {cid: {**s, "mass_flow": s["mass_flow"] * fraction} for cid, s in mixed.items()
                    if s["mass_flow"] * fraction > 0}
            if part:
                out[port] = part
        return out
    except (ArithmeticError, KeyError, StopIteration) as exc:
        raise SolidsError(unit.id, "Could not calculate finite solid flows and properties.") from exc


def _route(fs: Any, ins: dict, outs: dict, custom: frozenset[str] = frozenset(),
           *, boundary: dict | None = None, blocks=None) -> dict:
    """Calculate solid mass flows before either fluid solver runs."""
    flows = feeds(fs) if boundary is None else dict(boundary)
    if not flows:
        return {}
    if blocks is None:
        edges = [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
        blocks = solve_plan([u.id for u in fs.units], edges)
    for block in blocks:
        if block.is_loop and any(sid in flows for uid in block.units for sid in ins.get(uid, {}).values()):
            _loop(block, fs, ins, outs, flows, custom)
            continue
        for uid in block.units:
            incoming = [flows[sid] for sid in ins.get(uid, {}).values() if sid in flows]
            if uid in custom and (incoming or any(sid in flows for sid in outs.get(uid, {}).values())):
                raise SolidsError(uid, "This custom unit cannot carry solids.", "solids_unit")
            if not incoming:
                continue
            ports = outs.get(uid, {})
            for port, part in carry(fs.unit(uid), incoming, ports).items():
                flows[ports[port]] = part
    return flows


def _heat_capacity(part: dict, uid: str) -> float:
    if any("specific_heat" not in s for s in part.values()):
        raise SolidsError(uid, "Positive solid flows need specific heat for a temperature change.",
                          "solids_specific_heat")
    try:
        rate = math.fsum(s["mass_flow"] * s["specific_heat"] for s in part.values())
    except OverflowError:
        rate = math.inf
    if not math.isfinite(rate):
        raise SolidsError(uid, "Solid heat-capacity flow is outside the finite numeric range.")
    return rate


def _sensible_change(part: dict, uid: str, delta_t: float) -> float:
    change = _heat_capacity(part, uid) * delta_t if delta_t else 0.0
    if not math.isfinite(change):
        raise SolidsError(uid, "Solid sensible heat is outside the finite numeric range.")
    return change
