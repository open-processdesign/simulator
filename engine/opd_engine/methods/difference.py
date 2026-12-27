"""The unit at which two property methods part (T1419, D938).

    difference(solved, {"thermo": thermo of the other method}) -> {"ok", "issues", "thresholds", "units": [...], "first", "failed"}

`solved` is a flowsheet with the results of its own method. Every unit is solved once more with the other method, alone, and with
the inlets of `solved`. So a difference that comes in with a stream is not counted for the units that it passes, and each unit shows
only what the method changes in it. `first` is the first unit in the order of the calculation that differs; behind it the whole
flowsheets run apart, also in units that agree here. In a recycle the order starts where the loop is cut (`loop`).

Per unit `{"unit", "type", "status", "why", "loop", "flow", "temperature", "vapor_fraction", "heat", "kept_phase"}`:

- `flow`: largest difference of a component in an outlet, as a share of all that enters the unit;
- `temperature`, `vapor_fraction`: largest difference in an outlet, with the stream;
- `heat`: the duty or power that differs most, `{"name", "first", "second"}`. Each is a difference of enthalpies inside one
  method, so that the zero points of the methods, which can lie far apart, do not count;
- `kept_phase`: inlets that are one phase in `solved` and would boil or condense a little with the other method at the same
  temperature. They keep their phase and pressure, and their temperature follows (`shift`), else a boiling liquid would enter a
  pump as a mixture. The shift is taken off the difference of the outlet temperatures.

`status` is `same`, `differs` with the quantities in `why`, `failed` with the engine's `issue`, or `not_compared` (solids, units
with a method of their own). The thresholds are conventions, stated in `THRESHOLDS`, not limits of accuracy.
"""

from __future__ import annotations

import math
from typing import Any

from ..adapter import Severity
from ..adapters.balance import METHOD_CHANGE
from ..adapters.equilibrium import EquilibriumError
from ..adapters.recycle import Edge, solve_plan, with_start
from ..adapters.reference import _InputError, _State, _Thermo, _connections, _empty, _error, _scaled, _ZERO_FLOW, calculate_unit
from ..diagrams import _issue
from ..models import Flowsheet, load

#: Share of what enters; K; mole fraction; share of the larger duty; J per mole that enters, below which a duty does not count.
THRESHOLDS = {"flow": 0.01, "temperature": 1.0, "vapor_fraction": 0.01, "heat": 0.02, "heat_floor": 100.0}
_PHASE = 1e-6


def _read(row: dict[str, Any], ids: list[str]) -> _State:
    """A stream of the results, without enthalpy."""
    T, P, F = (row[name]["value"] for name in ("temperature", "pressure", "molar_flow"))
    fractions = row.get("mole_fractions")
    if F <= _ZERO_FLOW or not fractions:
        return _empty(T, P)
    return _State(T, P, F, [fractions.get(i, 0.0) for i in ids], None, (row.get("vapor_fraction") or {}).get("value", 0.0))


def _entering(st: _State, th: _Thermo) -> tuple[_State, float | None]:
    """The stream as the other method sees it, and the shift of its temperature if it had to keep its phase."""
    if st.zs is None or st.F <= _ZERO_FLOW:
        return st, None
    vapour = min(1.0, max(0.0, st.VF or 0.0))
    one_phase = vapour < _PHASE or vapour > 1 - _PHASE
    if sum(z > 0 for z in st.zs) == 1 and not one_phase:  # T and P do not fix a boiling pure stream
        found = _scaled(th.flash(st.zs, P=st.P, VF=vapour), st.F)
        return found, found.T - st.T
    found = _scaled(th.flash(st.zs, T=st.T, P=st.P), st.F)
    if one_phase and _PHASE < found.VF < 1 - _PHASE:
        found = _scaled(th.flash(st.zs, P=st.P, VF=round(vapour)), st.F)
        return found, found.T - st.T
    return found, None


def _heats(results: dict[str, Any]) -> dict[str, float]:
    return {name: q["value"] for name, q in results.items()
            if name != METHOD_CHANGE and isinstance(q, dict) and q.get("unit") == "W" and isinstance(q.get("value"), (int, float))}


def _compare(row: dict[str, Any], entering: float, before: dict[str, _State], after: dict[str, _State], heats: tuple[dict[str, float], dict[str, float]],
             shift: float) -> None:
    """Fills the differences of a unit; `before` and `after` hold its outlets by port."""
    flow, temperature, vapour = 0.0, (0.0, None), (0.0, None)
    for port, old in before.items():
        new = after.get(port) or _empty(old.T, old.P)
        n = len(old.zs or new.zs or [])
        for k in range(n):
            flow = max(flow, abs((old.zs[k] * old.F if old.zs else 0.0) - (new.zs[k] * new.F if new.zs else 0.0)))
        if old.zs and new.zs and min(old.F, new.F) > THRESHOLDS["flow"] * entering:  # a trace of a stream says nothing
            temperature = max(temperature, (max(0.0, abs(new.T - old.T) - shift), port), key=lambda pair: pair[0])
            vapour = max(vapour, (abs((new.VF or 0.0) - (old.VF or 0.0)), port), key=lambda pair: pair[0])
    row["flow"] = flow / entering if entering else 0.0
    row["temperature"] = {"value": temperature[0], "port": temperature[1]}
    row["vapor_fraction"] = {"value": vapour[0], "port": vapour[1]}
    shared = [name for name in heats[0] if name in heats[1]]
    heat = max(shared, key=lambda name: abs(heats[0][name] - heats[1][name]), default=None)
    row["heat"] = {"name": heat, "first": heats[0][heat], "second": heats[1][heat]} if heat else None
    if row["flow"] > THRESHOLDS["flow"]:
        row["why"].append("flow")
    row["why"] += [name for name in ("temperature", "vapor_fraction") if row[name]["value"] > THRESHOLDS[name]]
    if heat:
        a, b = heats[0][heat], heats[1][heat]
        if abs(a - b) > max(THRESHOLDS["heat"] * max(abs(a), abs(b)), THRESHOLDS["heat_floor"] * entering):
            row["why"].append("heat")
    row["status"] = "differs" if row["why"] else "same"


def difference(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    nothing: dict[str, Any] = {"ok": False, "thresholds": THRESHOLDS, "units": [], "first": None, "failed": []}

    def refuse(code: str, **params: Any) -> dict[str, Any]:
        return {**nothing, "issues": [_issue(Severity.ERROR, code, **params)]}

    results = solved.get("results") or {}
    streams = results.get("streams") or {}
    if not streams or not results.get("converged", True):
        return refuse("invalid_option", target="results", option="results")
    if not isinstance(request.get("thermo"), dict):
        return refuse("invalid_option", target="thermo", option="thermo")
    try:
        fs: Flowsheet = load({**{k: v for k, v in solved.items() if k not in ("results", "study")}, "thermo": request["thermo"]})
        if "PITZER" in (fs.thermo.package, (solved.get("thermo") or {}).get("package")):
            return refuse("invalid_option", target="PITZER", option="thermo")
        th = _Thermo(fs)
    except (ValueError, TypeError, KeyError) as exc:
        return refuse("unknown_component_data", detail=str(exc)[:200])
    ins, outs = _connections(fs)
    if any(s.id not in streams for s in fs.streams):
        return refuse("invalid_option", target="results", option="results")
    edges = [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
    rows = []
    for block in solve_plan([u.id for u in fs.units], edges, with_start(fs.streams)):
        for uid in block.units:
            u = fs.unit(uid)
            assert u is not None
            if u.type == "product":
                continue
            row: dict[str, Any] = {"unit": uid, "type": u.type, "status": "not_compared", "why": [], "loop": block.is_loop, "kept_phase": []}
            rows.append(row)
            around = [*ins.get(uid, {}).values(), *outs.get(uid, {}).values()]
            if u.thermo or any(streams[sid].get("solids") for sid in around):
                continue
            before = {port: _read(streams[sid], th.ids) for port, sid in outs.get(uid, {}).items()}
            try:
                inlets, shift = {}, 0.0
                for port, sid in ins.get(uid, {}).items():
                    inlets[port], moved = _entering(_read(streams[sid], th.ids), th)
                    if moved is not None:
                        row["kept_phase"].append({"stream": sid, "shift": moved})
                        shift = max(shift, abs(moved))
                after, found, _ = calculate_unit(u, inlets, outs.get(uid, {}), fs, th, None, None, {}, False, {})
            except (_InputError, EquilibriumError) as exc:
                issue = exc.issue if isinstance(exc, _InputError) else _error(exc.code, "unit", uid, target=uid, **exc.params)
                row |= {"status": "failed", "issue": issue}
                continue
            except Exception as exc:  # noqa: BLE001 — as in the solver: thermo did not converge or rejected the input
                row |= {"status": "failed", "issue": _error("calculation_failed", "unit", uid, target=uid, detail=f"{type(exc).__name__}: {exc}")}
                continue
            entering = math.fsum(st.F for st in (inlets or before).values())
            _compare(row, entering, before, after, (_heats((results.get("units") or {}).get(uid) or {}), _heats(found)), shift)
            for name in ("temperature", "vapor_fraction"):
                port = row[name].pop("port")
                row[name]["stream"] = outs[uid][port] if port else None
    first = next((row["unit"] for row in rows if row["status"] in ("differs", "failed")), None)
    return {"ok": True, "issues": [], "thresholds": THRESHOLDS, "units": rows, "first": first,
            "failed": [row["unit"] for row in rows if row["status"] == "failed"]}

