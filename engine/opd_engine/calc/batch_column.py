"""Batch rectifier: still, equilibrium stages, total condenser, reflux drum and receivers (T396-T403).

State and balances (component moles n, for still, every stage, drum and receivers; no lumping, so material closes to round-off):

    still   dn_S/dt = L_N x_N - V_S y_S
    stage   dn_j/dt = L_{j-1} x_{j-1} + V_{j+1} y_{j+1} - L_j x_j - V_j y_j        y_j in equilibrium with x_j
    drum    dn_D/dt = V_1 y_1 - (L_0 + D) x_D                                      liquid at its bubble point

The vapour flows follow from the energy balance of each stage. With h the enthalpy of the liquid at its bubble point and dh = g.dx,
the holdup drops out and every balance is linear in the flows:

    L_{j-1}[h_{j-1} - h_j - g_j.(x_{j-1} - x_j)] + V_{j+1}[H_{j+1} - h_j - g_j.(y_{j+1} - x_j)] = V_j[H_j - h_j - g_j.(y_j - x_j)]

and the still has the heat duty Q on the left. Heating of still, stages and drum as their composition changes is thus included (T400); the
metal, heat losses and the vapour holdup are not. Pressure is uniform and constant.

Liquid on the stages (T399): `constant` moles; `weir`, a tray whose clear liquid overflows by Francis' equation Q = 1.84 l h^1.5 (SI);
`packing`, a laminar film h_L = (12 µ u a²/(ρ g))^(1/3) (Billet and Schultes, below the loading point) in a packed height per stage.

Operation (T397, T398, T401, T402) is a list of steps. Each has a reflux rule, a heat duty, a receiver and one ending condition:

    reflux    "total" | "ratio" (L/D, constant or running linearly to `end_ratio` over `ramp_time`) | "purity" (a PI controller moves L/V so that
              the drum keeps the mole fraction `purity` of `component`; the shortest reflux is `lowest_ratio`)
    until     "time" | "receiver_amount" | "still_amount" | "drum_fraction" | "receiver_fraction" | "still_fraction" | "still_temperature"

Integration: LSODA with every change of step located as an event.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .boiling import Boiling
from .core import Problem, choice, known, number, optional

G = 9.80665
UNTIL = ("time", "receiver_amount", "still_amount", "drum_fraction", "receiver_fraction", "still_fraction", "still_temperature")
REFLUX = ("total", "ratio", "purity")
LONGEST = 200 * 3600.0


def read_steps(steps: Any, ids: list[str]) -> list[dict[str, Any]]:
    if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
        raise Problem("missing_spec", spec="steps")
    out = []
    for k, row in enumerate(steps, start=1):
        if not isinstance(row, dict):
            raise Problem("invalid_option", option="steps")
        known(row, ("name", "reflux", "ratio", "end_ratio", "ramp_time", "purity", "component", "lowest_ratio", "duty", "receiver", "until", "value"))
        kind = choice(row, "reflux", REFLUX, "ratio")
        until = choice(row, "until", UNTIL, "time")
        step = {"name": str(row.get("name") or k), "reflux": kind, "until": until, "duty": number(row, "duty"), "receiver": number(row, "receiver", 1, high=9, whole=True),
                "value": number(row, "value", high=1.0 if until.endswith("fraction") else math.inf)}
        if kind == "ratio":
            step["ratio"] = number(row, "ratio", closed=True)
            step["end_ratio"] = optional(row, "end_ratio", closed=True)
            if step["end_ratio"] is not None:
                step["ramp_time"] = number(row, "ramp_time")
        if kind == "purity":
            step["purity"] = number(row, "purity", high=0.99999)
            step["lowest_ratio"] = number(row, "lowest_ratio", 0.0, closed=True)
        if kind == "purity" or until.endswith("fraction"):
            step["component"] = ids.index(choice(row, "component", ids))
        if kind == "total" and until.startswith("receiver"):
            raise Problem("batch_step_end", step=step["name"])
        out.append(step)
    return out


class Column:
    """The model; `boiling` is anything that answers like `Boiling`."""

    def __init__(self, boiling: Any, charge: np.ndarray, stages: int, holdup: dict[str, Any], drum: float, receivers: int) -> None:
        self.boil, self.N, self.nc, self.R = boiling, stages, len(charge), receivers
        self.holdup, self.drum = holdup, drum
        self.start = charge
        self.guesses = None
        nc = self.nc
        #: rows: drum, stages 1..N from the top, still, receivers; then heat in, heat out, enthalpy of the distillate, controller integral
        self.rows = 2 + stages + receivers

    def initial(self, first_duty: float) -> np.ndarray:
        """Every stage and the drum filled with the boiling charge."""
        z = self.start / self.start.sum()
        T, y, h, H, _ = self.boil(z[None, :])
        V = first_duty / float(H[0] - h[0])
        each = self.holdup["moles"] if self.holdup["kind"] == "constant" else self._moles(V, z)
        M = np.concatenate([[self.drum], np.full(self.N, each), [0.0], np.zeros(self.R)])
        M[self.N + 1] = self.start.sum() - M.sum()
        if M[self.N + 1] < 0.05 * self.start.sum():
            raise Problem("batch_holdup")
        return np.concatenate([(M[:, None] * z).ravel(), np.zeros(4)])

    def _moles(self, L: float, x: np.ndarray) -> float:
        """Moles held by a stage that passes the liquid flow L (mol/s)."""
        u = self.holdup
        q = L * u["molar_volume"]
        volume = u["area"] * (u["weir_height"] + (q / (1.84 * u["weir_length"])) ** (2 / 3)) if u["kind"] == "weir" else u["volume"] * (u["film"] * q / u["area"]) ** (1 / 3)
        return volume / u["molar_volume"]

    def _overflow(self, M: np.ndarray) -> np.ndarray:
        """Liquid flow (mol/s) that leaves stages holding M moles."""
        u = self.holdup
        volume = np.maximum(M * u["molar_volume"], 0.0)
        if u["kind"] == "weir":
            return 1.84 * u["weir_length"] * np.maximum(volume / u["area"] - u["weir_height"], 0.0) ** 1.5 / u["molar_volume"]
        return u["area"] * (volume / u["volume"]) ** 3 / u["film"] / u["molar_volume"]

    def flows(self, state: np.ndarray, step: dict[str, Any], t: float) -> dict[str, np.ndarray]:
        """Compositions and flows; `t` counts from the start of the step."""
        N, nc = self.N, self.nc
        n = np.maximum(state[:self.rows * nc].reshape(self.rows, nc), 0.0)
        M = n.sum(axis=1)
        x = n[:N + 2] / np.maximum(M[:N + 2, None], 1e-300)
        T, y, h, H, g = self.boil(x, self.guesses)
        self.guesses = T
        split = self.split(step, t, x[0], state[-1])  # share of the condensate that returns
        # unknowns: V_1..V_N, V_S, L_0..L_N
        size = 2 * N + 2
        A, b = np.zeros((size, size)), np.zeros(size)
        A[0, N + 1], A[0, 0] = 1.0, -split
        for j in range(1, N + 2):  # energy; j = N + 1 is the still
            A[j, N + j] = h[j - 1] - h[j] - g[j] @ (x[j - 1] - x[j])
            A[j, j - 1] = -(H[j] - h[j] - g[j] @ (y[j] - x[j]))
            if j <= N:
                A[j, j] = H[j + 1] - h[j] - g[j] @ (y[j + 1] - x[j])
            else:
                b[j] = -step["duty"]
        if self.holdup["kind"] == "constant":
            for j in range(1, N + 1):
                A[N + 1 + j, [N + j, j, N + 1 + j, j - 1]] = 1.0, 1.0, -1.0, -1.0
        else:
            A[range(N + 2, size), range(N + 2, size)] = 1.0
            b[N + 2:] = self._overflow(M[1:N + 1])
        flow = np.linalg.solve(A, b)
        V, L = flow[:N + 1], flow[N + 1:]
        return {"M": M, "x": x, "T": T, "y": y, "h": h, "H": H, "g": g, "V": V, "L": L, "D": V[0] - L[0], "split": split}

    def split(self, step: dict[str, Any], t: float, drum: np.ndarray, integral: float) -> float:
        if step["reflux"] == "total":
            return 1.0
        if step["reflux"] == "ratio":
            ratio = step["ratio"]
            if step["end_ratio"] is not None:
                ratio += (step["end_ratio"] - ratio) * min(t / step["ramp_time"], 1.0)
            return ratio / (1 + ratio)
        low = step["lowest_ratio"] / (1 + step["lowest_ratio"])
        return min(max(self.wanted(step, drum, integral), low), 1.0)

    def wanted(self, step: dict[str, Any], drum: np.ndarray, integral: float) -> float:
        return integral + step["gain"] * (step["purity"] - drum[step["component"]])

    def rate(self, t: float, state: np.ndarray, step: dict[str, Any], began: float) -> np.ndarray:
        N, nc = self.N, self.nc
        f = self.flows(state, step, t - began)
        x, y, V, L, D = f["x"], f["y"], f["V"], f["L"], f["D"]
        d = np.zeros((self.rows, nc))
        d[0] = V[0] * (y[1] - x[0])
        d[1:N + 1] = L[:N, None] * x[:N] + V[1:, None] * y[2:N + 2] - L[1:, None] * x[1:N + 1] - V[:N, None] * y[1:N + 1]
        d[N + 1] = L[N] * x[N] - V[N] * y[N + 1]
        d[N + 1 + step["receiver"]] = D * x[0]
        cooling = V[0] * (f["H"][1] - f["h"][0] - f["g"][0] @ (y[1] - x[0]))
        slope = 0.0
        if step["reflux"] == "purity":
            error = step["purity"] - x[0][step["component"]]
            wish = self.wanted(step, x[0], state[-1])
            low = step["lowest_ratio"] / (1 + step["lowest_ratio"])
            slope = 0.0 if (wish > 1 and error > 0) or (wish < low and error < 0) else step["gain"] * error / step["reset"]
        return np.concatenate([d.ravel(), [step["duty"], cooling, D * f["h"][0], slope]])

    def measure(self, state: np.ndarray, step: dict[str, Any], began: float, t: float) -> float:
        """Distance to the end of the step; it ends where the sign changes."""
        N, nc, until, value = self.N, self.nc, step["until"], step["value"]
        n = state[:self.rows * nc].reshape(self.rows, nc)
        if until == "time":
            return t - began - value
        if until == "receiver_amount":
            return float(n[N + 1 + step["receiver"]].sum() / value - 1)
        if until == "still_amount":
            return float(n[N + 1].sum() / value - 1)
        if until == "still_temperature":
            x = np.maximum(n[N + 1], 0)
            return float(self.boil(x[None, :] / x.sum())[0][0]) / value - 1
        row = n[{"drum_fraction": 0, "receiver_fraction": N + 1 + step["receiver"], "still_fraction": N + 1}[until]]
        total = row.sum()
        if until == "receiver_fraction" and total < 1e-4 * self.start.sum():
            row, total = n[0], n[0].sum()  # an empty receiver gets what the drum holds
        return float(row[step["component"]] / total - value)

    def simulate(self, steps: list[dict[str, Any]], points: int = 40, rtol: float = 1e-7, state: np.ndarray | None = None, now: float = 0.0) -> dict[str, Any]:
        """Run the steps from the filled column, or from `state` at the time `now`."""
        from scipy.integrate import solve_ivp

        charge = float(self.start.sum())
        state = self.initial(steps[0]["duty"]) if state is None else state
        times, states, ends, owner = [now], [state], [], [0]
        for number_, step in enumerate(steps):
            if step["reflux"] == "purity":
                boilup = step["duty"] / float(self.flows(state, step | {"reflux": "total"}, 0.0)["H"][-1])
                held = self.drum + self.N * (self.holdup["moles"] if self.holdup["kind"] == "constant" else self._moles(abs(boilup), self.start / charge))
                step.setdefault("reset", max(4 * held / abs(self.flows(state, step | {"reflux": "total"}, 0.0)["V"][0]), 1.0))
                step.setdefault("gain", 20.0 / max(1 - step["purity"], 0.01) ** 0.5)
                state = state.copy()
                state[-1] = 1.0
            began = now
            first = self.measure(state, step, began, now)
            if step["until"] != "time" and first == 0:
                ends.append((now, "reached"))
                continue

            def finished(t: float, s: np.ndarray, *_: Any, step=step, began=began) -> float:
                return self.measure(s, step, began, t)

            def empty(t: float, s: np.ndarray, *_: Any) -> float:
                return float(s[(self.N + 1) * self.nc:(self.N + 2) * self.nc].sum() / charge - 0.005)

            finished.terminal = empty.terminal = True  # type: ignore[attr-defined]
            timed = step["until"] == "time"
            sol = solve_ivp(self.rate, (now, now + (step["value"] if timed else LONGEST)), state, method="LSODA", args=(step, began),
                            events=[empty] if timed else [empty, finished], dense_output=True, rtol=rtol, atol=rtol * 1e-3 * charge)
            if not sol.success:
                raise Problem("batch_not_converged")
            stop = float(sol.t[-1])
            if len(sol.t_events[0]):
                raise Problem("batch_step_dry", step=step["name"])
            if not timed and sol.status == 0:
                raise Problem("batch_step_end", step=step["name"])
            for t in np.linspace(began, stop, points + 1)[1:]:
                times.append(float(t))
                states.append(sol.sol(t) if t < stop else sol.y[:, -1])
                owner.append(number_)
            state, now = sol.y[:, -1], stop
            ends.append((now, step["until"]))
        return {"times": times, "states": states, "ends": ends, "owner": owner}
