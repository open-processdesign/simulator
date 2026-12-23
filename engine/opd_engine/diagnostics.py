"""Why a flowsheet does not solve: degrees of freedom and the recycle iteration (T291, T296).

**Degrees of freedom.** For every unit: inputs still missing minus inputs given too often. The
count comes from the checks the solver itself runs, so it cannot disagree with the solver. A
missing and a surplus input in one unit do not cancel out: the unit is reported as inconsistent.

**Recycle iteration.** Every pass of every loop is recorded: the largest relative change of the
tear streams and the stream and quantity it belongs to. From the last passes follow

- the rate: geometric mean of the residual ratios of the last (at most) five steps,
- the passes still needed at that rate, ln(tolerance / residual) / ln(rate),
- components that build up: the flow in a tear stream grew in each of the last five steps, and the
  last step is not smaller than 90 % of the first, nor than 10 % of the fastest component's. A component without a way out of the loop grows
  by its feed rate in every pass; one that settles grows by less each time.

The last passes use Wegstein acceleration, which can hide a build-up, so that check looks at what
the units return and is reported only if the loop did not converge.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.recycle import METHODS as RECYCLE_METHODS
from .adapters.reference import ReferenceAdapter, changes

_STEPS = 5  # last steps that the rate and the build-up are taken from
_FEED = ("temperature", "vapor_fraction", "pressure", "molar_flow", "mole_fractions")


def _error(code: str, **params: Any) -> Issue:
    return Issue(Severity.ERROR, code, f"issues.{code}", Target("thermo"), params)


def degrees_of_freedom(doc: dict[str, Any], issues: list[Issue]) -> list[dict[str, Any]]:
    """One row per unit, in document order. `degrees` > 0: inputs missing, < 0: too many."""
    source = {s["id"]: s["from"]["unit"] for s in doc["streams"]}
    rows: dict[str, dict[str, Any]] = {}
    feeds = {u["id"]: u for u in doc["units"] if u["type"] == "feed"}
    for u in doc["units"]:
        rows[u["id"]] = {"id": u["id"], "type": u["type"], "given": sorted(u.get("specs") or {}),
                         "missing": [], "surplus": [], "open_ports": [], "other": 0}
    for s in doc["streams"]:
        if source[s["id"]] in feeds:
            state = s.get("state") or {}
            rows[source[s["id"]]]["given"] = [name for name in _FEED if state.get(name)]
    for issue in issues:
        if issue.severity is not Severity.ERROR or issue.target is None:
            continue
        uid = source.get(issue.target.id or "") if issue.target.kind == "stream" else issue.target.id
        row = rows.get(uid or "")
        if row is None:
            continue
        p = issue.params
        if issue.code == "missing_spec":
            row["missing"].append(p["spec"])
        elif issue.code == "conflicting_specs":
            row["surplus"].append(" / ".join(p["specs"]))
            row["other"] += len(p["specs"]) - 2  # one of them is needed, the text counts as one
        elif issue.code == "unknown_spec":
            row["surplus"].append(p["spec"])
        elif issue.code == "split_needs_one_open_outlet":
            outlets = [s["from"]["port"] for s in doc["streams"] if s["from"]["unit"] == uid]
            free = [f"split_{port}" for port in outlets if f"split_{port}" not in row["given"]]
            if free:
                row["missing"] += free[:-1]
            else:
                row["surplus"].append(" / ".join(f"split_{port}" for port in outlets))
        elif issue.code == "unconnected_port":
            row["open_ports"].append(p["port"])
    for row in rows.values():
        extra = row.pop("other")
        row["degrees"] = len(row["missing"]) - len(row["surplus"]) - extra
        row["status"] = ("inconsistent" if row["missing"] and row["surplus"] else "under" if row["missing"]
                         else "over" if row["surplus"] else "open" if row["open_ports"] else "ok")
    return list(rows.values())


def _rate(residuals: list[float]) -> float | None:
    last = residuals[-_STEPS - 1:]
    if len(last) < 3 or min(last) <= 0:
        return None
    return (last[-1] / last[0]) ** (1 / (len(last) - 1))


def _growing(flows: list[dict[str, float]]) -> list[str]:
    if len(flows) <= _STEPS:
        return []
    last = flows[-_STEPS - 1:]
    fastest = max(last[-1][cid] - last[-2][cid] for cid in last[0])
    found = []
    for cid in last[0]:
        steps = [b[cid] - a[cid] for a, b in zip(last, last[1:])]
        if (min(steps) > 1e-6 * sum(last[-1].values()) and steps[-1] >= 0.9 * steps[0]
                and steps[-1] >= 0.1 * fastest):
            found.append(cid)
    return found


def _advice(loop: dict[str, Any]) -> str:
    if loop["converged"]:
        return "none" if loop["passes"] <= 30 else "slow_converged"
    if loop["growing"]:
        return "build_up"
    rate = loop["rate"]
    if rate is None:
        return "too_few"
    if rate > 1.02:
        return "diverging"
    return "stalled" if rate > 0.98 else "more_passes"


def diagnose(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `units`, `loops`, `converged`, `failed_unit` and `issues`.

    `request` may set `method` ("wegstein", "direct", "broyden" or "newton"), `max_iterations` (1 to 500) and
    `tolerance` (1e-12 to 1e-2). Set/Adjust studies are left out: they solve the flowsheet many
    times, and the question here is whether it solves at all."""
    method = request.get("method", "wegstein")
    limit, tolerance = request.get("max_iterations", 200), request.get("tolerance", 1e-8)
    empty: dict[str, Any] = {"ok": False, "units": [], "loops": [], "converged": False, "failed_unit": None}
    if method not in RECYCLE_METHODS:
        return {**empty, "issues": [_error("invalid_option", target="diagnostics", option="method")]}
    for name, value, low, high in (("max_iterations", limit, 1, 500), ("tolerance", tolerance, 1e-12, 1e-2)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high \
                or (name == "max_iterations" and value != int(value)):
            return {**empty, "issues": [_error("out_of_range", target="diagnostics", spec=name, min=low, max=high)]}

    base = {k: v for k, v in doc.items() if k not in ("study", "results")}
    engine = ReferenceAdapter(recycle_method=method, max_iterations=int(limit), tolerance=tolerance)
    issues = engine.validate(base)
    if any(i.code == "invalid_document" for i in issues):
        return {**empty, "issues": issues}
    units = degrees_of_freedom(base, issues)
    if any(i.severity is Severity.ERROR for i in issues):
        return {**empty, "ok": True, "units": units, "issues": issues}

    loops: dict[str, dict[str, Any]] = {}
    source = {s["id"]: s["from"]["unit"] for s in base["streams"]}

    def record(block: Any, before: dict[str, Any], after: dict[str, Any], ids: list[str]) -> None:
        loop = loops.setdefault(block.tears[0], {
            "units": list(block.units), "tears": list(block.tears), "history": [], "flows": []})
        found = [(value, sid, name) for sid in block.tears
                 for name, value in changes(before[sid], after[sid], ids).items()]
        residual, sid, name = max(found, key=lambda f: f[0])
        loop["history"].append({"residual": residual, "stream": sid, "quantity": name})
        loop["flows"].append({cid: math.fsum(after[t].F * after[t].zs[k] for t in block.tears if after[t].zs)
                              for k, cid in enumerate(ids)})
        by_unit: dict[str, float] = {}
        for s, uid in source.items():
            if uid in block.units and s in before and s in after:
                by_unit[uid] = max(by_unit.get(uid, 0.0), *changes(before[s], after[s], ids).values())
        loop["unit_changes"] = by_unit

    engine.recorder = record
    result = engine.simulate(base)
    found = []
    for loop in loops.values():
        residuals = [h["residual"] for h in loop["history"]]
        out = {**loop, "passes": len(residuals), "residual": residuals[-1], "converged": residuals[-1] <= tolerance,
               "rate": _rate(residuals)}
        out["growing"] = [] if out["converged"] else _growing(out.pop("flows"))
        out.pop("flows", None)
        out["advice"] = _advice(out)
        rate = out["rate"]
        out["passes_left"] = (math.ceil(math.log(tolerance / residuals[-1]) / math.log(rate))
                              if out["advice"] == "more_passes" else None)
        found.append(out)
    failed = next((i.target.id for i in result.issues if i.code == "calculation_failed" and i.target), None)
    balance = result.document.get("results", {}).get("balance", {}).get("units", {}) if result.converged else {}
    for row in units:
        entry = balance.get(row["id"], {})
        row["mass_error"], row["energy_error"] = (
            entry[key]["value"] if key in entry else None for key in ("mass_error", "energy_error"))
    return {"ok": True, "units": units, "loops": found, "converged": result.converged, "failed_unit": failed,
            "issues": result.issues}
