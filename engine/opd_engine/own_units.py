"""Units whose calculation the user writes in Python (T159K2).

A function takes the place of one unit of the flowsheet, by its id. The file keeps an ordinary
unit there (its type gives the drawing and the ports), so no code is ever stored in a flowsheet.

    def reactor(inlets, inputs):
        feed = inlets["in"]
        flows = dict(feed.flows)                       # mol/s by component id
        done = 0.8 * flows["toluene"]
        flows["toluene"] -= done
        flows["benzene"] += done
        return {"out": Stream(flows, pressure=feed.pressure, temperature=900.0)}, {"conversion": (0.8, "1")}

    UNITS = {"R-1": reactor}

An outlet takes one of `temperature`, `vapor_fraction` and `enthalpy` (J/mol, on the basis of the
inlets, without heats of formation). The second value, the results, may be left out. `inputs` are
the specifications of the unit in the file, in SI units. Name heat added to the unit `duty` and shaft
work `power` (W), and the energy balance counts them; if neither is given and no component reacts,
`duty` is the enthalpy difference between the outlets and the inlets. Used by `runtime.simulate(doc,
own_units=...)` and `opd solve --units FILE`; the app does not run such code.
"""

from __future__ import annotations

import math
import runpy
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .adapter import Issue, Severity, Target

OwnUnit = Callable[[dict[str, "Stream"], dict[str, float]], Any]


class OwnUnitError(ValueError):
    """The file or the answer of a user's function cannot be used; the text says why."""


@dataclass
class Stream:
    """Component flows in mol/s, pressure in Pa, temperature in K, molar enthalpy in J/mol."""

    flows: dict[str, float] = field(default_factory=dict)
    pressure: float = math.nan
    temperature: float | None = None
    vapor_fraction: float | None = None
    enthalpy: float | None = None

    @property
    def molar_flow(self) -> float:
        return math.fsum(self.flows.values())


def load_units(path: str) -> dict[str, OwnUnit]:
    """`UNITS` of a Python file. This runs the file."""
    try:
        units = runpy.run_path(path).get("UNITS")
    except Exception as exc:  # noqa: BLE001 — whatever the user's file raises
        raise OwnUnitError(f"{path} could not be run ({type(exc).__name__}: {exc})") from exc
    if not isinstance(units, dict) or not units or not all(isinstance(k, str) and callable(f) for k, f in units.items()):
        raise OwnUnitError(f"{path} needs UNITS = {{\"unit id\": function}}")
    return units


def _state(port: str, stream: Any, th: Any) -> Any:
    from .adapters.reference import _ZERO_FLOW, _empty, _scaled

    if not isinstance(stream, Stream):
        raise OwnUnitError(f"outlet {port} is not a Stream")
    unknown = set(stream.flows) - set(th.ids)
    if unknown:
        raise OwnUnitError(f"outlet {port}: unknown components {', '.join(sorted(unknown))}")
    flows = [float(stream.flows.get(c, 0.0)) for c in th.ids]
    total = math.fsum(flows)
    if not all(math.isfinite(f) for f in flows) or min(flows) < -1e-9 * max(total, _ZERO_FLOW):
        raise OwnUnitError(f"outlet {port} has a negative or missing flow")
    if not (math.isfinite(stream.pressure) and stream.pressure > 0):
        raise OwnUnitError(f"outlet {port} needs a pressure")
    given = {k: float(v) for k, v in (("T", stream.temperature), ("VF", stream.vapor_fraction), ("H", stream.enthalpy)) if v is not None}
    if len(given) != 1 or not all(math.isfinite(v) for v in given.values()):
        raise OwnUnitError(f"outlet {port} needs one of temperature, vapor_fraction and enthalpy")
    if total <= _ZERO_FLOW:
        return _empty(given.get("T", 298.15), stream.pressure)
    return _scaled(th.flash([max(f, 0.0) / total for f in flows], P=stream.pressure, **given), total)


def solve(function: OwnUnit, unit: Any, inlets: Mapping[str, Any], outlets: Mapping[str, str], th: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Outlet states and results in the form of the engine's own units."""
    from .adapters.reference import _WARNINGS

    entering = {port: Stream({c: s.F * z for c, z in zip(th.ids, s.zs or [0.0] * len(th.ids))}, s.P, s.T, s.VF, s.H)
                for port, s in inlets.items()}
    before = {c: math.fsum(s.flows[c] for s in entering.values()) for c in th.ids}
    answer = function(entering, {k: q.value for k, q in unit.specs.items()})
    streams, found = answer if isinstance(answer, tuple) and len(answer) == 2 else (answer, {})
    if not isinstance(streams, dict) or set(streams) != set(outlets):
        raise OwnUnitError(f"the function must return the outlets {', '.join(sorted(outlets))}")
    states = {port: _state(port, s, th) for port, s in streams.items()}
    results: dict[str, Any] = {}
    for name, entry in (found or {}).items():
        try:
            value, si = entry
            results[str(name)] = {"value": float(value), "unit": str(si)}
        except (TypeError, ValueError) as exc:
            raise OwnUnitError(f"result {name} is not (value, unit)") from exc
    masses = dict(zip(th.ids, th.constants.MWs))
    entered = math.fsum(n * masses[c] for c, n in before.items())
    left = math.fsum(float(n) * masses[c] for s in streams.values() for c, n in s.flows.items())
    if abs(left - entered) > 1e-4 * max(entered, 1e-12):
        results[_WARNINGS] = [Issue(Severity.WARNING, "own_unit_mass", "issues.own_unit_mass", Target("unit", unit.id),
                                    {"target": unit.id, "difference": round((left - entered) / max(entered, 1e-12), 6)})]
    after = {c: math.fsum(float(s.flows.get(c, 0.0)) for s in streams.values()) for c in th.ids}
    kept = all(abs(after[c] - before[c]) <= 1e-6 * max(math.fsum(before.values()), 1e-12) for c in th.ids)
    if kept and not {"duty", "power"} & set(results) and unit.type != "heat_exchanger":
        duty = math.fsum(s.F * s.H for s in states.values() if s.H is not None) - math.fsum(
            s.F * s.H for s in inlets.values() if s.H is not None)
        results["duty"] = {"value": duty, "unit": "W"}
    return states, results
