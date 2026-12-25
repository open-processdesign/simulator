"""Recycle handling for the sequential-modular reference engine (T08).

Two parts, both engine-independent:

1. **Solve plan.** Units are grouped into strongly connected components (Tarjan, 1972).
   The components are solved in topological order. A component with more than one unit
   (or a unit feeding itself) is a recycle loop: some of its streams are *torn* and
   converged iteratively. Tear streams are the back edges of a depth-first search that
   starts at the loop's entry units (those fed from outside the loop), so chosen that the
   feeds reach the loop on the first pass, which breaks every cycle (Westerberg, Hutchison,
   Motard and Winter, *Process Flowsheeting*, Cambridge University Press, 1979, ch. 3).

2. **Convergence.** Successive substitution x ← g(x), optionally accelerated with the
   bounded Wegstein method (J. H. Wegstein, "Accelerating convergence of iterative
   processes", *Communications of the ACM* 1(6):9–13, 1958), applied element-wise:

       s = (g_k − g_{k−1}) / (x_k − x_{k−1}),   q = s / (s − 1),   q ∈ [q_min, q_max]
       x_{k+1} = q·x_k + (1 − q)·g_k

   with q_min = −5, q_max = 0 as commonly used in process simulators (Seider, Seader,
   Lewin and Widagdo, *Product and Process Design Principles*, 3rd ed., Wiley, 2009,
   §5.4). The first two iterations are plain substitution.

   Two quasi-Newton and Newton methods solve f(x) = g(x) − x = 0 on all tear variables at
   once (T290), so they also follow the coupling between components and streams:

   - **Broyden** (C. G. Broyden, "A class of methods for solving nonlinear simultaneous
     equations", *Mathematics of Computation* 19:577–593, 1965; the "good" update of the
     inverse Jacobian H with the Sherman–Morrison formula, as in Westerberg et al. 1979,
     ch. 4):

         x_{k+1} = x_k − H_k f_k,   H_0 = −I (so the first step is substitution)
         H_{k+1} = H_k + (Δx − H_k Δf) Δxᵀ H_k / (Δxᵀ H_k Δf)

   - **Newton** with a forward-difference Jacobian J = ∂g/∂x − I: one extra pass through
     the loop per tear variable and iteration, then J Δx = −f by Gaussian elimination
     with partial pivoting.

   Both work on variables scaled by their size at the start, since flows, enthalpy flows
   and pressures differ by many orders of magnitude.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------- solve plan

@dataclass
class Block:
    """Units solved together: one unit, or a recycle loop with its tear streams."""

    units: list[str]
    tears: list[str] = field(default_factory=list)

    @property
    def is_loop(self) -> bool:
        return bool(self.tears)


@dataclass(frozen=True)
class Edge:
    stream: str
    source: str
    target: str


def _strongly_connected(nodes: list[str], succ: dict[str, list[str]]) -> list[list[str]]:
    """Tarjan's algorithm (iterative). Returns components in reverse topological order."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0

    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(succ[root]))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter
                    counter += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(succ[nxt])))
                    advanced = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                result.append(comp)
    return result


def _order_without(units: list[str], edges: list[Edge], removed: set[str]) -> list[str]:
    """Topological order of `units` using `edges` minus the `removed` streams (Kahn)."""
    inside = set(units)
    indeg = {u: 0 for u in units}
    succ: dict[str, list[str]] = {u: [] for u in units}
    for e in edges:
        if e.stream in removed or e.source not in inside or e.target not in inside:
            continue
        succ[e.source].append(e.target)
        indeg[e.target] += 1
    ready = [u for u in units if indeg[u] == 0]
    order: list[str] = []
    while ready:
        u = ready.pop(0)
        order.append(u)
        for v in succ[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    return order


def with_start(streams: Iterable[Any]) -> set[str]:
    """The streams whose state is given in full, which is a starting value where a unit makes the stream."""
    return {s.id for s in streams if s.state and s.state.temperature and s.state.pressure and s.state.molar_flow and s.state.mole_fractions}


def solve_plan(units: list[str], edges: list[Edge], guessed: Collection[str] = ()) -> list[Block]:
    """Blocks in solve order. `units` keeps document order, used to break ties; `guessed` are the streams with starting values."""
    position = {u: k for k, u in enumerate(units)}
    succ: dict[str, list[str]] = {u: [] for u in units}
    for e in edges:
        if e.source in succ and e.target in succ:
            succ[e.source].append(e.target)

    blocks: list[Block] = []
    for comp in reversed(_strongly_connected(units, succ)):
        comp.sort(key=position.__getitem__)
        members = set(comp)
        internal = [e for e in edges if e.source in members and e.target in members]
        if len(comp) == 1 and not internal:
            blocks.append(Block(comp))
            continue
        blocks.append(_loop(comp, internal, edges, guessed))
    return blocks


def _loop(comp: list[str], internal: list[Edge], edges: list[Edge], guessed: Collection[str] = ()) -> Block:
    """The plan of one loop: the search starts at each entry unit in turn and the best plan is kept.

    A tear stream is empty on the first pass. A search that starts at the second of two feeds can tear the
    stream that brings the first feed in, and then a column downstream gets nothing at all (T1041). So, after the
    number of tears, the plan in which the feeds reach the most units on the first pass wins; document order only
    breaks ties. Streams with starting values are the tears if they open the loop and are not more than needed (D498)."""
    members = set(comp)
    fed: dict[str, set[str]] = {u: set() for u in comp}
    for e in edges:
        if e.target in members and e.source not in members:
            fed[e.target].add(e.stream)
    entries = [u for u in comp if fed[u]]
    best: tuple[tuple[int, int], Block] | None = None
    for first in entries or comp[:1]:
        tears = _tear_streams(comp, internal, [first] + [u for u in entries if u != first])
        order = _order_without(comp, internal, set(tears))
        reached = {u: set(feeds) for u, feeds in fed.items()}
        for unit in order:
            for e in internal:
                if e.source == unit and e.stream not in tears:
                    reached[e.target] |= reached[unit]
        cost = (len(tears), -sum(map(len, reached.values())))
        if best is None or cost < best[0]:
            best = cost, Block(order, tears)
    assert best is not None
    given = [e.stream for e in internal if e.stream in guessed]
    if given and len(given) <= len(best[1].tears):
        order = _order_without(comp, internal, set(given))
        if len(order) == len(comp):
            return Block(order, given)
    return best[1]


def _tear_streams(comp: list[str], internal: list[Edge], entries: list[str]) -> list[str]:
    """Back edges of a DFS from the loop's entry units; removing them leaves no cycle."""
    out: dict[str, list[Edge]] = {u: [] for u in comp}
    for e in internal:
        out[e.source].append(e)

    tears: list[str] = []
    state: dict[str, int] = {}  # 1 = on DFS path, 2 = done

    def visit(root: str) -> None:
        state[root] = 1
        work = [(root, iter(out[root]))]
        while work:
            node, it = work[-1]
            for e in it:
                s = state.get(e.target, 0)
                if s == 1:
                    tears.append(e.stream)
                elif s == 0:
                    state[e.target] = 1
                    work.append((e.target, iter(out[e.target])))
                    break
            else:
                state[node] = 2
                work.pop()

    for start in entries + comp:
        if state.get(start, 0) == 0:
            visit(start)
    return tears


# ---------------------------------------------------------------------- convergence

METHODS = ("wegstein", "direct", "broyden", "newton")

# Wegstein looks at each variable alone, so loops that feed each other slow it down. A loop that is still open
# after this many iterations goes on with Broyden (D641; numbers in docs/VALIDATION.md, "Large flowsheets").
PATIENCE = 25


def scales(x: list[float], g: list[float]) -> list[float]:
    """Size of each tear variable, never zero: its own size, else a tiny share of the largest."""
    biggest = max([abs(v) for v in x + g] + [1.0])
    return [max(abs(a), abs(b), 1e-9 * biggest) for a, b in zip(x, g)]


def solve_linear(a: list[list[float]], b: list[float], smallest: float = 1e-14) -> list[float] | None:
    """Solve a·x = b by Gaussian elimination with partial pivoting; None if singular."""
    m = len(b)
    rows = [list(r) + [v] for r, v in zip(a, b)]
    for col in range(m):
        pivot = max(range(col, m), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < smallest:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(col + 1, m):
            factor = rows[r][col] / rows[col][col]
            if factor:
                for c in range(col, m + 1):
                    rows[r][c] -= factor * rows[col][c]
    out = [0.0] * m
    for r in range(m - 1, -1, -1):
        out[r] = (rows[r][m] - sum(rows[r][c] * out[c] for c in range(r + 1, m))) / rows[r][r]
    return out


def newton_step(x: list[float], g: list[float], evaluate) -> list[float] | None:
    """One Newton step on f = g(x) − x with a forward-difference Jacobian.

    `evaluate(x)` runs the loop once from tear values x and returns g(x). Returns None if the
    Jacobian is singular, so the caller can take a substitution step instead."""
    m = len(x)
    s = scales(x, g)
    f = [(gi - xi) / si for gi, xi, si in zip(g, x, s)]  # scaled residual
    jac = [[0.0] * m for _ in range(m)]
    for j in range(m):
        h = 1e-6 * s[j]
        xp = list(x)
        xp[j] += h
        gp = evaluate(xp)
        for i in range(m):
            # d f_i / d u_j in scaled variables u = x / s
            jac[i][j] = ((gp[i] - g[i]) / h) * s[j] / s[i] - (1.0 if i == j else 0.0)
    # The differences are good to about 1e-9. A smaller pivot is noise: the loop has no way out for something,
    # and a step from it would end at a recycle so large that the feed no longer counts (D642).
    du = solve_linear(jac, [-v for v in f], smallest=1e-8)
    if du is None:
        return None
    return [xi + d * si for xi, d, si in zip(x, du, s)]


def falling(drops: list[dict[str, float]], passes: int = 4) -> str | None:
    """The tear stream that comes back at a lower pressure by the same amount in each of the last passes, or None.

    `drops` holds, for each pass, the pressure of every tear at the start minus the pressure that returned.
    When the drop does not depend on the start, nothing in the loop sets the pressure and no fixed point
    exists, whatever the method tries; where the loop has one, the drop goes to zero."""
    last = drops[-passes:]
    for sid in last[0] if len(last) == passes else ():
        values = [d[sid] for d in last]
        if min(values) > 1.0 and min(values) > 0.99 * max(values):  # Pa
            return sid
    return None


@dataclass
class Accelerator:
    """Successive substitution with optional bounded Wegstein or Broyden acceleration.

    Newton needs extra passes through the loop, so the engine runs it with `newton_step`."""

    method: str = "wegstein"  # or "direct", "broyden"
    q_min: float = -5.0
    q_max: float = 0.0
    _x_prev: list[float] | None = None
    _g_prev: list[float] | None = None
    _h: list[list[float]] | None = None  # Broyden: inverse Jacobian in scaled variables
    _s: list[float] | None = None
    iterations: int = 0
    patience: int = PATIENCE
    handed_over: bool = False  # from Wegstein to Broyden
    _sizes: list[float] = field(default_factory=list)  # how much each pass changed the tears
    _first: list[float] | None = None

    def restart(self) -> None:
        """Forget the last points: the step that was taken from them led nowhere."""
        self._x_prev = self._g_prev = self._h = self._s = None

    def _hand_over(self, x: list[float], g: list[float]) -> None:
        """Broyden goes on when the patience is over, if the loop is coming to rest at all. In a loop without a way out
        for a component each pass changes as much as the last one; Broyden would jump to an end that does not exist."""
        self._first = self._first or scales(x, g)
        self._sizes.append(max((abs(b - a) / s for a, b, s in zip(x, g, self._first)), default=0.0))
        if self.iterations > self.patience and self._sizes[-1] < 0.9 * self._sizes[-1 - self.patience // 2]:
            self.handed_over = True
            self.restart()

    def next(self, x: list[float], g: list[float]) -> list[float]:
        self.iterations += 1
        if self.method == "wegstein" and not self.handed_over:
            self._hand_over(x, g)
        if self.method == "broyden" or self.handed_over:
            return self._broyden(x, g)
        if self.method != "wegstein" or self._x_prev is None or self.iterations <= 2:
            new = list(g)
        else:
            new = []
            for xk, gk, xp, gp in zip(x, g, self._x_prev, self._g_prev):  # type: ignore[arg-type]
                dx = xk - xp
                if abs(dx) <= 1e-14 * max(1.0, abs(xk)):
                    q = 0.0
                else:
                    s = (gk - gp) / dx
                    q = s / (s - 1.0) if s != 1.0 else self.q_min
                    q = min(self.q_max, max(self.q_min, q))
                new.append(q * xk + (1.0 - q) * gk)
        self._x_prev, self._g_prev = list(x), list(g)
        return new

    def _broyden(self, x: list[float], g: list[float]) -> list[float]:
        m = len(x)
        if self._s is None or len(self._s) != m:
            self._s, self._h = scales(x, g), None
        s = self._s
        u = [xi / si for xi, si in zip(x, s)]
        f = [(gi - xi) / si for gi, xi, si in zip(g, x, s)]
        if self._h is None or self._x_prev is None:
            self._h = [[-1.0 if i == j else 0.0 for j in range(m)] for i in range(m)]
            self._x_prev, self._g_prev = list(x), list(g)
            return list(g)  # H_0 = −I: the first step is substitution
        else:
            up = [xi / si for xi, si in zip(self._x_prev, s)]
            fp = [(gi - xi) / si for gi, xi, si in zip(self._g_prev, self._x_prev, s)]  # type: ignore[arg-type]
            du = [a - b for a, b in zip(u, up)]
            df = [a - b for a, b in zip(f, fp)]
            h = self._h
            h_df = [sum(h[i][k] * df[k] for k in range(m)) for i in range(m)]
            du_h = [sum(du[k] * h[k][j] for k in range(m)) for j in range(m)]
            denom = sum(a * b for a, b in zip(du, h_df))
            if abs(denom) > 1e-14 * max(1.0, sum(a * a for a in du)):
                for i in range(m):
                    c = (du[i] - h_df[i]) / denom
                    if c:
                        for j in range(m):
                            h[i][j] += c * du_h[j]
            else:  # no new information along this step: start again from substitution
                self._h = [[-1.0 if i == j else 0.0 for j in range(m)] for i in range(m)]
        h = self._h
        step = [-sum(h[i][k] * f[k] for k in range(m)) for i in range(m)]
        self._x_prev, self._g_prev = list(x), list(g)
        return [(ui + d) * si for ui, d, si in zip(u, step, s)]
