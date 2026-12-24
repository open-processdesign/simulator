"""Pressure and flow in a network of pipes and pumps for liquid, gas or both together (T456 to T458, T463, T464), SI.

    {"stream", "nodes": [{"name", "elevation", "pressure" or None, "outflow"}],
     "pipes": [{"name", "from", "to", "length", "diameter", "roughness", "loss_coefficient", "flow_direction": "both" | "one_way"}],
     "pumps": [{"name", "from", "to", "shutoff_head", "rated_flow", "rated_head"}], "roughness" of the pipes without their own, "method", "pipe_steps"}

The fluid has the composition and the temperature of the stream everywhere. Its density, viscosity and phases
come from flashes of the property package between a twentieth of the lowest fixed pressure and the highest pressure
the network can have; between these points they are interpolated.

Every node has a fixed pressure or a given outflow [kg/s] (an inflow is negative). Unknown are the mass flow of every
line and the pressure of every free node; Newton's method solves the momentum balances of the lines and the
mass balances of the nodes together, as the gradient algorithm of Todini and Pilati (1988) does for liquids.

One phase, isothermal momentum balance with G = m/A (e.g. Coulson and Richardson, vol. 1, ch. 4):

    ∫ρ dP (from → to) = (f L/D + K) G|G|/2 + G² ln(ρ_from/ρ_to) + ρ̄² g Δz

with the Darcy factor of Colebrook (Clamond's solution). For a liquid this is Darcy and Weisbach's equation.

Two phases: the line is cut into steps, and the correlation (Beggs and Brill, 1973, by default) gives the gradient at the middle of
each. It starts at the end where the fluid comes in, so a line that runs backwards also gets the right inclination.
Loss coefficients act on the homogeneous mixture; the acceleration is left out.

Pumps: H = H₀ − (H₀ − H_r)(Q/Q_r)², one-way. Several pumps side by side or one behind the other are lines like the others.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, number, optional, q, warning
from .solved import mole_fractions, thermo_of

G = 9.80665
_POINTS = 48
_SHUT = 1e8  # Pa s/kg of a closed one-way line
METHODS = ("Beggs-Brill", "Lockhart_Martinelli", "Friedel", "Muller_Steinhagen_Heck", "Chisholm")


class Fluid:
    """Properties over the pressure at one temperature."""

    def __init__(self, th: Any, zs: list[float], T: float, low: float, high: float) -> None:
        import numpy as np
        from scipy.interpolate import CubicSpline

        from ..diagrams import DiagramError
        from ..piping import _phases

        self.low, self.high, self.T = low, high, T
        self.P = np.geomspace(low, high, _POINTS)
        try:
            states = [_phases(th, zs, T, float(P), None) for P in self.P]
        except DiagramError as exc:
            raise Problem(exc.code, **exc.params) from exc
        self.x = np.array([s["x"] for s in states])
        self.kind = "gas" if self.x.min() == 1 else "liquid" if self.x.max() == 0 else "two_phase"
        self.columns = {}
        for name in ("rho_l", "rho_g", "mu_l", "mu_g", "sigma"):
            found = [(P, s[name]) for P, s in zip(self.P, states) if s.get(name)]
            if found:
                self.columns[name] = ([p for p, _ in found], [v for _, v in found])
        if self.kind == "two_phase":
            if set(self.columns) != {"rho_l", "rho_g", "mu_l", "mu_g", "sigma"}:
                raise Problem("missing_transport_properties", target="")
        else:
            side = "g" if self.kind == "gas" else "l"
            self.rho_curve = CubicSpline(self.P, self.columns[f"rho_{side}"][1])
            self.slope = self.rho_curve.derivative()
            self.work = self.rho_curve.antiderivative()
            self.mu_side = f"mu_{side}"

    def value(self, name: str, P: float) -> float:
        import numpy as np

        return float(np.interp(P, *self.columns[name]))

    def density(self, P: float) -> float:
        import numpy as np

        P = min(max(P, self.low), self.high)
        if self.kind != "two_phase":
            return float(self.rho_curve(P))
        x = float(np.interp(P, self.P, self.x))
        if x in (0.0, 1.0):
            return self.value("rho_g" if x else "rho_l", P)
        return 1 / (x / self.value("rho_g", P) + (1 - x) / self.value("rho_l", P))

    def potential(self, P: float) -> float:
        """∫ρ dP, continued in a straight line outside the table so that Newton's method can return."""
        inside = min(max(P, self.low), self.high)
        return float(self.work(inside)) + float(self.rho_curve(inside)) * (P - inside)


class Pipe:
    def __init__(self, row: dict[str, Any], fluid: Fluid, method: str, steps: int, rise: float, roughness: float) -> None:
        self.L, self.D = number(row, "length"), number(row, "diameter")
        self.eps, self.K = number(row, "roughness", roughness, closed=True), number(row, "loss_coefficient", 0.0, closed=True)
        if self.eps >= self.D or abs(rise) > self.L * (1 + 1e-9):
            raise Problem("pipe_geometry")
        self.one_way = choice(row, "flow_direction", ("both", "one_way"), "both") == "one_way"
        self.area, self.rise, self.fluid, self.method, self.steps = math.pi * self.D**2 / 4, rise, fluid, method, steps
        self.start = self.area * 0.5 * math.sqrt(1000 * fluid.density(math.sqrt(fluid.low * fluid.high)))

    def factor(self, m: float, mu: float) -> tuple[float, float]:
        from fluids.friction import friction_factor

        Re = max(abs(m) * self.D / (self.area * mu), 1e-3)
        return friction_factor(Re=Re, eD=self.eps / self.D), Re

    def residual(self, a: float, b: float, m: float) -> float:
        """Pa; falls with the flow, zero when the line is in balance."""
        shut = _SHUT * -m if self.one_way and m < 0 else 0.0
        if self.fluid.kind == "two_phase":
            if m >= 0:
                return self.march(a, m, self.rise) - b
            return a - self.march(b, -m, -self.rise) + shut
        middle = (a + b) / 2
        if self.fluid.kind == "gas" and a > 0 and b > 0:
            middle = 2 / 3 * (a + b - a * b / (a + b))
        rho = self.fluid.density(middle)
        flux = m / self.area
        f, _ = self.factor(m, self.fluid.value(self.fluid.mu_side, middle))
        speeding = flux**2 * math.log(self.fluid.density(a) / self.fluid.density(b)) if self.fluid.kind == "gas" else 0.0
        return (self.fluid.potential(a) - self.fluid.potential(b) - (f * self.L / self.D + self.K) * flux * abs(flux) / 2 - speeding - rho**2 * G * self.rise) / rho + shut

    def gradient(self, P: float, m: float, rise: float) -> float:
        from ..piping import _single_phase, _two_phase

        P = max(P, self.fluid.low)
        import numpy as np

        x = float(np.interp(P, self.fluid.P, self.fluid.x))
        state = {name: self.fluid.value(name, P) for name in self.fluid.columns} | {"x": x, "P": P}
        flow = max(m, 1e-9 * self.start)
        part = (_single_phase(state, flow, self.D, self.eps, self.L, rise) if x in (0.0, 1.0)
                else _two_phase(state, flow, self.D, self.eps, self.L, rise, self.method))
        return part["friction"] + part["elevation"] + self.K * (flow / self.area) ** 2 / (2 * self.fluid.density(P))

    def march(self, P: float, m: float, rise: float) -> float:
        for _ in range(self.steps):
            half = P - self.gradient(P, m, rise) / self.steps / 2
            P -= self.gradient(half, m, rise) / self.steps
        return P


class Pump:
    def __init__(self, row: dict[str, Any], fluid: Fluid, rise: float) -> None:
        self.H0, self.Q, self.H = number(row, "shutoff_head"), number(row, "rated_flow"), number(row, "rated_head")
        if self.H >= self.H0:
            raise Problem("network_pump_curve")
        if fluid.kind != "liquid":
            raise Problem("network_pump_liquid")
        self.fluid, self.rise, self.one_way = fluid, rise, True
        self.start = self.Q * fluid.density(fluid.low)

    def head(self, Q: float) -> float:
        return self.H0 - (self.H0 - self.H) * (Q / self.Q) ** 2

    def residual(self, a: float, b: float, m: float) -> float:
        rho = self.fluid.density(a)
        return a - b + rho * G * (self.head(max(m, 0.0) / rho) - self.rise) + (_SHUT * -m if m < 0 else 0.0)


def _rows(request: dict[str, Any], name: str, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    rows = request.get(name) or []
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Problem("invalid_option", option=name)
    for r in rows:
        known(r, keys)
    return rows


def pressure_network(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    known(request, ("stream", "nodes", "pipes", "pumps", "roughness", "method", "pipe_steps"))
    nodes = _rows(request, "nodes", ("name", "elevation", "pressure", "outflow"))
    pipe_rows = _rows(request, "pipes", ("name", "from", "to", "length", "diameter", "roughness", "loss_coefficient", "flow_direction"))
    pump_rows = _rows(request, "pumps", ("name", "from", "to", "shutoff_head", "rated_flow", "rated_head"))
    method, steps = choice(request, "method", METHODS, METHODS[0]), int(number(request, "pipe_steps", 10, high=100, whole=True))
    roughness = number(request, "roughness", 0.0, closed=True)
    names = [str(n.get("name") or "").strip() for n in nodes]
    if not names or "" in names or len(set(names)) != len(names) or len(nodes) > 200:
        raise Problem("network_nodes")
    index = {name: k for k, name in enumerate(names)}
    rows = pipe_rows + pump_rows
    ends = [tuple(index.get(str(r.get(end) or "").strip(), -1) for end in ("from", "to")) for r in rows]
    labels = [str(r.get("name") or k + 1) for k, r in enumerate(rows)]
    if not rows or any(-1 in e or e[0] == e[1] for e in ends) or len(rows) > 300 or len(set(labels)) != len(labels):
        raise Problem("network_pipes")
    z = [number(n, "elevation", 0.0, low=-math.inf) for n in nodes]
    given = [optional(n, "pressure") for n in nodes]
    outflow = [number(n, "outflow", 0.0, low=-math.inf) for n in nodes]
    fixed = [k for k, P in enumerate(given) if P is not None]
    if not fixed:
        raise Problem("network_no_pressure")
    if any(outflow[k] for k in fixed):
        raise Problem("network_nodes")
    reached, stack = set(fixed), list(fixed)
    while stack:
        k = stack.pop()
        for a, b in ends:
            for this, other in ((a, b), (b, a)):
                if this == k and other not in reached:
                    reached.add(other)
                    stack.append(other)
    if len(reached) != len(nodes):
        raise Problem("network_disconnected")

    results = doc.get("results") or {}
    state = (results.get("streams") or {}).get(request.get("stream"))
    if not results.get("converged") or not state or not state.get("mole_fractions"):
        raise Problem("solve_first")
    th = thermo_of(doc)
    zs, T = mole_fractions(th, state), state["temperature"]["value"]
    P_fixed = [given[k] for k in fixed]
    lift = sum(number(r, "shutoff_head") for r in pump_rows) + max(z) - min(z)
    guess = Fluid(th, zs, T, 0.5 * min(P_fixed), max(P_fixed))
    fluid = Fluid(th, zs, T, 0.05 * min(P_fixed), 1.1 * (max(P_fixed) + guess.density(max(P_fixed)) * G * lift))
    lines = [Pipe(r, fluid, method, steps, z[b] - z[a], roughness) for r, (a, b) in zip(pipe_rows, ends)]
    lines += [Pump(r, fluid, z[b] - z[a]) for r, (a, b) in zip(pump_rows, ends[len(pipe_rows):])]

    free = [k for k in range(len(nodes)) if given[k] is None]
    column = {k: len(lines) + j for j, k in enumerate(free)}
    size, count = len(lines) + len(free), len(lines)
    pressure_scale = max(max(P_fixed) - min(P_fixed), 0.01 * max(P_fixed))
    flow_scale = max([line.start for line in lines] + [abs(o) for o in outflow])

    def pressures(u: Any) -> list[float]:
        return [given[k] if given[k] is not None else float(u[column[k]]) for k in range(len(nodes))]

    def balance(u: Any) -> Any:
        P, out = pressures(u), np.zeros(size)
        for i, (line, (a, b)) in enumerate(zip(lines, ends)):
            out[i] = line.residual(P[a], P[b], float(u[i])) / pressure_scale
            for k, sign in ((a, -1), (b, 1)):
                if k in column:
                    out[column[k]] += sign * u[i] / flow_scale
        for k in free:
            out[column[k]] -= drawn * outflow[k] / flow_scale
        return out

    def jacobian(u: Any) -> Any:
        P, J = pressures(u), np.zeros((size, size))
        for i, (line, (a, b)) in enumerate(zip(lines, ends)):
            m = float(u[i])
            dm = 1e-5 * max(abs(m), 1e-4 * line.start)
            J[i, i] = min((line.residual(P[a], P[b], m + dm) - line.residual(P[a], P[b], m - dm)) / (2 * dm), -1e-9 * pressure_scale / line.start) / pressure_scale
            for k, left in ((a, True), (b, False)):
                if k in column:
                    dP = 1e-6 * max(abs(P[k]), fluid.low)
                    hi, lo = ((P[a] + dP, P[b]), (P[a] - dP, P[b])) if left else ((P[a], P[b] + dP), (P[a], P[b] - dP))
                    J[i, column[k]] = (line.residual(*hi, m) - line.residual(*lo, m)) / (2 * dP) / pressure_scale
                    J[column[k], i] = (-1 if left else 1) / flow_scale
        return J

    def newton(u: Any) -> tuple[Any, int, bool]:
        found = balance(u)
        for iteration in range(1, 201):
            try:
                step = np.linalg.solve(jacobian(u), -found)
            except np.linalg.LinAlgError as exc:
                raise Problem("network_not_converged", iterations=iteration) from exc
            share, size_now = 1.0, float(np.linalg.norm(found))
            while True:
                new = u + share * step
                trial = balance(new)
                if np.linalg.norm(trial) < size_now * (1 - 1e-4 * share) or share < 1e-3:
                    break
                share /= 2
            moved = max(float(np.max(np.abs(share * step[:count]))) / flow_scale, float(np.max(np.abs(share * step[count:]), initial=0.0)) / pressure_scale)
            u, found = new, trial
            if moved < 1e-10 or (float(np.max(np.abs(found))) < 1e-11 and iteration > 3):
                break
        return u, iteration, float(np.max(np.abs(found))) <= 1e-6

    mean = sum(P_fixed) / len(P_fixed)
    start = np.array([line.start for line in lines] + [mean + fluid.density(mean) * G * (sum(z[f] for f in fixed) / len(fixed) - z[k]) for k in free])
    drawn = 1.0
    u, iteration, solved = newton(start)
    if not solved and min((pressures(u)[k] for k in free), default=math.inf) > fluid.low * 1.0001:
        # Raise the outflows step by step: either that leads to the solution, or it shows the share from which a node has no pressure left.
        u, reached = start, None
        for drawn in (0.001, 0.003, 0.01, 0.03, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0):
            u, iteration, solved = newton(u)
            if not solved:
                break
            reached = u
        if not solved and reached is not None:
            P = pressures(reached)
            raise Problem("network_pressure_low", nodes=names[min(free, key=lambda k: P[k])])
    P, issues = pressures(u), []
    low = [names[k] for k in free if P[k] <= fluid.low * 1.0001]
    if low:
        raise Problem("network_pressure_low", nodes=", ".join(low[:5]))
    if not solved:
        raise Problem("network_not_converged", iterations=iteration)

    pipe_table, pump_table = [], []
    net = [-o for o in outflow]
    for i, (line, (a, b)) in enumerate(zip(lines, ends)):
        m = float(u[i])
        for k, sign in ((a, -1), (b, 1)):
            net[k] += sign * m
        closed = line.one_way and m < 1e-6 * line.start and P[b] - P[a] > 0
        rho = [fluid.density(P[k]) for k in (a, b)]
        if isinstance(line, Pump):
            Q = m / rho[0]
            if closed:
                issues.append(warning("network_line_shut", line=labels[i]))
            elif Q > 1.2 * line.Q * math.sqrt(line.H0 / (line.H0 - line.H)) * 0.75:
                issues.append(warning("network_pump_far_out", line=labels[i]))
            pump_table.append([labels[i], names[a], names[b], m, Q, line.head(max(Q, 0.0)), P[b] - P[a]])
            continue
        speed = [m / (line.area * r) for r in rho]
        if closed:
            issues.append(warning("network_line_shut", line=labels[i]))
        elif fluid.kind == "gas":
            fast = max(abs(v) * math.sqrt(max(float(fluid.slope(P[k])), 0.0)) for v, k in zip(speed, (a, b)))
            if fast > 1:
                raise Problem("network_choked", line=labels[i])
            if fast > 0.3:
                issues.append(warning("network_fast_gas", line=labels[i], share=round(100 * fast)))
        pipe_table.append([labels[i], names[a], names[b], m, max(speed, key=abs), P[a] - P[b], line.eps])
    imbalance = max((abs(net[k]) for k in free), default=0.0)
    node_table = [[names[k], P[k], z[k], (net[k] if k in fixed else outflow[k]), fluid.density(P[k])] for k in range(len(nodes))]
    supply = sum(max(-(net[k] if k in fixed else outflow[k]), 0.0) for k in range(len(nodes)))
    return answer(
        {"supply": q(supply, "kg/s"), "lowest_pressure": q(min(P), "Pa"), "highest_velocity": q(max((abs(r[4]) for r in pipe_table), default=0.0), "m/s"), "mass_imbalance": q(imbalance, "kg/s"),
         "temperature": q(T, "K"), "iterations": q(iteration, "1")}, issues, None,
        {"pipe_flows": {"columns": [{"key": "line", "unit": "name"}, {"key": "from", "unit": "name"}, {"key": "to", "unit": "name"}, {"key": "mass_flow", "unit": "kg/s"}, {"key": "velocity", "unit": "m/s"}, {"key": "pressure_drop", "unit": "Pa"}, {"key": "roughness", "unit": "m"}], "rows": pipe_table},
         **({"pump_points": {"columns": [{"key": "line", "unit": "name"}, {"key": "from", "unit": "name"}, {"key": "to", "unit": "name"}, {"key": "mass_flow", "unit": "kg/s"}, {"key": "volume_flow", "unit": "m3/s"}, {"key": "head", "unit": "m"}, {"key": "pressure_rise", "unit": "Pa"}], "rows": pump_table}} if pump_table else {}),
         "node_pressures": {"columns": [{"key": "node", "unit": "name"}, {"key": "pressure", "unit": "Pa"}, {"key": "elevation", "unit": "m"}, {"key": "outflow", "unit": "kg/s"}, {"key": "density", "unit": "kg/m3"}], "rows": node_table}},
        phase=fluid.kind)
