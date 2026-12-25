"""Batch reactor with feeds, withdrawal and a jacket or coil (T404-T406); called by `batch` when the request has one of these.

Added to the request of the batch reactor (SI units):

    "feeds":      [{"flows": {component: mol/s}, "temperature", "start"?: 0, "end"?: end of the batch}, ...]
    "withdrawal": {"rate": m³/s of the contents, "start"?, "end"?}
    "jacket":     {"kind": "jacket" (well mixed) | "coil" (plug flow), "coefficient": W/m²/K, "area": m² or "diameter": m of an upright
                   vessel (then the wetted bottom and wall, D²π/4 + 4 V/D), "inlet_temperature", "flow": kg/s, "heat_capacity": J/kg/K,
                   "mass"?: kg of coolant held (its temperature then follows with a delay),
                   "control"?: {"setpoint", "gain" (K per K), "integral_time"?, "lowest", "highest"} (moves the inlet temperature)}
    "wall_heat_capacity"?: J/K of metal at the temperature of the contents
    "vessel_volume"?: m³, only for a warning

Balances: dn_i/dt = Σ F_i,in - x_i F_out + V Σ ν_ik r_k, and for the energy of the contents E (enthalpy at constant pressure, internal energy of a gas in
a fixed volume; both with formation enthalpies)

    dE/dt = Σ F_in h_in - F_out h + Q,       jacket: M c dT_J/dt = w c (T_in - T_J) + U A (T - T_J),   Q = -U A (T - T_J)
                                             coil:   Q = -w c (T - T_in)[1 - exp(-U A/(w c))]

T follows from E and n, so heat of reaction, mixing and warming of the feed need no separate terms. The volume is that of the contents at T and P:
it grows with a feed, shrinks with a withdrawal and with a change of density. The run is cut at every start and end of a flow.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _column, _issue, _number

KEYS = ("feeds", "withdrawal", "jacket", "wall_heat_capacity", "vessel_volume")


def _span(part: dict[str, Any], end: float, name: str) -> tuple[float, float]:
    start = float(part.get("start") or 0.0)
    stop = end if part.get("end") is None else float(part["end"])
    if not 0 <= start < stop:
        raise DiagramError("out_of_range", target=name, spec="end", min=start, max=end)
    return start, min(stop, end)


class _Jacket:
    def __init__(self, given: dict[str, Any]) -> None:
        self.kind = given.get("kind", "jacket")
        if self.kind not in ("jacket", "coil"):
            raise DiagramError("invalid_option", target="batch", option="kind")
        self.U, self.inlet = _number(given, "coefficient"), _number(given, "inlet_temperature")
        self.wc = _number(given, "flow") * _number(given, "heat_capacity")
        self.area = _number(given, "area") if given.get("area") is not None else None
        self.diameter = _number(given, "diameter") if self.area is None else None
        self.held = _number(given, "mass") * _number(given, "heat_capacity") if given.get("mass") else 0.0
        if self.held and self.kind == "coil":
            raise DiagramError("invalid_option", target="batch", option="mass")
        rule = given.get("control") or None
        self.rule = rule and {"setpoint": _number(rule, "setpoint"), "gain": _number(rule, "gain"), "lowest": _number(rule, "lowest"), "highest": _number(rule, "highest"),
                              "reset": _number(rule, "integral_time") if rule.get("integral_time") else math.inf}
        if self.rule and self.rule["lowest"] >= self.rule["highest"]:
            raise DiagramError("out_of_range", target="batch", spec="highest", min=self.rule["lowest"], max=None)

    def supply(self, T: float, integral: float) -> tuple[float, float]:
        """(inlet temperature, slope of the controller integral)."""
        if not self.rule:
            return self.inlet, 0.0
        error = self.rule["setpoint"] - T
        wish = self.inlet + self.rule["gain"] * error + integral
        held = (wish > self.rule["highest"] and error > 0) or (wish < self.rule["lowest"] and error < 0)
        return min(max(wish, self.rule["lowest"]), self.rule["highest"]), 0.0 if held else self.rule["gain"] * error / self.rule["reset"]

    def heat(self, T: float, V: float, coolant: float, inlet: float) -> tuple[float, float, float]:
        """(Q to the contents, coolant outlet temperature, slope of the coolant temperature)."""
        UA = self.U * (self.area if self.area is not None else math.pi / 4 * self.diameter**2 + 4 * V / self.diameter)
        if self.kind == "coil":
            Q = -self.wc * (T - inlet) * -math.expm1(-UA / self.wc)
            return Q, inlet - Q / self.wc, 0.0
        if self.held:
            return -UA * (T - coolant), coolant, (self.wc * (inlet - coolant) + UA * (T - coolant)) / self.held
        coolant = (self.wc * inlet + UA * T) / (self.wc + UA)
        return -UA * (T - coolant), coolant, 0.0


def semibatch(th: Any, ids: list[str], laws: list[Any], request: dict[str, Any], n0: list[float], phase: str, constant: str, energy: str, catalyst: float, volume: float | None) -> dict[str, Any]:
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    from .adapters.kinetics import molar_volume, rates
    from .batch import _POINTS, _has_formation, _pressure

    T0, P0, t_end = (_number(request, k) for k in ("temperature", "pressure", "time"))
    model = th.flasher.gas if phase == "gas" else th.flasher.liquid
    closed = phase == "gas" and constant == "volume"
    count, MW = len(n0), th.constants.MWs

    def state(T: float, P: float, n: list[float]) -> Any:
        total = math.fsum(n)
        return model.to(T=T, P=P, zs=[v / total for v in n])

    def contents(T: float, P: float, n: list[float]) -> float:
        total = math.fsum(n)
        return total * molar_volume(th, phase, T, P, [v / total for v in n])

    V0 = volume if volume is not None else contents(T0, P0, n0)
    if closed and volume is not None:
        P0 = _pressure(state, T0, n0, V0, P0)

    def conditions(T: float, n: list[float]) -> tuple[float, float]:
        return (_pressure(state, T, n, V0, P0), V0) if closed else (P0, contents(T, P0, n))

    feeds = []
    for k, feed in enumerate(request.get("feeds") or [], start=1):
        flows = feed.get("flows") if isinstance(feed, dict) else None
        if not isinstance(flows, dict) or set(flows) - set(ids) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < math.inf for v in flows.values()) or not any(flows.values()):
            raise DiagramError("semibatch_feed", feed=k)
        F = [float(flows.get(cid, 0.0)) for cid in ids]
        feeds.append((F, _number(feed, "temperature"), *_span(feed, t_end, f"feed {k}")))
    out = request.get("withdrawal") or None
    drain = (_number(out, "rate"), *_span(out, t_end, "withdrawal")) if out else (0.0, 0.0, 0.0)
    jacket = _Jacket(request["jacket"]) if request.get("jacket") else None
    if jacket and energy == "isothermal":
        raise DiagramError("semibatch_isothermal_jacket")
    wall = _number(request, "wall_heat_capacity") if request.get("wall_heat_capacity") else 0.0
    duty = float(request.get("duty") or 0.0) if energy == "duty" else 0.0
    formed = _has_formation(th, n0, *(f[0] for f in feeds), [sum(abs(law.stoichiometry[i]) for law in laws) for i in range(count)])
    if energy != "isothermal" and not formed:
        raise DiagramError("semibatch_formation")

    def molar(T: float, P: float, n: list[float]) -> float:
        total = math.fsum(n)
        return state(T, P, n).H() + (th.Hf([v / total for v in n]) if formed else 0.0)

    brought = [math.fsum(F) * molar(T, P0, F) for F, T, _, _ in feeds]

    def content(T: float, n: list[float]) -> float:
        P, V = conditions(T, n)
        return math.fsum(n) * molar(T, P, n) - (P * V if closed else 0.0) + wall * T

    last = [T0]

    def temperature(E: float, n: list[float]) -> float:
        if energy == "isothermal":
            return T0
        low, high = last[0] - 2.0, last[0] + 2.0
        while content(low, n) > E:
            low -= 2 * (high - low)
            if low < 50.0:
                raise DiagramError("batch_temperature")
        while content(high, n) < E:
            high += 2 * (high - low)
            if high > 5000.0:
                raise DiagramError("batch_temperature")
        last[0] = float(brentq(lambda T: content(T, n) - E, low, high, xtol=1e-9))
        return last[0]

    scale = math.fsum(n0) + math.fsum(math.fsum(F) * (b - a) for F, _, a, b in feeds)
    # state: n, E, carried in and out (J), out (mol of each), coolant temperature, controller integral
    size = 2 * count + 5

    def split(t: float, y: Any, on: list[bool], draining: bool) -> tuple[Any, ...]:
        n = [max(float(v), 0.0) for v in y[:count]]
        if math.fsum(n) < 1e-6 * scale:
            raise DiagramError("semibatch_empty", time=round(t, 1))
        T = temperature(float(y[count]), n)
        P, V = conditions(T, n)
        gone = drain[0] / V if draining else 0.0  # share per second
        Q, warm, slope, inlet, integral = duty, None, 0.0, None, 0.0
        if jacket:
            inlet, integral = jacket.supply(T, float(y[size - 1]))
            heat, warm, slope = jacket.heat(T, V, float(y[size - 2]), inlet)
            Q += heat
        return n, T, P, V, gone, Q, warm, slope, integral, inlet

    def derivative(t: float, y: Any, on: list[bool], draining: bool) -> list[float]:
        n, T, P, V, gone, Q, _, slope, integral, _ = split(t, y, on, draining)
        total = math.fsum(n)
        r = rates(laws, T, P, [v / total for v in n], V / total, catalyst / V)
        change = [V * math.fsum(law.stoichiometry[i] * rk for law, rk in zip(laws, r)) + math.fsum(f[0][i] for f, k in zip(feeds, on) if k) - gone * n[i] for i in range(count)]
        carried = math.fsum(h for h, k in zip(brought, on) if k)
        lost = gone * total * molar(T, P, n) if gone else 0.0
        return [*change, carried - lost + Q, carried, lost, *(gone * v for v in n), slope, integral]

    E0 = content(T0, n0) if formed or energy != "isothermal" else 0.0
    y = [*n0, E0, 0.0, 0.0, *([0.0] * count), jacket.inlet if jacket else 0.0, 0.0]
    if jacket and jacket.held:
        y[-2] = float((request["jacket"]).get("start_temperature") or jacket.inlet)
    cuts = sorted({0.0, t_end, *(v for f in feeds for v in f[2:4]), *(drain[1:] if out else ())})
    grid = [t_end * k / (_POINTS - 1) for k in range(_POINTS)]
    rows: list[tuple[float, list[float], list[bool], bool]] = []
    absolute = [1e-10 * scale] * count + [1e-3 * scale] * 3 + [1e-10 * scale] * count + [1e-6, 1e-6]
    for a, b in zip(cuts, cuts[1:]):
        middle = (a + b) / 2
        on, draining = [f[2] < middle < f[3] for f in feeds], bool(out) and drain[1] < middle < drain[2]
        wanted = sorted({a, b, *(t for t in grid if a < t < b)})
        sol = solve_ivp(derivative, (a, b), y, method="LSODA", t_eval=wanted, args=(on, draining), rtol=1e-8, atol=absolute)
        if not sol.success:
            raise DiagramError("batch_not_converged")
        rows += [(float(t), [float(v) for v in sol.y[:, k]], on, draining) for k, t in enumerate(sol.t) if not rows or t > rows[-1][0]]
        y = [float(v) for v in sol.y[:, -1]]
    last[0] = T0
    table = [(t, row, split(t, row, on, draining)) for t, row, on, draining in rows]
    end = table[-1][1]
    fed = [math.fsum(F[i] * (b - a) for F, _, a, b in feeds) for i in range(count)]
    left = end[count + 3:2 * count + 3]
    mass_in = 1e-3 * math.fsum(m * (a + b) for m, a, b in zip(MW, n0, fed))
    mass_out = 1e-3 * math.fsum(m * (max(a, 0.0) + b) for m, a, b in zip(MW, end[:count], left))
    if energy == "isothermal":
        heat = [content(T0, s[0]) - E0 - row[count + 1] + row[count + 2] if formed else None for _, row, s in table]
    else:
        heat = [row[count] - E0 - row[count + 1] + row[count + 2] for _, row, _ in table]
    issues = list(th.issues)
    vessel = _number(request, "vessel_volume") if request.get("vessel_volume") else None
    fullest = max(table, key=lambda r: r[2][3])
    if vessel and fullest[2][3] > vessel:
        first = next(r[0] for r in table if r[2][3] > vessel)
        issues.append(_issue(Severity.WARNING, "semibatch_overflow", target="batch", time=round(first, 1), volume=float(f"{fullest[2][3]:.4g}")))
    columns = {"time": _column("s", [r[0] for r in table]), "temperature": _column("K", [r[2][1] for r in table]), "pressure": _column("Pa", [r[2][2] for r in table]),
               "volume": _column("m3", [r[2][3] for r in table]), "heat": _column("J", heat), **{f"n_{cid}": _column("mol", [r[2][0][i] for r in table]) for i, cid in enumerate(ids)}}
    if jacket:
        columns |= {"coolant": _column("K", [r[2][6] for r in table]), "coolant_inlet": _column("K", [r[2][9] for r in table]), "duty": _column("W", [r[2][5] for r in table])}
    values = {f"conversion_{cid}": {"value": 1 - (max(end[i], 0.0) + left[i]) / (n0[i] + fed[i]), "unit": "1"} for i, cid in enumerate(ids) if n0[i] + fed[i] > 0}
    values |= {"highest_temperature": {"value": max(columns["temperature"]["values"]), "unit": "K"}, "largest_volume": {"value": fullest[2][3], "unit": "m3"},
               "mass_in": {"value": mass_in, "unit": "kg"}, "mass_removed": {"value": 1e-3 * math.fsum(m * b for m, b in zip(MW, left)), "unit": "kg"}, "mass_error": {"value": mass_out / mass_in - 1, "unit": "1"}}
    return {"ok": True, "columns": columns, "values": values, "issues": issues}
