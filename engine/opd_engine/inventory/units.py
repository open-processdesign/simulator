"""Units with material and energy inventories (T471-T476, T478-T483).

Every unit holds the amounts n_i (mol) and an energy (J) of each of its parts and follows

    dn_i/dt = Σ F_in - Σ F_out + V Σ ν_ik r_k,      dU/dt (or dH/dt at constant pressure) = Σ H_in - Σ H_out + Q

A unit has one flat vector of unknowns: states (`mass` 1) and algebraic ones (`mass` 0). `view` turns them into temperatures, pressures, levels
and the fluid at every outlet; `rest` gives the right-hand sides from the flows that the plant has set. Energies contain enthalpies of formation.
"""

from __future__ import annotations

import math
from typing import Any, NamedTuple

import numpy as np

from .fluid import G, Fluid, Shape

R = 8.31446261815324


class Source(NamedTuple):
    """Fluid at an outlet."""

    z: np.ndarray
    h: float
    v: float
    T: float
    P: float
    gas: bool
    held: float  # mol of this phase in the unit; the flow stops when it runs out


class Flow(NamedTuple):
    """What a stream carries: mol/s of each component and W."""

    n: np.ndarray
    H: float


class View(NamedTuple):
    values: dict[str, float]
    out: dict[str, Source]
    parts: Any = None


class Heating:
    """Heat to the contents: a duty, and a jacket or coil with its own coolant and wall.

    `UA` (W/K) from the coolant to the contents. `flow_capacity` (W/K) of the coolant; without it the coolant stays at its inlet temperature.
    `held` (J/K) of coolant in a mixed jacket. `wall` (J/K) of metal between the two, with the resistance split evenly on both sides."""

    def __init__(self, duty: float = 0.0, UA: float = 0.0, coolant: float = 298.15, flow_capacity: float = math.inf, held: float = 0.0, wall: float = 0.0,
                 loss: float = 0.0, surroundings: float = 298.15) -> None:
        self.duty, self.UA, self.coolant, self.wc, self.held, self.wall, self.loss, self.surroundings = duty, UA, coolant, flow_capacity, held, wall, loss, surroundings
        self.size = int(held > 0) + int(wall > 0)

    def start(self, T: float) -> list[float]:
        """Steady temperatures of the coolant and the wall for contents at T."""
        if self.held and math.isfinite(self.wc):
            jacket = (self.wc * self.coolant + self.UA * T) / (self.wc + self.UA)
        else:
            jacket = self.coolant
        between = 0.5 * (jacket + T)
        if self.wall and not self.held and math.isfinite(self.wc):
            # once-through coolant against the wall: exponential approach
            share = self.wc * -math.expm1(-2 * self.UA / self.wc)
            between = (share * self.coolant + 2 * self.UA * T) / (share + 2 * self.UA)
        return ([jacket] if self.held else []) + ([between] if self.wall else [])

    def inputs(self) -> dict[str, float]:
        out = {"duty": self.duty}
        if self.UA:
            out["coolant_temperature"] = self.coolant
            if math.isfinite(self.wc):
                out["coolant_flow"] = 1.0  # of the design flow
        return out

    def stored(self, slopes: list[float]) -> float:
        """W that warms the coolant held and the wall."""
        parts = ([self.held] if self.held else []) + ([self.wall] if self.wall else [])
        return sum(c * s for c, s in zip(parts, slopes))

    def rates(self, y: np.ndarray, T: float, given: dict[str, float]) -> tuple[float, list[float], float]:
        """(heat to the contents, dT/dt of jacket and wall, heat given up by the coolant)."""
        duty, inlet = given.get("duty", self.duty), given.get("coolant_temperature", self.coolant)
        wc = given.get("coolant_flow", 1.0) * self.wc if math.isfinite(self.wc) else self.wc
        k = 0
        jacket = inlet
        if self.held:
            jacket, k = float(y[0]), 1
        lost = self.loss * (T - self.surroundings)
        if not self.UA:
            return duty - lost, [0.0] * self.size, 0.0
        other, UA = (float(y[k]), 2 * self.UA) if self.wall else (T, self.UA)
        if self.held or not math.isfinite(wc):
            passed = UA * (jacket - other)
        else:
            passed = (wc * -math.expm1(-UA / wc) if wc > 0 else 0.0) * (inlet - other)
        slopes = []
        if self.held:
            slopes.append(((wc * (inlet - jacket) if math.isfinite(wc) else 0.0) - passed) / self.held)
        inner = passed
        if self.wall:
            inner = UA * (other - T)
            slopes.append((passed - inner) / self.wall)
        return duty + inner - lost, slopes, passed


class Unit:
    """Base: `size`, `mass`, `typical` (size of the unknowns) and `tolerance` (absolute, per unit of rtol)."""

    inlets: tuple[str, ...] = ("in",)
    size: int
    mass: np.ndarray
    typical: np.ndarray

    def view(self, y: np.ndarray) -> View:
        raise NotImplementedError

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        raise NotImplementedError

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        """Called after a step: ("switch", new unknowns), ("stop", code), ("warn", code) or ("again", None)
        if the right-hand side has changed."""
        return None

    full_at = math.inf  #: share of the vessel at which the run ends

    def fullness(self, view: View) -> float:
        """How far the contents are above the end of the vessel, as a share of it; the time of the change of sign is located (T1271)."""
        return view.values["filled"] - self.full_at if self.full_at < math.inf else -1.0

    def margins(self, y: np.ndarray, view: View) -> list[float]:
        """Values that change sign where a phase appears or vanishes; the step is cut there and `check` called."""
        return []

    def pattern(self) -> tuple[np.ndarray, np.ndarray]:
        """(rows by columns of the unit that depend on each other, columns that other units see)."""
        return np.ones((self.size, self.size), dtype=bool), np.ones(self.size, dtype=bool)

    def inputs(self) -> dict[str, float]:
        """What can be moved during a run, with the starting values."""
        heat = getattr(self, "heat", None)
        return heat.inputs() if isinstance(heat, Heating) else {}

    def own_flows(self, view: View) -> dict[str, float]:
        """Outlet flows (mol/s) that the unit sets itself."""
        return {}

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        """mol of each component and J held, for the balances."""
        raise NotImplementedError

    #: W put in from outside in the last call of `rest`
    heat_in = 0.0

    def made(self, view: View) -> np.ndarray | float:
        """mol/s of each component made by reactions."""
        return 0.0


def total(flows: dict[str, Flow], nc: int) -> Flow:
    n, H = np.zeros(nc), 0.0
    for f in flows.values():
        n, H = n + f.n, H + f.H
    return Flow(n, H)


class Reactions:
    def __init__(self, laws: list[Any], phase: str = "liquid", catalyst: float = 0.0) -> None:
        self.laws, self.phase, self.catalyst = laws, phase, catalyst
        self.nu = np.array([law.stoichiometry for law in laws]) if laws else None

    def made(self, T: float, P: float, z: np.ndarray, v: float, volume: float) -> np.ndarray | float:
        """mol/s of each component made in `volume` of the phase."""
        if not self.laws or volume <= 0:
            return 0.0
        from ..adapters.kinetics import rates

        return volume * (np.array(rates(self.laws, T, P, z.tolist(), v, self.catalyst)) @ self.nu)


NONE = Reactions([])


class Vessel(Unit):
    """Closed vessel of fixed volume: the pressure follows from its contents (T472, T473, T481). Vapour and liquid are in equilibrium at one
    temperature; the vessel may also hold vapour only.

    Unknowns: n_i, U, coolant and wall | T, P, v_i (mol of each component in the vapour)."""

    full_at = 0.999  # the relations of a gas space end with it

    supersaturation = 1e-4  # of a vapour before drops form
    trace = 1e-7  # share of the moles below which the liquid is gone

    def __init__(self, fluid: Fluid, shape: Shape, heating: Heating | None = None, reactions: Reactions = NONE, metal: float = 0.0, inlets: tuple[str, ...] = ("in",)) -> None:
        self.f, self.shape, self.heat, self.react, self.metal, self.inlets = fluid, shape, heating or Heating(), reactions, metal, inlets
        nc, k = fluid.nc, self.heat.size
        self.k = nc + 1 + k  # first algebraic unknown
        self.size = self.k + 2 + nc
        self.mass = np.array([1.0] * self.k + [0.0] * (nc + 2))
        self.two = True

    def start(self, T: float, P: float, z: np.ndarray, level: float | None = None, phases: tuple[np.ndarray, np.ndarray] | None = None) -> np.ndarray:
        """Contents at T and P: vapour and liquid of the flash of `z` with the given share of the height filled, or vapour only. `phases` gives x and y,
        as a pure component needs, whose two phases T and P do not tell apart."""
        nc, V = self.f.nc, self.shape.volume
        beta, x, y = (0.5, *phases) if phases else self.f.split(T, P, z)
        if level is not None and beta < 1:
            if self.shape.table is None:
                liquid = level * V
            else:
                from scipy.optimize import brentq

                liquid = float(brentq(lambda u: self.shape.level(u) - level * self.shape.height, 0, V)) if 0 < level < 1 else level * V
            if beta == 0:  # a liquid at its boiling point has the vapour it would form above it
                a = self.f.liquid(T, P, x).lnphi
                for _ in range(20):
                    y = x * np.exp(a - self.f.vapour(T, P, y).lnphi)
                    y = y / y.sum()
            l, g = self.f.liquid(T, P, x), self.f.vapour(T, P, y)
            L, W = liquid / l.v, (V - liquid) / g.v
            n, v = L * x + W * y, W * y
            U = L * l.h + W * g.h - P * V
            self.two = True
        else:
            g = self.f.vapour(T, P, z)
            n = V / g.v * z
            v, U, self.two = n, V / g.v * g.h - P * V, False
        self._sizes(n, T, P)
        return np.concatenate([n, [U + self.metal * T], self.heat.start(T), [T, P], v])

    def _sizes(self, n: np.ndarray, T: float, P: float) -> None:
        N = float(n.sum())
        self.N, self.E = N, N * R * T
        k = self.heat.size
        self.typical = np.concatenate([np.full(self.f.nc, N), [30 * self.E], [300.0] * k, [300.0, P], np.full(self.f.nc, N)])

    def view(self, y: np.ndarray) -> View:
        nc, k = self.f.nc, self.k
        n, T, P = np.maximum(y[:nc], 0.0), float(y[k]), float(y[k + 1])
        if not (T > 1 and P > 1e-3):
            raise ValueError("state")
        v = np.minimum(np.maximum(y[k + 2:], 0.0), n) if self.two else n
        W, l = float(v.sum()), n - v
        L = float(l.sum())
        yv = v / W if W > 1e-200 else n / n.sum()
        gas = self.f.vapour(T, P, yv)
        values, out = {"temperature": T, "pressure": P, "volume": 0.0, "level": 0.0}, {}
        liquid = None
        if self.two and L > 0:
            x = l / L
            liquid = self.f.liquid(T, P, x)
            values["volume"] = L * liquid.v
            values["level"] = self.shape.level(L * liquid.v)
            out["liquid"] = Source(x, liquid.h, liquid.v, T, P + G * self.f.molar_mass(x) / liquid.v * values["level"], False, L)
        else:
            out["liquid"] = Source(yv, gas.h, gas.v, T, P, False, 0.0)
        values["filled"] = values["volume"] / self.shape.volume
        out["vapor"] = Source(yv, gas.h, gas.v, T, P, True, W)
        out["out"] = out[self.react.phase if self.react.phase == "liquid" else "vapor"]
        return View(values, out, (n, l, L, liquid, v, W, gas))

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        nc, k = self.f.nc, self.k
        n, l, L, liquid, v, W, gas = view.parts
        T, P, V = view.values["temperature"], view.values["pressure"], self.shape.volume
        d = np.empty(self.size)
        flow = total(came, nc)
        Q, slopes, _ = self.heat.rates(y[nc + 1:k], T, given)
        self.heat_in = Q + self.heat.stored(slopes)
        dn, dU = flow.n.copy(), flow.H + Q
        for port, F in left.items():
            dn -= F * view.out[port].z
            dU -= F * view.out[port].h
        if self.react.laws:
            dn += self.made(view)
        d[:nc], d[nc], d[nc + 1:k] = dn, dU, slopes
        held = W * gas.h + (L * liquid.h if liquid else 0.0)
        space = W * gas.v + (L * liquid.v if liquid else 0.0)
        d[k] = (held - P * V + self.metal * T - y[nc]) / self.E
        d[k + 1] = space / V - 1
        if self.two and liquid is not None:
            K = np.exp(liquid.lnphi - gas.lnphi)
            d[k + 2:] = (n * K * W / (L + K * W) - y[k + 2:]) / self.N
        else:
            d[k + 2:] = (n - y[k + 2:]) / self.N
        return d

    def made(self, view: View) -> np.ndarray:
        n, l, L, liquid, v, W, gas = view.parts
        T, P = view.values["temperature"], view.values["pressure"]
        if self.react.phase == "liquid":
            return self.react.made(T, P, view.out["liquid"].z, liquid.v, L * liquid.v) if liquid else np.zeros(self.f.nc)
        return self.react.made(T, P, view.out["vapor"].z, gas.v, W * gas.v)

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        n, l, L, liquid, v, W, gas = view.parts
        T, P = view.values["temperature"], view.values["pressure"]
        if self.fullness(view) > -1e-6:
            return "stop", "inventory_full"
        N = float(n.sum())
        if self.two and (y[:self.f.nc] - y[self.k + 2:]).sum() < 1.01 * self.trace * N:
            self.two = False
            new = y.copy()
            new[self.k + 2:] = n
            return "switch", new
        if not self.two and self.margins(y, view)[0] <= 1e-9:
            beta, x, w = self.f.split(T, P, n / N)
            if 0 < beta < 1:
                self.two = True
                new = y.copy()
                new[self.k + 2:] = beta * N * w
                return "switch", new
        return None

    def margins(self, y: np.ndarray, view: View) -> list[float]:
        nc = self.f.nc
        if self.two:
            return [float((y[:nc] - y[self.k + 2:]).sum() / y[:nc].sum()) - self.trace]
        return [1 + self.supersaturation - self.f.dew_sum(view.values["temperature"], view.values["pressure"], view.out["vapor"].z)]

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        return y[:self.f.nc], self._energy(y)

    def _energy(self, y: np.ndarray) -> float:
        nc, heat = self.f.nc, self.heat
        E, k = float(y[nc]), nc + 1
        if heat.held:
            E, k = E + heat.held * float(y[k]), k + 1
        return E + (heat.wall * float(y[k]) if heat.wall else 0.0)


class Tank(Unit):
    """Liquid at a fixed pressure with a free surface: storage tank and stirred reactor (T474, T475). The volume follows from the contents.

    Unknowns: n_i, H, coolant and wall | T."""

    full_at = 1.0

    kind = "liquid"

    def __init__(self, fluid: Fluid, shape: Shape, P: float, heating: Heating | None = None, reactions: Reactions = NONE, metal: float = 0.0, inlets: tuple[str, ...] = ("in",)) -> None:
        self.f, self.shape, self.P, self.heat, self.react, self.metal, self.inlets = fluid, shape, P, heating or Heating(), reactions, metal, inlets
        self.k = fluid.nc + 1 + self.heat.size
        self.size = self.k + 1
        self.mass = np.array([1.0] * self.k + [0.0])
        self.warned = False

    def start(self, T: float, z: np.ndarray, volume: float) -> np.ndarray:
        l = self.f.liquid(T, self.P, z)
        N = volume / l.v
        self.N, self.E = N, N * R * T
        self.typical = np.concatenate([np.full(self.f.nc, N), [30 * self.E], [300.0] * self.heat.size, [300.0]])
        return np.concatenate([N * z, [N * l.h + self.metal * T], self.heat.start(T), [T]])

    def view(self, y: np.ndarray) -> View:
        n, T = np.maximum(y[:self.f.nc], 0.0), float(y[-1])
        N = float(n.sum())
        if not (T > 1 and N > 0):
            raise ValueError("state")
        x = n / N
        l = self.f.phase("liquid", T, self.P, x)
        volume = N * l.v
        level = self.shape.level(volume)
        source = Source(x, l.h, l.v, T, self.P + G * self.f.molar_mass(x) / l.v * level, False, N - 1e-5 * self.N)  # a film stays, so that an empty tank keeps a temperature
        return View({"temperature": T, "pressure": self.P, "volume": volume, "level": level, "filled": volume / self.shape.volume}, {"out": source, "liquid": source}, (N, l))

    def made(self, view: View) -> np.ndarray:
        N, l = view.parts
        return self.react.made(view.values["temperature"], self.P, view.out["out"].z, l.v, N * l.v)

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        nc, T = self.f.nc, view.values["temperature"]
        N, l = view.parts
        flow = total(came, nc)
        Q, slopes, _ = self.heat.rates(y[nc + 1:self.k], T, given)
        self.heat_in = Q + self.heat.stored(slopes)
        out = sum(left.values())
        d = np.empty(self.size)
        d[:nc] = flow.n - out * y[:nc] / N  # see Line.rest
        if self.react.laws:
            d[:nc] += self.made(view)
        d[nc], d[nc + 1:self.k] = flow.H - out * l.h + Q, slopes
        d[-1] = (N * l.h + self.metal * T - y[nc]) / self.E
        return d

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        if self.fullness(view) > -1e-6:
            return "stop", "inventory_full"
        if not self.warned and self.f.bubble_sum(view.values["temperature"], self.P, view.out["out"].z) > 1 + 1e-6:
            self.warned = True
            return "warn", "inventory_boils"
        return None

    content = Vessel.content
    _energy = Vessel._energy


class Line(Unit):
    """Fluid in plug flow through `cells` mixed cells of fixed volume at a fixed pressure: tubular reactor, transport line and one side of an
    exchanger (T476, T478, T486). A cell passes on what does not fit, V_k = V/N, so the outlet flow follows the density and the reactions. N mixed
    cells spread a front like an axial Péclet number of about 2N.

    Unknowns: for each cell n_i, H | T."""

    def __init__(self, fluid: Fluid, volume: float, P_in: float, P_out: float, phase: str, cells: int = 20, reactions: Reactions = NONE, UA: float = 0.0, coolant: float = 298.15,
                 duty: float = 0.0, metal: float = 0.0) -> None:
        self.f, self.V, self.phase, self.cells, self.react, self.UA, self.coolant, self.duty, self.metal = fluid, volume, phase, cells, reactions, UA, coolant, duty, metal
        self.P = P_in + (P_out - P_in) * (np.arange(cells) + 1) / cells
        self.width = fluid.nc + 2
        self.shares = np.full(cells, 1 / cells)  # of the duty
        self.size = cells * self.width
        self.mass = np.tile([1.0] * (fluid.nc + 1) + [0.0], cells)
        self.warned = False

    def start(self, came: Flow, T: float, held: bool = False) -> np.ndarray:
        """Steady profile for the given inlet, cell by cell. With `held` every cell stays at `T` and the heat for that becomes the duty of the cells."""
        from scipy.optimize import root

        nc, each = self.f.nc, self.V / self.cells
        F, H, rows, sizes = came.n.copy(), came.H, [], []
        F0 = float(F.sum())
        flows0, heats = [], []
        for k in range(self.cells):
            P = float(self.P[k])

            def rest(u: np.ndarray) -> np.ndarray:
                out = np.maximum(u[:nc], 0.0) * F0
                Tk = T if held else float(u[nc]) * 300
                z = out / out.sum()
                p = self.f.phase(self.phase, Tk, P, z)
                made = self.react.made(Tk, P, z, p.v, each)
                Q = (float(u[nc]) - 1) * F0 * R * 300 if held else self.UA / self.cells * (self.coolant - Tk) + self.duty / self.cells
                return np.concatenate([(F + made - out) / F0 - (u[:nc] - out / F0), [(H + Q - out.sum() * p.h) / (F0 * R * 300)]])

            sol = root(rest, np.concatenate([F / F0, [1.0 if held else T / 300]]), method="hybr", tol=1e-12)
            if not sol.success and np.max(abs(sol.fun)) > 1e-8:
                raise ValueError("steady")
            F = np.maximum(sol.x[:nc], 0.0) * F0
            if held:
                heats.append((float(sol.x[nc]) - 1) * F0 * R * 300)
            else:
                T = float(sol.x[nc]) * 300
            z = F / F.sum()
            p = self.f.phase(self.phase, T, P, z)
            H = float(F.sum()) * p.h
            N = each / p.v
            flows0.append(float(F.sum()))
            rows.append(np.concatenate([N * z, [N * p.h + self.metal / self.cells * T, T]]))
            sizes.append(np.concatenate([np.full(nc, N), [30 * N * R * T, 300.0]]))
        self.flow0 = np.array(flows0)
        if held:
            self.duty = sum(heats)
            self.shares = np.array(heats) / self.duty if self.duty else self.shares
        self.typical = np.concatenate(sizes)
        self.E = self.typical.reshape(self.cells, -1)[:, nc] / 30
        self.residence = float(self.typical.reshape(self.cells, -1)[:, 0].sum()) / F0
        return np.concatenate(rows)

    def view(self, y: np.ndarray) -> View:
        rows = y.reshape(self.cells, self.width)
        nc = self.f.nc
        sources, parts = [], []
        for k, row in enumerate(rows):
            n, T = np.maximum(row[:nc], 0.0), float(row[-1])
            N = float(n.sum())
            if not (T > 1 and N > 0):
                raise ValueError("state")
            key = row.tobytes()
            known = self._cells.get(k) if hasattr(self, "_cells") else None
            if known and known[0] == key:
                sources.append(known[1])
                parts.append(known[2])
                continue
            z = n / N
            p = self.f.phase(self.phase, T, float(self.P[k]), z)
            source = Source(z, p.h, p.v, T, float(self.P[k]), self.phase != "liquid", N)
            sources.append(source)
            parts.append((N, p))
            if not hasattr(self, "_cells"):
                self._cells: dict[int, Any] = {}
            self._cells[k] = (key, source, parts[-1])
        last = sources[-1]
        return View({"temperature": last.T, "pressure": last.P}, {"out": last}, (rows, sources, parts))

    def passed(self, view: View) -> np.ndarray:
        """mol/s out of every cell: the steady flow scaled by how full the cell is, with a stiffness of 1/200 of the residence time."""
        each = self.V / self.cells
        return np.array([F0 * max(1 + 200 * (N * p.v / each - 1), 0.0) for F0, (N, p) in zip(self.flow0, view.parts[2])])

    def inputs(self) -> dict[str, float]:
        return {"duty": self.duty} | ({"coolant_temperature": self.coolant} if self.UA else {})

    def own_flows(self, view: View) -> dict[str, float]:
        N, p = view.parts[2][-1]
        return {"out": float(self.flow0[-1]) * max(1 + 200 * (N * p.v * self.cells / self.V - 1), 0.0)}

    def heat(self, k: int, T: float, given: dict[str, float]) -> float:
        return self.UA / self.cells * (given.get("coolant_temperature", self.coolant) - T) + given.get("duty", self.duty) * float(self.shares[k])

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float], heats: np.ndarray | None = None) -> np.ndarray:
        nc, each = self.f.nc, self.V / self.cells
        rows, sources, parts = view.parts
        flow = total(came, nc)
        F, H = flow.n, flow.H
        out = self.passed(view)
        self.heat_in = float(np.sum(heats)) if heats is not None else sum(self.heat(k, s.T, given) for k, s in enumerate(sources))
        d = np.empty((self.cells, self.width))
        for k, (s, (N, p)) in enumerate(zip(sources, parts)):
            Q = float(heats[k]) if heats is not None else self.heat(k, s.T, given)
            leaves = out[k] * rows[k, :nc] / N  # as counted, also a trace just below 0: cutting it off here would put a bend in the equations
            d[k, :nc] = F - leaves
            if self.react.laws:
                d[k, :nc] += self.react.made(s.T, s.P, s.z, p.v, each)
            d[k, nc] = H + Q - out[k] * p.h
            d[k, -1] = (N * p.h + self.metal / self.cells * s.T - rows[k, nc]) / self.E[k]
            F, H = leaves, out[k] * p.h
        return d.ravel()

    def made(self, view: View) -> np.ndarray:
        each = self.V / self.cells
        return sum((np.asarray(self.react.made(s.T, s.P, s.z, p.v, each)) for s, (_, p) in zip(view.parts[1], view.parts[2])), np.zeros(self.f.nc))

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        if self.warned:
            return None
        for s in view.parts[1]:
            total_ = self.f.bubble_sum(s.T, s.P, s.z) if self.phase == "liquid" else 0.0
            if total_ > 1 + 1e-6 or (self.phase != "liquid" and self.f.split(s.T, s.P, s.z)[0] < 1 - 1e-5 and s.T < float(np.max(self.f._Tc))):
                self.warned = True
                return "warn", "inventory_boils" if self.phase == "liquid" else "inventory_condenses"
        return None

    def pattern(self) -> tuple[np.ndarray, np.ndarray]:
        cells = np.eye(self.cells, dtype=bool) | np.eye(self.cells, k=-1, dtype=bool)
        seen = np.zeros(self.size, dtype=bool)
        seen[-self.width:] = True
        return np.kron(cells, np.ones((self.width, self.width), dtype=bool)), seen

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        rows = y.reshape(self.cells, self.width)
        return rows[:, :self.f.nc].sum(axis=0), float(rows[:, self.f.nc].sum())


class Exchanger(Unit):
    """Two streams in plug flow with a metal wall between them (T478): cells of both sides, and the wall temperature of each cell.

    UA (W/K) from fluid to fluid; `split` is the share of the resistance on the hot side. Unknowns: hot line, cold line | wall."""

    inlets = ("hot_in", "cold_in")

    def __init__(self, fluid: Fluid, hot: Line, cold: Line, UA: float, wall: float, counter: bool = True, split: float = 0.5, loss: float = 0.0) -> None:
        self.f, self.hot, self.cold, self.UA, self.wall, self.counter, self.split = fluid, hot, cold, UA, wall, counter, split
        self.cells = hot.cells
        self.size = hot.size + cold.size + self.cells
        self.mass = np.concatenate([hot.mass, cold.mass, np.ones(self.cells)])

    def start(self, came: dict[str, Flow], T: dict[str, float], target: float) -> np.ndarray:
        """Steady state in which the hot side leaves at `target`; UA is adapted to the cells (T490)."""
        from scipy.optimize import brentq

        from .dae import consistent

        first = [side.start(came[port], T[port]) for side, port in ((self.hot, "hot_in"), (self.cold, "cold_in"))]
        self.E = np.concatenate([self.hot.E, self.cold.E])
        self.typical = np.concatenate([self.hot.typical, self.cold.typical, np.full(self.cells, 300.0)])
        y = np.concatenate([*first, np.full(self.cells, 0.5 * (T["hot_in"] + T["cold_in"]))])
        found = {"y": y}

        def miss(log: float) -> float:
            self.UA = math.exp(log)

            def f(_: float, v: np.ndarray) -> np.ndarray:
                return self.rest(v, self.view(v), came, {}, {}) / self._units()

            found["y"] = consistent(f, 0.0, found["y"], np.zeros(self.size), self.typical, tol=1e-9)
            return self.view(found["y"]).values["hot_temperature"] - target

        low = high = math.log(self.UA)
        a = b = miss(low)
        while a * b > 0:
            if a < 0:  # too cold: less area
                low -= 0.2
                a = miss(low)
            else:
                high += 0.2
                b = miss(high)
            if high - low > 6:
                raise ValueError("steady")
            if a * b > 0:
                low, high, a, b = (low, low, a, a) if a < 0 else (high, high, b, b)
        if a * b < 0:
            miss(brentq(miss, low, high, xtol=1e-9))
        return found["y"]

    def _units(self) -> np.ndarray:
        parts = []
        for side in (self.hot, self.cold):
            parts.append(np.tile(np.concatenate([np.full(self.f.nc, side.flow0[0]), [side.flow0[0] * R * 300, 1.0]]), self.cells))
        return np.concatenate([*parts, np.full(self.cells, max(self.UA, 1.0) / max(self.wall, 1e-9))])

    def _parts(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        a = self.hot.size
        return y[:a], y[a:a + self.cold.size], y[a + self.cold.size:]

    def view(self, y: np.ndarray) -> View:
        one, two, wall = self._parts(y)
        hot, cold = self.hot.view(one), self.cold.view(two)
        values = {"hot_temperature": hot.values["temperature"], "cold_temperature": cold.values["temperature"], "wall_temperature": float(wall.mean()),
                  "temperature": hot.values["temperature"], "pressure": hot.values["pressure"]}
        heat = self._heats(hot, cold, wall)
        values["duty"] = float(heat[1].sum())
        return View(values, {"hot_out": hot.out["out"], "cold_out": cold.out["out"]}, (hot, cold, wall, heat))

    def pattern(self) -> tuple[np.ndarray, np.ndarray]:
        out, seen = np.zeros((self.size, self.size), dtype=bool), np.zeros(self.size, dtype=bool)
        at = 0
        for side, reverse in ((self.hot, False), (self.cold, self.counter)):
            own, last = side.pattern()
            part = slice(at, at + side.size)
            out[part, part], seen[part] = own, last
            for k in range(self.cells):
                wall = self.size - self.cells + (self.cells - 1 - k if reverse else k)
                cell = slice(at + k * side.width, at + (k + 1) * side.width)
                out[wall, cell] = out[cell, wall] = True
            at += side.size
        out[at:, at:] = np.eye(self.cells, dtype=bool)
        return out, seen

    def _heats(self, hot: View, cold: View, wall: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """W taken from the hot side and given to the cold side, by wall cell (the hot side runs from cell 0 up)."""
        Th = np.array([s.T for s in hot.parts[1]])
        Tc = np.array([s.T for s in cold.parts[1]])
        if self.counter:
            Tc = Tc[::-1]
        each = self.UA / self.cells
        return each / self.split * (Th - wall), each / (1 - self.split) * (wall - Tc)

    def own_flows(self, view: View) -> dict[str, float]:
        return {"hot_out": self.hot.own_flows(view.parts[0])["out"], "cold_out": self.cold.own_flows(view.parts[1])["out"]}

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        hot, cold, wall, (given_up, taken) = view.parts
        one, two, _ = self._parts(y)
        return np.concatenate([
            self.hot.rest(one, hot, {"in": came["hot_in"]}, {}, {}, -given_up),
            self.cold.rest(two, cold, {"in": came["cold_in"]}, {}, {}, taken[::-1] if self.counter else taken),
            (given_up - taken) / (self.wall / self.cells)])

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        return self.hot.check(y, view.parts[0]) or self.cold.check(y, view.parts[1])

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        one, two, wall = self._parts(y)
        a, b = self.hot.content(one), self.cold.content(two)
        return a[0] + b[0], a[1] + b[1] + self.wall * float(wall.mean())


class TransferVessel(Vessel):
    """Closed vessel whose vapour and liquid have their own temperature and exchange material and heat at a finite rate (T483):

        N_i = kA (K_i x_i - y_i) mol/s from liquid to vapour,      q = hA (T_L - T_V)

    with K at the liquid's temperature. For large kA and hA it becomes `Vessel`. What crosses carries the enthalpy of the component as a vapour at T_L.

    Unknowns: l_i, v_i, U_L, U_V | T_L, T_V, P. Reactions and heating act on the liquid."""

    def __init__(self, fluid: Fluid, shape: Shape, kA: float, hA: float, heating: Heating | None = None, reactions: Reactions = NONE, inlets: tuple[str, ...] = ("in",), vapour_inlets: tuple[str, ...] = ()) -> None:
        self.f, self.shape, self.kA, self.hA, self.heat, self.react, self.inlets, self.above = fluid, shape, kA, hA, heating or Heating(), reactions, inlets, vapour_inlets
        self.k = 2 * fluid.nc + 2 + self.heat.size
        self.size = self.k + 3
        self.mass = np.array([1.0] * self.k + [0.0] * 3)
        self.two, self.metal = True, 0.0

    def start(self, T: float, P: float, z: np.ndarray, level: float | None = 0.5, phases: tuple[np.ndarray, np.ndarray] | None = None) -> np.ndarray:
        nc, one = self.f.nc, Vessel(self.f, self.shape, self.heat)
        y = one.start(T, P, z, level, phases)
        n, l, L, liquid, v, W, gas = one.view(y).parts
        if liquid is None:
            raise ValueError("no liquid")
        self.N, self.E = one.N, one.E
        self.typical = np.concatenate([np.full(2 * nc, self.N), [30 * self.E] * 2, [300.0] * self.heat.size, [300.0, 300.0, P]])
        return np.concatenate([l, v, [L * (liquid.h - P * liquid.v), W * (gas.h - P * gas.v)], self.heat.start(T), [T, T, P]])

    def view(self, y: np.ndarray) -> View:
        nc = self.f.nc
        l, v = np.maximum(y[:nc], 0.0), np.maximum(y[nc:2 * nc], 0.0)
        TL, TV, P = (float(u) for u in y[self.k:])
        L, W = float(l.sum()), float(v.sum())
        if not (min(TL, TV) > 1 and P > 1e-3 and L > 0 and W > 0):
            raise ValueError("state")
        x, w = l / L, v / W
        liquid, gas = self.f.liquid(TL, P, x), self.f.vapour(TV, P, w)
        level = self.shape.level(L * liquid.v)
        out = {"liquid": Source(x, liquid.h, liquid.v, TL, P + G * self.f.molar_mass(x) / liquid.v * level, False, L), "vapor": Source(w, gas.h, gas.v, TV, P, True, W)}
        out["out"] = out["liquid"]
        values = {"temperature": TL, "vapour_temperature": TV, "pressure": P, "volume": L * liquid.v, "level": level, "filled": L * liquid.v / self.shape.volume}
        return View(values, out, (l + v, l, L, liquid, v, W, gas))

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        nc, k = self.f.nc, self.k
        n, l, L, liquid, v, W, gas = view.parts
        TL, TV, P, V = view.values["temperature"], view.values["vapour_temperature"], view.values["pressure"], self.shape.volume
        x, w = view.out["liquid"].z, view.out["vapor"].z
        K = np.exp(liquid.lnphi - self.f.vapour(TL, P, w).lnphi)
        N = self.kA * (K * x - w)
        crossed = float(N @ self._pure(TL)) + self.hA * (TL - TV)
        Q, slopes, _ = self.heat.rates(y[2 * nc + 2:k], TL, given)
        self.heat_in = Q + self.heat.stored(slopes)
        d = np.empty(self.size)
        d[:nc], d[nc:2 * nc], d[2 * nc], d[2 * nc + 1] = -N, N, Q - crossed, crossed
        for port, flow in came.items():
            j = int(port in self.above)
            d[j * nc:(j + 1) * nc] += flow.n
            d[2 * nc + j] += flow.H
        for port, F in left.items():
            j = int(port == "vapor")
            d[j * nc:(j + 1) * nc] -= F * view.out[port].z
            d[2 * nc + j] -= F * view.out[port].h
        d[:nc] += self.made(view)
        # each phase does work on the other when the surface moves; with a common pressure it only shifts P dV between the two energies
        rise = self._swelling(d, view)
        d[2 * nc] -= P * rise
        d[2 * nc + 1] += P * rise
        d[2 * nc + 2:k] = slopes
        d[k] = (L * (liquid.h - P * liquid.v) - y[2 * nc]) / self.E
        d[k + 1] = (W * (gas.h - P * gas.v) - y[2 * nc + 1]) / self.E
        d[k + 2] = (L * liquid.v + W * gas.v) / V - 1
        return d

    def _pure(self, T: float) -> np.ndarray:
        """Ideal-gas enthalpies of the components, J/mol, on the zero of `Fluid`."""
        return np.array([cp.T_dependent_property_integral(298.15, T) for cp in self.f.th.props.HeatCapacityGases]) + self.f.Hf

    def _swelling(self, d: np.ndarray, view: View) -> float:
        """dV/dt of the liquid from the material that enters it; its thermal expansion is left out, which moves heat between the phases but creates none."""
        return float(d[:self.f.nc].sum()) * view.parts[3].v

    def made(self, view: View) -> np.ndarray:
        n, l, L, liquid, v, W, gas = view.parts
        return np.zeros(self.f.nc) + self.react.made(view.values["temperature"], view.values["pressure"], view.out["liquid"].z, liquid.v, L * liquid.v)

    def margins(self, y: np.ndarray, view: View) -> list[float]:
        return []

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        if self.fullness(view) > -1e-6:
            return "stop", "inventory_full"
        return ("stop", "inventory_dry") if view.values["filled"] < 1e-6 else None

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        nc = self.f.nc
        E, k = float(y[2 * nc] + y[2 * nc + 1]), 2 * nc + 2
        if self.heat.held:
            E, k = E + self.heat.held * float(y[k]), k + 1
        return y[:nc] + y[nc:2 * nc], E + (self.heat.wall * float(y[k]) if self.heat.wall else 0.0)
