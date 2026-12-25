"""Flowsheets of salt solutions solved at once (T519): the models of `adapters/brine.py` in the systems of `simultaneous.py` and `unit_equations.py`.

A stream has the flows of water and of every dissolved salt, its enthalpy flow and pressure as unknowns like any other stream, and the mass flow
of the crystals of every salt. Which of the two forms holds a salt is not fixed beforehand: the unit in front of the stream decides it by equilibrium.
"""

from __future__ import annotations

from typing import Any

from .adapters.brine import Salts, _failure, solve_unit
from .adapters.salt_components import Incomplete
from .simultaneous import _Failed, _laden, _System
from .unit_equations import Equations


class _Brine(_System):
    th: Any

    def _methods(self) -> None:
        self.th, self.own, self.live = Salts(self.fs), {}, True

    def properties(self, state: Any) -> dict[str, Any]:
        try:
            return self.th.properties(state)
        except (ValueError, ArithmeticError) as exc:  # a step of the solver can leave what the model of the ions covers
            raise _Failed(_failure(None, exc)) from exc

    def unit(self, uid: str, states: dict[str, Any], fs: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        self.evaluations += 1
        inlets = {port: states[sid] for port, sid in self.ins.get(uid, {}).items()}
        try:
            outlets, results = solve_unit(fs.unit(uid), inlets, self.outs.get(uid, {}), fs, self.th)
        except (ValueError, ArithmeticError, KeyError) as exc:
            raise _Failed(_failure(uid, exc)) from exc
        return {self.outs[uid][port]: state for port, state in outlets.items()}, results

    def _open_solids(self, states: dict[str, Any]) -> None:
        """Every salt can settle in every stream, also where the first passes found no crystals."""
        none = {self.th.ids[k]: {"mass_flow": 0.0} for k in self.th.crystalline}
        super()._open_solids({sid: _laden(state, none) for sid, state in states.items()})

    def _solid_scale(self, states: dict[str, Any]) -> list[float]:
        most = max(sum(state.F * z * m for z, m in zip(state.zs, self.th.mw)) for state in states.values() if state.F > 0)
        return [0.1 * most] * self.solid_width


class BrineSystem(_Brine):
    """Unknowns where the loops are cut."""


class BrineEquations(_Brine, Equations):
    """Unknowns of every stream."""

    def usual(self, x: list[float]) -> list[float]:
        """A step past the point of neutralisation leaves less than no acid, which is a base (T1342). Such a stream is written as `Reactions.settle` does, before
        negative flows are cut off: the amounts of the ions, which are what the step solved for, then stay what they were. Streams without negative flows stay
        as they are, because gas beside a solution is not written in that way."""
        x = list(x)
        for k in range(0, len(self.tears) * self.width, self.width):
            if min(x[k:k + self.n]) >= 0:
                continue
            try:
                x[k:k + self.n] = self.th.reactions.settle(x[k:k + self.n])
            except Incomplete:
                pass
        return x
