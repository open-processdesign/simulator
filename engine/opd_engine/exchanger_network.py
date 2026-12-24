"""Minimum-utility countercurrent exchanger networks (T253).

T120's processHeatLoads and pinchAnalysis (web/src/results/pinch.ts) are ported
to SI Python here: heater and exchanger legs, constant heat-capacity flow, and
isothermal duties. The shifted problem-table cascade follows Linnhoff & Flower
(1978), doi:10.1002/aic.690240411. The interval transportation form of the
Papoulias & Grossmann (1983) transshipment model allows heat to go only to the
same or a lower shifted interval. An LP targets utilities and a MILP minimizes
the number of stream pairs at those targets, separately at every zero of the
cascade. A shared time budget limits the pair search, with a feasible incumbent
or the utility LP as a fallback. A bounded order search tries to place each pair
once, with whole-region parallel branches where needed. Small networks can also
try staging one pair in two exchangers. The fallback banks merge
contiguous matches with constant branch heat-capacity flows. The reported N - 1
counts refer to the usual connected-network benchmark.

Each interval is a parallel bank, with isothermal splits and recombination at
its boundaries. Banks are traversed from high to low by hot streams and in
reverse by cold streams. Utilities are ideal isothermal reservoirs. Area is
Q/(U LMTD) with 1/U = 1/h_hot + 1/h_cold, neglecting wall and fouling resistance.

Input is a solved OPD document or a request with positive 'approach' (K) and 'streams'
(id, side, supply_temperature, target_temperature, heat_capacity_flow in W/K,
and optional film_coefficient in W/(m² K)). Isothermal streams specify duty
(W) instead of heat_capacity_flow. A document defaults to a 10 K approach
unless an explicit approach is supplied at the top level.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from itertools import chain, permutations
from time import monotonic
from typing import Any

from .adapter import Issue, Severity
from .diagrams import DiagramError, _number
from .runtime import _issue_dict

_TEMPERATURE_TOL = 1e-8  # K
_REL_TOL = 1e-7
_SEARCH_SECONDS = 9.0
_ORDER_LIMIT = 2000


@dataclass(frozen=True)
class _Stream:
    id: str
    side: str
    low: float
    high: float
    duty: float
    film: float | None


@dataclass(frozen=True)
class _Portion:
    stream: _Stream
    interval: int
    low: float
    high: float
    duty: float


def _failure(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, DiagramError):
        code, params = exc.code, exc.params
    else:
        code, params = "calculation_failed", {"target": "exchanger network", "detail": str(exc)}
    return {"ok": False, "issues": [_issue_dict(Issue(Severity.ERROR, code, f"issues.{code}", params=params))]}


def _document_streams(doc: dict) -> list[dict]:
    results = doc.get("results") or {}
    if results.get("converged") is not True:
        raise DiagramError("utilities_need_results")
    ends = {}
    for stream in doc["streams"]:
        temperature = results.get("streams", {}).get(stream["id"], {}).get("temperature")
        if temperature is None:
            continue
        for direction in ("from", "to"):
            end = stream[direction]
            ends[direction, end["unit"], end["port"]] = _number(temperature, "value")
    rows = []
    for unit in doc["units"]:
        uid = unit["id"]
        reported = results.get("units", {}).get(uid, {}).get("duty")
        if reported is None or unit["type"] not in ("heater", "heat_exchanger"):
            continue
        duty = reported["value"]
        if isinstance(duty, bool) or not isinstance(duty, (int, float)) or not math.isfinite(duty):
            raise DiagramError("invalid_option", target=uid, option="duty")
        if duty == 0:
            continue
        sides = (("hot", "hot_in", "hot_out"), ("cold", "cold_in", "cold_out"))
        if unit["type"] == "heater":
            sides = (("cold" if duty > 0 else "hot", "in", "out"),)
        for side, inlet, outlet in sides:
            supply, target = ends.get(("to", uid, inlet)), ends.get(("from", uid, outlet))
            if supply is None or target is None:
                continue
            if (side == "hot" and target > supply) or (side == "cold" and target < supply):
                continue
            row = {"id": f"{uid}/{side}", "side": side, "supply_temperature": supply,
                   "target_temperature": target}
            if target == supply:
                row["duty"] = abs(duty)
            else:
                row["heat_capacity_flow"] = abs(duty) / abs(target - supply)
            rows.append(row)
    return rows


def _inputs(request: dict) -> tuple[list[_Stream], float]:
    if not isinstance(request, dict):
        raise DiagramError("invalid_option", target="exchanger network", option="request")
    document = "units" in request or "results" in request
    approach = _number({"approach": request.get("approach", 10.0 if document else None)}, "approach")
    rows = _document_streams(request) if document else request.get("streams")
    if not isinstance(rows, list) or not rows:
        raise DiagramError("missing_spec", target="exchanger network", spec="streams")
    streams, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise DiagramError("invalid_option", target="exchanger network", option="streams")
        sid, side = row.get("id"), row.get("side")
        if not isinstance(sid, str) or not sid or sid in seen:
            raise DiagramError("invalid_option", target="exchanger network", option="stream id")
        if side not in ("hot", "cold"):
            raise DiagramError("invalid_option", target=sid, option="side")
        supply = _number(row, "supply_temperature")
        target = _number(row, "target_temperature")
        low, high = (target, supply) if side == "hot" else (supply, target)
        if high < low:
            raise DiagramError("invalid_option", target=sid, option="target_temperature")
        duty = (_number(row, "duty") if high == low else
                _number(row, "heat_capacity_flow") * (high - low))
        if not math.isfinite(duty) or duty <= 0:
            raise DiagramError("out_of_range", target=sid, spec="duty", min=0, max=None)
        film = _number(row, "film_coefficient") if row.get("film_coefficient") is not None else None
        streams.append(_Stream(sid, side, low, high, duty, film))
        seen.add(sid)
    return streams, approach


def _cascade(streams: list[_Stream], approach: float) -> tuple[list[list[_Portion]], dict]:
    """Portions ordered by shifted temperature, with latent events between sensible intervals."""
    half = approach / 2
    shifted = [(s, s.low + (-half if s.side == "hot" else half),
                s.high + (-half if s.side == "hot" else half)) for s in streams]
    levels = sorted({t for _, low, high in shifted for t in (low, high)}, reverse=True)
    bands = []
    for i, upper in enumerate(levels):
        latent = [(s, s.low, s.high, s.duty) for s, low, high in shifted if low == upper == high]
        if latent:
            bands.append((upper, upper, latent))
        if i + 1 == len(levels):
            continue
        lower = levels[i + 1]
        entries = []
        for s, low, high in shifted:
            if low <= lower < upper <= high:
                t_low = s.low if lower == low else s.low + (lower - low)
                t_high = s.high if upper == high else s.high - (high - upper)
                entries.append((s, t_low, t_high, s.duty * ((upper - lower) / (high - low))))
        bands.append((upper, lower, entries))

    residuals = [0.0]
    for _, _, entries in bands:
        residuals.append(math.fsum([residuals[-1], *(q if s.side == "hot" else -q for s, _, _, q in entries)]))
    heating = -min(residuals)
    cooling = heating + residuals[-1]
    scale = math.fsum(s.duty for s in streams)
    # Treat roundoff at tied pinch levels consistently with the problem table.
    zeros = [i for i, r in enumerate(residuals) if abs(r + heating) <= 1e-12 * scale]
    bounds = sorted({0, *zeros, len(bands)})
    regions = [[_Portion(s, i, low, high, q) for i in range(a, b) for s, low, high, q in bands[i][2]]
               for a, b in zip(bounds, bounds[1:])]
    temperatures = sorted({bands[i - 1][1] if i else bands[0][0] for i in zeros}, reverse=True)
    return regions, {"heating": max(0.0, heating), "cooling": cooling,
                     "pinches": [{"hot": t + half, "cold": t - half} for t in temperatures]}


def _interval_solutions(portions: list[_Portion], approach: float, deadline: float):
    from numpy import ones, zeros
    from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    from scipy.sparse import coo_matrix, diags, eye, hstack, vstack

    hot = [p for p in portions if p.stream.side == "hot"]
    cold = [p for p in portions if p.stream.side == "cold"]
    scale = math.fsum(p.duty for p in portions)
    arcs = [(i, j, min(h.duty, c.duty) / scale)
            for i, h in enumerate(hot) for j, c in enumerate(cold) if h.interval <= c.interval]
    arcs += [(None, j, c.duty / scale) for j, c in enumerate(cold)]
    arcs += [(i, None, h.duty / scale) for i, h in enumerate(hot) if h.low > approach]
    rows, columns = [], []
    for k, (i, j, _) in enumerate(arcs):
        if i is not None:
            rows.append(i)
            columns.append(k)
        if j is not None:
            rows.append(len(hot) + j)
            columns.append(k)
    n = len(arcs)
    if not n:
        raise DiagramError("no_utility", load="exchanger network")
    incidence = coo_matrix((ones(len(rows)), (rows, columns)), shape=(len(portions), n)).tocsc()
    loads = [p.duty / scale for p in hot + cold]
    utility = [int(i is None or j is None) for i, j, _ in arcs]
    limits = [cap for _, _, cap in arcs]
    lp = linprog(utility, A_eq=incidence, b_eq=loads, bounds=list(zip(zeros(n), limits)), method="highs",
                 options={"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
    if not lp.success:
        raise RuntimeError(lp.message)
    # Aggregate the interval arcs by stream pair. The binary variable makes
    # the entire pair available; each arc and the pair retain capacity bounds.
    pair_ids = {}
    arc_pairs = []
    for i, j, _ in arcs:
        pair = (hot[i].stream.id if i is not None else None,
                cold[j].stream.id if j is not None else None)
        arc_pairs.append(pair_ids.setdefault(pair, len(pair_ids)))
    n_pairs = len(pair_ids)
    pairs = coo_matrix((ones(n), (arc_pairs, range(n))), shape=(n_pairs, n)).tocsc()
    activation = diags(limits) @ pairs.T
    stream_load = {}
    for p in portions:
        stream_load[p.stream.id] = stream_load.get(p.stream.id, 0.0) + p.duty / scale
    pair_limits = [min(stream_load.get(h, 1.0), stream_load.get(c, 1.0)) for h, c in pair_ids]
    balances = vstack([incidence, coo_matrix([utility])], format="csc")
    fixed = [*loads, lp.fun]
    constraints = [
        LinearConstraint(hstack([balances, coo_matrix((balances.shape[0], n_pairs))]), fixed, fixed),
        LinearConstraint(hstack([eye(n), -activation]), -math.inf, 0),
        LinearConstraint(hstack([pairs, -diags(pair_limits)]), -math.inf, 0),
    ]
    remaining = deadline - monotonic()
    solution = None
    if remaining > 0:
        solution = milp([*zeros(n), *ones(n_pairs)], integrality=[*zeros(n), *ones(n_pairs)],
                        bounds=Bounds(zeros(n + n_pairs), [*limits, *ones(n_pairs)]), constraints=constraints,
                        options={"mip_rel_gap": 0.0, "time_limit": remaining})
    dual = getattr(solution, "mip_dual_bound", None)
    if solution is not None and solution.success:
        dual = solution.fun
    lower_bound = math.ceil(dual - 1e-6) if dual is not None and math.isfinite(dual) else None
    hot_temperature = max((p.high + approach for p in cold), default=None)
    cold_temperature = min((p.low - approach for p in hot if p.low > approach), default=None)
    candidates = [(lp.x, "lp")]
    if solution is not None and solution.x is not None:
        candidates.insert(0, (solution.x, "milp"))
    for transfers, source in candidates:
        matches = []
        for (i, j, _), amount in zip(arcs, transfers):
            if amount <= 0:
                continue
            h, c = hot[i] if i is not None else None, cold[j] if j is not None else None
            h_in, h_out = (h.high, h.low) if h else (hot_temperature, hot_temperature)
            c_in, c_out = (c.low, c.high) if c else (cold_temperature, cold_temperature)
            duty = float(amount) * scale
            matches.append({"hot": h.stream.id if h else None, "cold": c.stream.id if c else None,
                            "hot_in": h_in, "hot_out": h_out, "cold_in": c_in, "cold_out": c_out,
                            "duty": duty, "hot_interval": h.interval if h else None,
                            "cold_interval": c.interval if c else None,
                            "hot_fraction": duty / h.duty if h else None,
                            "cold_fraction": duty / c.duty if c else None})
        yield matches, source, lower_bound


def _approach(match: dict) -> float:
    return min(match["hot_in"] - match["cold_out"], match["hot_out"] - match["cold_in"])


def _ordered_matches(candidates: list[dict], streams: dict[str, _Stream], approach: float,
                     deadline: float, budget: list[int], *, allow_parallel: bool):
    """Assign temperature paths stream by stream, pruning incompatible orders."""
    matches, incident = [m.copy() for m in candidates], {sid: [] for sid in streams}
    for index, match in enumerate(matches):
        for side in ("hot", "cold"):
            sid = match[side]
            match[f"{side}_interval"] = None
            if sid is not None:
                incident[sid].append(index)
                for end in ("in", "out"):
                    match.pop(f"{side}_{end}")
    # Assign single-match streams first so their partners can prune early.
    order = sorted(streams, key=lambda sid: len(incident[sid]))
    def search(depth: int):
        if depth == len(order):
            return [m.copy() for m in matches]
        sid = order[depth]
        stream = streams[sid]
        side = stream.side
        start, end = (stream.high, stream.low) if side == "hot" else (stream.low, stream.high)
        prefix, suffix = f"{side}_in", f"{side}_out"
        entries = incident[sid]
        if len(entries) == 1 or start == end:
            choices = [(entries, False)]
        else:
            series = ((p, False) for p in permutations(entries))
            choices = chain([(entries, True)], series) if allow_parallel else series
        for sequence, parallel in choices:
            if budget[0] <= 0 or monotonic() >= deadline:
                break
            budget[0] -= 1
            used = 0.0
            for position, index in enumerate(sequence):
                m = matches[index]
                before = used
                used += m["duty"] / stream.duty
                m[prefix] = start if parallel else start + (end - start) * before
                m[suffix] = end if parallel or position == len(sequence) - 1 else start + (end - start) * used
                m[f"{side}_fraction"] = m["duty"] / stream.duty if parallel or start == end else 1.0
            if all(len(m.keys() & {"hot_in", "hot_out", "cold_in", "cold_out"}) < 4
                   or _approach(m) >= approach - _TEMPERATURE_TOL for m in (matches[i] for i in sequence)):
                result = search(depth + 1)
                if result is not None:
                    return result
        for index in entries:
            matches[index].pop(prefix, None)
            matches[index].pop(suffix, None)
        return None

    return search(0)


def _compact_matches(groups: dict, streams: dict[str, _Stream], approach: float, deadline: float, passes):
    pairs = [{**group[0], "duty": math.fsum(m["duty"] for m in group)} for group in groups.values()]
    budget = [_ORDER_LIMIT]
    for parallel in (False, True):
        matches = _ordered_matches(pairs, streams, approach, deadline, budget, allow_parallel=parallel)
        if matches is not None and passes(matches):
            return matches, "one_per_pair"
    # A single staged pair can place another exchanger between its two duties.
    if len(pairs) <= 8:
        for i, pair in enumerate(pairs):
            if pair["hot"] is None or pair["cold"] is None:
                continue
            for fraction in (0.25, 0.5, 0.75):
                duty = pair["duty"] * fraction
                staged = [*pairs[:i], {**pair, "duty": duty},
                          {**pair, "duty": pair["duty"] - duty}, *pairs[i + 1:]]
                matches = _ordered_matches(staged, streams, approach, deadline, budget, allow_parallel=True)
                if matches is not None and passes(matches):
                    return matches, "staged_pair"
                if budget[0] <= 0 or monotonic() >= deadline:
                    return None, None
    return None, None


def _merge_banks(groups: dict, approach: float) -> list[dict]:
    """Coalesce adjacent portions with identical branch CP on both sides."""
    def compatible(first: dict, second: dict, side: str, upper: str, lower: str) -> bool:
        a, b = first[f"{side}_{upper}"], first[f"{side}_{lower}"]
        c, d = second[f"{side}_{upper}"], second[f"{side}_{lower}"]
        if a == c and b == d:
            # Parallel passes through the same range can share a branch.
            return True
        if abs(b - c) > _TEMPERATURE_TOL:
            return False
        if a == b or c == d:
            return False
        return math.isclose(first["duty"] / (a - b), second["duty"] / (c - d), rel_tol=1e-12)

    merged = []
    for group in groups.values():
        ordered = sorted(group, key=lambda m: (m["hot_in"], m["cold_out"]), reverse=True)
        first = ordered[0]
        for second in ordered[1:]:
            if compatible(first, second, "hot", "in", "out") and compatible(first, second, "cold", "out", "in"):
                combined = {**first, "hot_out": second["hot_out"], "cold_in": second["cold_in"],
                            "duty": first["duty"] + second["duty"]}
                if _approach(combined) >= approach - _TEMPERATURE_TOL:
                    for side in ("hot", "cold"):
                        combined[f"{side}_interval"] = None
                        if (combined[side] is not None
                                and first[f"{side}_in"] == second[f"{side}_in"]
                                and first[f"{side}_out"] == second[f"{side}_out"]):
                            combined[f"{side}_fraction"] += second[f"{side}_fraction"]
                    first = combined
                    continue
            merged.append(first)
            first = second
        merged.append(first)
    return merged


def _solve_region(portions: list[_Portion], approach: float, deadline: float, share: float):
    by_id: dict[str, list[_Portion]] = {}
    for portion in portions:
        by_id.setdefault(portion.stream.id, []).append(portion)
    streams = {sid: _Stream(sid, parts[0].stream.side, min(p.low for p in parts), max(p.high for p in parts),
                            math.fsum(p.duty for p in parts), parts[0].stream.film)
               for sid, parts in by_id.items()}
    streams_list = list(streams.values())
    net = math.fsum(s.duty if s.side == "hot" else -s.duty for s in streams_list)
    targets = {"heating": max(0.0, -net), "cooling": max(0.0, net)}

    def passes(matches: list[dict]) -> bool:
        try:
            return _check(streams_list, approach, matches, targets)["ok"]
        except (DiagramError, ValueError):
            return False

    for bank, source, lower_bound in _interval_solutions(portions, approach, share):
        if not passes(bank):
            continue
        groups = {}
        for match in bank:
            groups.setdefault((match["hot"], match["cold"]), []).append(match)
        matches, realization = _compact_matches(groups, streams, approach, deadline, passes)
        if matches is None:
            matches = _merge_banks(groups, approach)
            if not passes(matches):
                matches = bank
            realization = "merged_intervals" if len(matches) < len(bank) else "intervals"
        for m in matches:
            h, c = streams.get(m["hot"]), streams.get(m["cold"])
            m["area"] = None
            if h and c and h.film and c.film:
                low, high = sorted((m["hot_in"] - m["cold_out"], m["hot_out"] - m["cold_in"]))
                lmtd = low if low == high else (high - low) / math.log1p((high - low) / low)
                m["area"] = m["duty"] * (1 / h.film + 1 / c.film) / lmtd
        pairs = len(groups)
        minimum = lower_bound == pairs
        nodes = len(streams) + sum(any(pair[i] is None for pair in groups) for i in (0, 1))
        return matches, {"units": len(matches), "n_minus_one": nodes - 1, "pairs": pairs,
                         "minimum_pairs": pairs if minimum else None, "pairs_proven_minimum": minimum,
                         "pair_lower_bound": lower_bound, "pair_source": source, "realization": realization}
    raise ValueError("no interval solution passed the regional audit")


def _check(streams: list[_Stream], approach: float, matches: list[dict], targets: dict) -> dict:
    """Audit the given stream paths and duties without the optimizer or its interval variables."""
    by_id = {s.id: s for s in streams}
    paths: dict[str, list[tuple[float, float, float]]] = {s.id: [] for s in streams}
    utilities: dict[str, list[float]] = {"heating": [], "cooling": []}
    for m in matches:
        duty = _number(m, "duty")
        if m["hot"] is None and m["cold"] is None:
            raise ValueError("both exchanger sides are utilities")
        temps = {name: _number(m, name) for name in ("hot_in", "hot_out", "cold_in", "cold_out")}
        if _approach(temps) < approach - _TEMPERATURE_TOL:
            raise ValueError("minimum approach violated")
        for side, low, high, utility in (("hot", "hot_out", "hot_in", "heating"),
                                         ("cold", "cold_in", "cold_out", "cooling")):
            lo, hi = temps[low], temps[high]
            sid = m[side]
            if sid is None:
                if lo != hi:
                    raise ValueError("utility is not isothermal")
                utilities[utility].append(duty)
                continue
            s = by_id[sid]
            if s.side != side or lo < s.low - _TEMPERATURE_TOL or hi > s.high + _TEMPERATURE_TOL:
                raise ValueError(f"invalid temperature path for {sid}")
            if (s.high > s.low and hi <= lo) or (s.high == s.low and hi != lo):
                raise ValueError(f"invalid temperature change for {sid}")
            paths[sid].append((lo, hi, duty))
    for s in streams:
        path = paths[s.id]
        if not math.isclose(math.fsum(q for _, _, q in path), s.duty, rel_tol=_REL_TOL):
            raise ValueError(f"heat balance open for {s.id}")
        if s.low == s.high:
            continue
        # At every temperature the active branches must carry the full stream CP.
        ends = sorted({s.low, s.high, *(t for lo, hi, _ in path for t in (lo, hi))})
        for lo, hi in zip(ends, ends[1:]):
            if hi - lo <= _TEMPERATURE_TOL:
                continue
            cp = math.fsum(q / (b - a) for a, b, q in path if a <= lo and hi <= b)
            if not math.isclose(cp, s.duty / (s.high - s.low), rel_tol=_REL_TOL):
                raise ValueError(f"unbalanced split or incomplete temperature path for {s.id}")
    totals = {key: math.fsum(values) for key, values in utilities.items()}
    excess = {key: totals[key] - targets[key] for key in totals}
    tolerance = _REL_TOL * max(s.duty for s in streams)
    ok = all(abs(value) <= tolerance for value in excess.values())
    issues = [] if ok else _failure(ValueError("network utilities differ from the pinch targets"))["issues"]
    return {"ok": ok, "utilities": totals, "utility_excess": excess, "issues": issues}


def check_network(request: dict[str, Any], network: dict[str, Any]) -> dict[str, Any]:
    """Audit a network's matches against the request and independently targeted utilities."""
    try:
        streams, approach = _inputs(request)
        _, targets = _cascade(streams, approach)
        audit = _check(streams, approach, network["matches"], targets)
        json.dumps(audit, allow_nan=False)
        return audit
    except (DiagramError, KeyError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
        return _failure(exc)


def synthesise(request: dict[str, Any]) -> dict[str, Any]:
    """Return checked matches (W, K, m²), utility targets and unit counts."""
    try:
        deadline = monotonic() + _SEARCH_SECONDS
        streams, approach = _inputs(request)
        regions, targets = _cascade(streams, approach)
        matches, counts = [], []
        nonempty = [(i, region) for i, region in enumerate(regions) if region]
        for offset, (i, region) in enumerate(nonempty):
            now = monotonic()
            share = now + max(0.0, deadline - now) / (len(nonempty) - offset)
            bank, count = _solve_region(region, approach, deadline, share)
            matches.extend({**match, "region": i} for match in bank)
            counts.append({"region": i, **count})
        audit = _check(streams, approach, matches, targets)
        if not audit["ok"]:
            json.dumps(audit, allow_nan=False)
            return audit
        result = {**audit, "matches": matches, "targets": targets, "regions": counts,
                  "units": len(matches), "n_minus_one": sum(r["n_minus_one"] for r in counts),
                  "pairs": sum(r["pairs"] for r in counts),
                  "minimum_pairs": (sum(r["pairs"] for r in counts)
                                    if all(r["pairs_proven_minimum"] for r in counts) else None)}
        json.dumps(result, allow_nan=False)
        return result
    except Exception as exc:  # invalid input or solver failure
        return _failure(exc)
