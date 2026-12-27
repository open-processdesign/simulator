"""The calculations that decide about an advice (T1423)."""

from __future__ import annotations

import copy
import json
import math
from collections.abc import Callable, Iterable, Mapping
from typing import Any


class ChangeError(ValueError):
    """The change does not fit the flowsheet, for instance because it was edited since."""


_LOOKS = 7  # halvings of the duty; the last one is less than 1 % of it


def _name(taken: Iterable[str], wish: str) -> str:
    names = set(taken)
    return next(n for n in (wish, *(f"{wish}-{k}" for k in range(2, len(names) + 3))) if n not in names)


def _stream(doc: Mapping[str, Any], sid: str) -> dict[str, Any]:
    found = next((s for s in doc["streams"] if s["id"] == sid), None)
    if found is None:
        raise ChangeError(f"no stream {sid}")
    return found


def _start_loops(doc: dict[str, Any], solved: Mapping[str, Any]) -> None:
    """Give the streams inside loops their present state as starting values. Heat that goes back to an earlier unit closes a loop, an exchanger cannot
    start such a loop from an empty stream, and near the solution the loops close in a few passes."""
    from ..adapters.recycle import _strongly_connected

    units = [u["id"] for u in doc["units"]]
    after: dict[str, list[str]] = {u: [] for u in units}
    for s in doc["streams"]:
        after[s["from"]["unit"]].append(s["to"]["unit"])
    loop = {u: k for k, members in enumerate(_strongly_connected(units, after)) for u in members}
    known = solved["results"]["streams"]
    for s in doc["streams"]:
        if s["id"] in known and loop[s["from"]["unit"]] == loop[s["to"]["unit"]]:
            s.setdefault("state", {k: copy.deepcopy(known[s["id"]][k]) for k in ("temperature", "pressure", "molar_flow", "mole_fractions")})


def _insert_exchanger(doc: dict[str, Any], step: Mapping[str, Any], duty: float) -> None:
    """Both streams go through a new exchanger on their way to where they went before."""
    uid = _name((u["id"] for u in doc["units"]), "HR-1")
    doc["units"].append({"id": uid, "type": "heat_exchanger", "label": "Heat recovery", "specs": {"duty": {"value": duty, "unit": "W"}}})
    places = []
    for side in ("hot", "cold"):
        stream = _stream(doc, step[side])
        end = stream["to"]
        places.append((doc.get("layout") or {}).get(end["unit"]))
        doc["streams"].append({"id": _name((s["id"] for s in doc["streams"]), f"{stream['id']}-HR"), "from": {"unit": uid, "port": f"{side}_out"}, "to": end})
        stream["to"] = {"unit": uid, "port": f"{side}_in"}
    if all(places):
        doc["layout"][uid] = {"x": sum(p["x"] for p in places) / 2, "y": sum(p["y"] for p in places) / 2 - 80}


def _insert_unit(doc: dict[str, Any], step: Mapping[str, Any]) -> None:
    """A unit with one inlet and one outlet in the middle of a stream."""
    stream = _stream(doc, step["stream"])
    uid = _name((u["id"] for u in doc["units"]), "ADD-1")
    doc["units"].append({"id": uid, "type": step["type"], "specs": copy.deepcopy(step["specs"])})
    end = stream["to"]
    doc["streams"].append({"id": _name((s["id"] for s in doc["streams"]), f"{stream['id']}-ADD"), "from": {"unit": uid, "port": "out"}, "to": end})
    stream["to"] = {"unit": uid, "port": "in"}
    places = [(doc.get("layout") or {}).get(u) for u in (stream["from"]["unit"], end["unit"])]
    if all(places):
        doc["layout"][uid] = {k: sum(p[k] for p in places) / 2 for k in ("x", "y")}


def _remove_unit(doc: dict[str, Any], uid: str) -> None:
    """The stream into the unit goes where the stream out of it went."""
    into, out = [s for s in doc["streams"] if s["to"]["unit"] == uid], [s for s in doc["streams"] if s["from"]["unit"] == uid]
    if len(into) != 1 or len(out) != 1:
        raise ChangeError(f"{uid} has no single stream in and out")
    into[0]["to"] = out[0]["to"]
    doc["streams"].remove(out[0])
    doc["units"] = [u for u in doc["units"] if u["id"] != uid]
    (doc.get("layout") or {}).pop(uid, None)
    # Study, P&ID or safety data can speak of what is gone; that is for the user to clear up.
    rest = json.dumps({k: v for k, v in doc.items() if k not in ("units", "streams", "layout", "components", "thermo", "name", "description")})
    used = [name for name in (uid, out[0]["id"]) if json.dumps(name) in rest]
    if used:
        raise ChangeError(f"{', '.join(used)} is also used outside the drawing, for instance in a study or on the P&ID")


def _exchanger_alone(doc: Mapping[str, Any], step: Mapping[str, Any]) -> dict[str, Any]:
    """The new exchanger between two feeds in the solved state of its inlets."""
    units, streams = [{"id": "X", "type": "heat_exchanger", "specs": {}}], []
    for side in ("hot", "cold"):
        _stream(doc, step[side])
        state = doc["results"]["streams"][step[side]]
        wet = 0.0 < state["vapor_fraction"]["value"] < 1.0
        units += [{"id": f"F-{side}", "type": "feed"}, {"id": f"P-{side}", "type": "product"}]
        streams += [{"id": side, "from": {"unit": f"F-{side}", "port": "out"}, "to": {"unit": "X", "port": f"{side}_in"},
                     "state": {k: state[k] for k in ("pressure", "molar_flow", "mole_fractions", "vapor_fraction" if wet else "temperature")}},
                    {"id": f"{side}-out", "from": {"unit": "X", "port": f"{side}_out"}, "to": {"unit": f"P-{side}", "port": "in"}}]
    return {**{k: doc[k] for k in ("format", "version", "name", "components", "thermo")}, "units": units, "streams": streams}


def fitting_duty(doc: Mapping[str, Any], step: Mapping[str, Any]) -> float:
    """Largest duty, up to the proposed one, that keeps the approach everywhere inside: a phase change bends the lines that the estimate takes as straight."""
    from ..runtime import simulate

    alone, most, approach = _exchanger_alone(doc, step), step["duty"]["value"], step["approach"]["value"]

    def fits(duty: float) -> bool:
        alone["units"][0]["specs"] = {"duty": {"value": duty, "unit": "W"}}
        run = simulate(alone)
        return run["converged"] and run["document"]["results"]["units"]["X"]["minimum_approach"]["value"] >= approach - 0.01

    if fits(most):
        return most
    low, high = 0.0, most
    for _ in range(_LOOKS):
        middle = (low + high) / 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    if low == 0.0:
        raise ChangeError("the two streams cannot exchange heat with this temperature difference")
    return low


def top_pressure(doc: Mapping[str, Any], step: Mapping[str, Any]) -> float:
    """Pressure at which the distillate boils at the wanted temperature. The estimate takes the heat of condensation as constant; here the engine's own
    bubble points are used, on the straight line of ln P against 1/T that goes through the last two of them."""
    from ..runtime import simulate

    fractions = doc["results"]["streams"][_stream(doc, step["stream"])["id"]]["mole_fractions"]
    wanted, floor = 1 / step["temperature"]["value"], step["floor"]["value"]
    alone = {**{k: doc[k] for k in ("format", "version", "name", "components", "thermo")}, "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
             "streams": [{"id": "S", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"}}]}

    def bubble(ln_p: float) -> float:
        alone["streams"][0]["state"] = {"pressure": {"value": math.exp(ln_p), "unit": "Pa"}, "molar_flow": {"value": 1.0, "unit": "mol/s"}, "vapor_fraction": {"value": 0.0, "unit": "1"}, "mole_fractions": fractions}
        run = simulate(alone)
        if not run["converged"]:
            raise ChangeError("the distillate has no boiling point near this pressure")
        return 1 / run["document"]["results"]["streams"]["S"]["temperature"]["value"]

    p0, p1 = math.log(step["start"]["value"]), math.log(step["start"]["value"] * 1.05)
    t0, t1 = bubble(p0), bubble(p1)
    for _ in range(6):
        if abs(1 / t1 - 1 / wanted) < 0.05 or t0 == t1:
            break
        p0, p1, t0 = p1, p1 + (wanted - t1) * (p1 - p0) / (t1 - t0), t1
        t1 = bubble(p1)
    return max(math.exp(p1), floor)


def changed(doc: Mapping[str, Any], change: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """A copy with the change and without results; the original is not touched."""
    new = copy.deepcopy({k: v for k, v in doc.items() if k != "results"})
    units = {u["id"]: u for u in new["units"]}
    for step in change:
        if step["op"] == "exchange":
            _insert_exchanger(new, step, fitting_duty(doc, step))
        elif step["op"] == "type" and step["unit"] in units:
            units[step["unit"]] |= {"type": step["type"], "specs": copy.deepcopy(step["specs"])}
        elif step["op"] == "insert":
            _insert_unit(new, step)
        elif step["op"] == "pair":
            keep = [p for p in new["thermo"].get("binary_parameters", []) if not ({p["i"], p["j"]} == {step["i"], step["j"]} and p["name"] == step["name"])]
            new["thermo"]["binary_parameters"] = [*keep, {**{k: step[k] for k in ("i", "j", "name", "value")}, "source": "user"}]
        elif step["op"] == "remove" and step["unit"] in units:
            _remove_unit(new, step["unit"])
        elif step["op"] == "unset" and step["unit"] in units:
            units[step["unit"]]["specs"].pop(step["name"], None)
        elif step["op"] == "top" and step["unit"] in units:
            units[step["unit"]]["specs"]["pressure"] = {"value": float(f"{top_pressure(doc, step):.4g}"), "unit": "Pa"}
        elif step["op"] in ("spec", "option"):
            if step["unit"] not in units:
                raise ChangeError(f"no unit {step['unit']}")
            value = step["value"]
            units[step["unit"]].setdefault(step["op"] + "s", {})[step["name"]] = dict(value) if step["op"] == "spec" else value
        else:
            raise ChangeError(f"unknown change {step['op']}")
    if any(step["op"] in ("exchange", "insert", "remove") for step in change):
        _start_loops(new, doc)
    return new


def solve_copy(doc: Mapping[str, Any], change: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Change a copy and solve it: the answer of `runtime.simulate`."""
    from ..runtime import simulate

    return simulate(changed(doc, change))


CHECKS: dict[str, Callable[[Mapping[str, Any], Iterable[Mapping[str, Any]]], dict[str, Any]]] = {"solve_copy": solve_copy}
