"""Dynamic simulation of the flowsheet with inventories (T471-T490): from a solved flowsheet and a request to `inventory.Plant` and back.

Request (SI units):

    "units":    {unit id: settings}   units that hold material and energy, by type
        flash               vessel of `diameter` and `length` (`horizontal`, `heads` "flat" | "ellipsoidal"), `level` (share of the height, 0.5);
                            `transfer_kA` (mol/s) and `transfer_hA` (W/K) let vapour and liquid leave equilibrium
        cstr                its `volume` is the liquid held; `fill` is that share of the vessel (0.8). A gas fills the whole volume.
        pfr                 `cells` (20)
        heat_exchanger      `hot_volume`, `cold_volume`, `wall_heat_capacity`, `cells` (10)
        distillation_column `tray_area`, `weir_length`, `weir_height`, or `stage_holdup` (mol) with `stage_time` (s); `drum_diameter`, `drum_length`,
                            `sump_diameter`, `sump_length`; `condenser_UA`, `coolant_temperature`, `vapour_volume` free the pressure;
                            `reboiler_UA`, `wall_heat_capacity`
        flash and cstr take a jacket: `UA`, `coolant_temperature`, `coolant_capacity_flow` (W/K), `coolant_heat_capacity` (J/K held), `wall_heat_capacity`;
        the duty of the steady state is reduced by what the jacket gives.
    "streams":  {stream id: {"model": "tank", `diameter`, `length`, `level`} | {"model": "line", `volume`, `cells`} | {"model": "delay", `volume`}}
    "outlets":  {stream id: {"kind": "hold" (default) | "flow" | "valve", "opening", "characteristic", "pressure_behind", "strength"}}
    "changes":  [{"target": key, "value", "time" | "when": {"measure": key, "above": bool, "value"}, "ramp"?} | {"stop": true, "when" | "time"}]
    "controllers": [{"measure": key, "output": key, "gain", "integral_time"?, "derivative_time"?, "setpoint"?, "lower"?, "upper"?, "sensor_time"?,
                  "dead_time"?, "actuator_time"?, "weight"?, "filter"?}]; "setpoint:K" as an output makes a cascade (K counts from 0)
    "duration", "points" (200), "settle" (s; run first, so that the start is the steady state of the dynamic model)

Units without settings act at once, if they are of `INSTANT`. Keys are explained in `inventory.plant`.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .adapter import EngineAdapter, Issue, Severity
from .diagrams import DiagramError, _issue
from .models import load

INSTANT = ("mixer", "splitter", "heater", "valve", "pump", "compressor")
HOLDS = ("flash", "cstr", "pfr", "heat_exchanger", "distillation_column")
HOLD = 20.0


def _number(settings: dict[str, Any], name: str, uid: str, default: float | None = None, low: float = 0.0, high: float = math.inf, closed: bool = False) -> float:
    value = settings.get(name)
    if value is None:
        if default is None:
            raise DiagramError("missing_value", target=uid, name=name)
        return default
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and (low <= value if closed else low < value) and value <= high
    if not ok:
        raise DiagramError("out_of_range", target=uid, spec=name, min=low, max=None if math.isinf(high) else high)
    return float(value)


class _Builder:
    def __init__(self, doc: dict[str, Any], request: dict[str, Any]) -> None:
        from .adapters.reference import _Thermo
        from .inventory.fluid import Fluid
        from .inventory.plant import Plant

        self.request = request
        self.fs = load({k: v for k, v in doc.items() if k != "study"})
        self.th = _Thermo(self.fs)
        try:
            self.f = Fluid(self.th)
        except ValueError as exc:
            raise DiagramError("inventory_method", method=self.fs.thermo.package) from exc
        self.results = doc["results"]
        self.plant = Plant(self.f)
        self.units = {u.id: u for u in self.fs.units}
        self.streams = {s.id: s for s in self.fs.streams}
        self.settings = {k: v or {} for k, v in (request.get("units") or {}).items()}
        self.inserted = {k: v or {} for k, v in (request.get("streams") or {}).items()}
        for uid, given in self.settings.items():
            if uid not in self.units or self.units[uid].type not in HOLDS or not isinstance(given, dict):
                raise DiagramError("inventory_unit", unit=uid)
        for sid, given in self.inserted.items():
            if sid not in self.streams or not isinstance(given, dict) or given.get("model") not in ("tank", "line", "delay"):
                raise DiagramError("inventory_stream", stream=sid)
        for u in self.fs.units:
            if u.type not in (*INSTANT, "feed", "product") and u.id not in self.settings:
                raise DiagramError("inventory_needed" if u.type in HOLDS else "inventory_unsupported", unit=u.id, type=u.type)
        self.into: dict[str, dict[str, str]] = {u.id: {} for u in self.fs.units}
        self.out_of: dict[str, dict[str, str]] = {u.id: {} for u in self.fs.units}
        for s in self.fs.streams:
            self.into[s.to.unit][s.to.port] = s.id
            self.out_of[s.from_.unit][s.from_.port] = s.id
        self.holders: list[tuple[str, str, str, str, bool]] = []  # stream, unit, port, kind of quantity, sets its own flow

    # ---- the steady state
    def state(self, sid: str) -> dict[str, float]:
        s = self.results["streams"][sid]
        return {k: (s[k]["value"] if s.get(k) is not None else None) for k in ("temperature", "pressure", "molar_flow", "molar_enthalpy", "vapor_fraction")}  # type: ignore[misc]

    def z(self, sid: str) -> np.ndarray:
        x = self.results["streams"][sid].get("mole_fractions") or {}
        return np.array([x.get(cid, 0.0) for cid in self.f.ids])

    def flow(self, sid: str) -> Any:
        from .inventory.units import Flow

        s, z = self.state(sid), self.z(sid)
        return Flow(s["molar_flow"] * z, s["molar_flow"] * (s["molar_enthalpy"] + float(self.f.Hf @ z)))

    def result(self, uid: str, name: str, default: float = 0.0) -> float:
        value = (self.results["units"].get(uid) or {}).get(name)
        return float(value["value"]) if isinstance(value, dict) and value.get("value") is not None else default

    # ---- units
    def build(self) -> None:
        for s in self.fs.streams:
            if (self.state(s.id)["molar_flow"] or 0) <= 0:
                raise DiagramError("inventory_no_flow", stream=s.id)
        for uid, given in self.settings.items():
            getattr(self, "_" + self.units[uid].type)(uid, given)
        self._connect()

    def heating(self, uid: str, given: dict[str, Any], duty: float, T: float) -> Any:
        from .inventory.units import Heating

        UA = _number(given, "UA", uid, 0.0, closed=True)
        heat = Heating(0.0, UA, _number(given, "coolant_temperature", uid) if UA else 298.15, _number(given, "coolant_capacity_flow", uid, math.inf),
                       _number(given, "coolant_heat_capacity", uid, 0.0, closed=True) if UA else 0.0, _number(given, "wall_heat_capacity", uid, 0.0, closed=True) if UA else 0.0)
        heat.duty = duty - heat.rates(np.array(heat.start(T)), T, {})[0]
        return heat

    def reactions(self, uid: str) -> Any:
        from .adapters.kinetics import KineticsError, parse_rate_laws
        from .inventory.units import Reactions

        u = self.units[uid]
        if not self.f.formed:
            raise DiagramError("semibatch_formation")
        try:
            laws = parse_rate_laws(u.options.get("reactions") or [], self.f.ids, self.th)
        except KineticsError as exc:
            raise DiagramError(exc.code, **exc.params) from exc
        if any(law.per_mass for law in laws):
            raise DiagramError("inventory_catalyst", unit=uid)
        return Reactions(laws, "liquid" if u.options.get("phase", "liquid") == "liquid" else "vapor")

    def shape(self, uid: str, given: dict[str, Any], prefix: str = "") -> Any:
        from .inventory.fluid import Shape

        heads = given.get("heads", "flat")
        if heads not in ("flat", "ellipsoidal"):
            raise DiagramError("invalid_option", target=uid, option="heads")
        return Shape(_number(given, prefix + "diameter", uid), _number(given, prefix + "length", uid), bool(given.get("horizontal")), heads)

    def _flash(self, uid: str, given: dict[str, Any]) -> None:
        from .inventory.units import TransferVessel, Vessel

        out = self.out_of[uid]
        gas, liquid = self.state(out["vapor"]), self.state(out["liquid"])
        T, P = gas["temperature"], gas["pressure"]
        x, y = self.z(out["liquid"]), self.z(out["vapor"])
        heat = self.heating(uid, given, self.result(uid, "duty"), T)
        shape, level = self.shape(uid, given), _number(given, "level", uid, 0.5, high=0.99)
        if given.get("transfer_kA") is not None:
            unit: Any = TransferVessel(self.f, shape, _number(given, "transfer_kA", uid), _number(given, "transfer_hA", uid), heat)
        else:
            unit = Vessel(self.f, shape, heat)
        self.add(uid, unit, unit.start(T, P, x, level, (x, y)), {"in": self.into[uid]["in"]})
        self.holders += [(out["vapor"], uid, "vapor", "pressure", False), (out["liquid"], uid, "liquid", "level", False)]

    def _cstr(self, uid: str, given: dict[str, Any]) -> None:
        from .inventory.fluid import Shape
        from .inventory.units import Tank, Vessel

        u, out = self.units[uid], self.out_of[uid]["out"]
        s, laws, volume = self.state(out), self.reactions(uid), u.specs["volume"].value
        heat = self.heating(uid, given, self.result(uid, "duty"), s["temperature"])
        if laws.phase == "liquid":
            size = volume / _number(given, "fill", uid, 0.8, high=0.99)
            D = (4 * size / math.pi) ** (1 / 3)  # as high as wide
            unit: Any = Tank(self.f, Shape(D, D), s["pressure"], heat, laws)
            start = unit.start(s["temperature"], self.z(out), volume)
        else:
            D = (4 * volume / math.pi) ** (1 / 3)
            unit = Vessel(self.f, Shape(D, D), heat, laws)
            start = unit.start(s["temperature"], s["pressure"], self.z(out))
        self.add(uid, unit, start, {"in": self.into[uid]["in"]})
        self.holders.append((out, uid, "out", "level" if laws.phase == "liquid" else "pressure", False))

    def _pfr(self, uid: str, given: dict[str, Any]) -> None:
        from .inventory.units import Line

        u, out, came = self.units[uid], self.out_of[uid]["out"], self.into[uid]["in"]
        a, b, laws = self.state(came), self.state(out), self.reactions(uid)
        unit = Line(self.f, u.specs["volume"].value, a["pressure"], b["pressure"], "liquid" if laws.phase == "liquid" else "vapor", self.cells(uid, given, 20), laws, duty=self.result(uid, "duty"))
        start = self.steady(uid, lambda: unit.start(self.flow(came), b["temperature"] if "temperature" in u.specs else a["temperature"], "temperature" in u.specs))
        self.add(uid, unit, start, {"in": came})
        self.holders.append((out, uid, "out", "", True))

    def cells(self, uid: str, given: dict[str, Any], default: int) -> int:
        n = _number(given, "cells", uid, default, high=60)
        if n != int(n):
            raise DiagramError("out_of_range", target=uid, spec="cells", min=1, max=60)
        return int(n)

    def steady(self, uid: str, function: Any) -> Any:
        from .inventory.dae import DAEError

        try:
            return function()
        except (DAEError, ArithmeticError, ValueError) as exc:
            raise DiagramError("inventory_start", unit=uid) from exc

    def phase(self, uid: str, *streams: str) -> str:
        shares = [self.state(s)["vapor_fraction"] for s in streams]
        if all(v is not None and v < 1e-9 for v in shares):
            return "liquid"
        if all(v is None or v > 1 - 1e-9 for v in shares):
            return "vapor"
        raise DiagramError("inventory_two_phase", unit=uid)

    def _heat_exchanger(self, uid: str, given: dict[str, Any]) -> None:
        from .inventory.units import Exchanger, Line

        i, o = self.into[uid], self.out_of[uid]
        n = self.cells(uid, given, 10)
        sides = {}
        for side in ("hot", "cold"):
            a, b = self.state(i[side + "_in"]), self.state(o[side + "_out"])
            sides[side] = Line(self.f, _number(given, side + "_volume", uid), a["pressure"], b["pressure"], self.phase(uid, i[side + "_in"], o[side + "_out"]), n)
        came = {side + "_in": self.flow(i[side + "_in"]) for side in sides}
        T = {side + "_in": self.state(i[side + "_in"])["temperature"] for side in sides}
        unit = Exchanger(self.f, sides["hot"], sides["cold"], 0.0, _number(given, "wall_heat_capacity", uid), self.units[uid].options.get("flow", "counter_current") != "co_current")
        target = self.state(o["hot_out"])["temperature"]
        ends = (T["hot_in"] - self.state(o["cold_out"])["temperature"], target - T["cold_in"]) if unit.counter else (T["hot_in"] - T["cold_in"], target - self.state(o["cold_out"])["temperature"])
        if min(ends) <= 0:
            raise DiagramError("inventory_start", unit=uid)
        mean = (ends[0] - ends[1]) / math.log(ends[0] / ends[1]) if abs(ends[0] / ends[1] - 1) > 1e-6 else ends[0]
        unit.UA = abs(came["hot_in"].H - self.flow(o["hot_out"]).H) / mean
        start = self.steady(uid, lambda: unit.start(came, T, target))
        self.add(uid, unit, start, {k: i[k] for k in unit.inlets})
        self.holders += [(o["hot_out"], uid, "hot_out", "", True), (o["cold_out"], uid, "cold_out", "", True)]

    def _distillation_column(self, uid: str, given: dict[str, Any]) -> None:
        from .calc import Problem
        from .inventory.column import ColumnUnit

        u, profile = self.units[uid], (self.results.get("profiles") or {}).get(uid)
        if profile is None or u.options.get("condenser_type", "total") != "total" or set(self.out_of[uid]) != {"distillate", "bottoms"}:
            raise DiagramError("inventory_column", unit=uid)
        series = {k: v["values"] for k, v in profile["series"].items()}
        x = np.array([series[f"x_{cid}"] for cid in self.f.ids]).T
        L = np.array(series["liquid_flow"])
        N = len(L) - 2
        feeds = {port: int(u.specs["feed_stage" + ("" if port == "in" else "_" + port)].value) - 1 for port in self.into[uid]}
        if any(not 1 <= j <= N for j in feeds.values()):
            raise DiagramError("inventory_column", unit=uid)
        if given.get("tray_area") is not None:
            tray = {"area": _number(given, "tray_area", uid), "weir_length": _number(given, "weir_length", uid), "weir_height": _number(given, "weir_height", uid, closed=True)}
        else:
            tray = {"holdup": _number(given, "stage_holdup", uid), "tau": _number(given, "stage_time", uid)}
        P, bottom = self.state(self.out_of[uid]["distillate"])["pressure"], self.state(self.out_of[uid]["bottoms"])["pressure"]
        UA = _number(given, "condenser_UA", uid, 0.0, closed=True)
        T0, cooled = self.state(self.out_of[uid]["distillate"])["temperature"], abs(self.result(uid, "condenser_duty"))
        heater = _number(given, "reboiler_UA", uid, 0.0, closed=True)
        try:
            unit = ColumnUnit(self.f, N, P, feeds, self.result(uid, "reboiler_duty"), float(L[0]), tray, self.shape(uid, given, "drum_"), self.shape(uid, given, "sump_"), max((bottom - P) / N, 0.0),
                              UA, T0 - cooled / UA if UA else 298.15, _number(given, "vapour_volume", uid) if UA else 0.0, heater, _number(given, "wall_heat_capacity", uid) if heater else 0.0)
        except Problem as exc:
            raise DiagramError(exc.code, **exc.params) from exc
        self.add(uid, unit, unit.start(x, L[1:-1], _number(given, "drum_level", uid, 0.5, high=0.99), _number(given, "sump_level", uid, 0.5, high=0.99)), dict(self.into[uid]))
        self.holders += [(self.out_of[uid]["distillate"], uid, "distillate", "drum_level", False), (self.out_of[uid]["bottoms"], uid, "bottoms", "level", False)]

    def add(self, uid: str, unit: Any, start: np.ndarray, inlets: dict[str, str]) -> None:
        self.plant.add(uid, unit, start, inlets)

    # ---- streams
    def _connect(self) -> None:
        from .inventory.plant import Outlet
        from .inventory.units import Line, Tank

        p = self.plant
        ready: list[str] = []
        for u in self.fs.units:
            if u.type == "feed":
                for sid in self.out_of[u.id].values():
                    s, z = self.state(sid), self.z(sid)
                    p.feed(sid, s["molar_flow"], s["temperature"], s["pressure"], z, s["molar_enthalpy"] + float(self.f.Hf @ z))
                    ready.append(sid)
        # inventories put into a stream: `sid` ends in them and `sid'` goes on
        self.after: dict[str, str] = {}
        for sid, given in self.inserted.items():
            s, z, name = self.state(sid), self.z(sid), f"in {sid}"
            self.after[sid] = sid + "'"
            volume = _number(given, "volume", sid) if given["model"] != "tank" else 0.0
            if given["model"] == "delay":
                kind = self.phase(sid, sid)
                p.delay(sid + "'", sid, volume / self.f.phase(kind, s["temperature"], s["pressure"], z).v)
                continue
            if given["model"] == "tank":
                if self.phase(sid, sid) != "liquid":
                    raise DiagramError("inventory_two_phase", unit=sid)
                shape, level = self.shape(sid, given), _number(given, "level", sid, 0.5, high=0.99)
                tank = Tank(self.f, shape, s["pressure"], self.heating(sid, given, 0.0, s["temperature"]))
                held = level * shape.volume
                self.add(name, tank, tank.start(s["temperature"], z, held), {"in": sid})
                self.holders.append((sid + "'", name, "out", "level", False))
            else:
                line = Line(self.f, volume, s["pressure"], s["pressure"], self.phase(sid, sid), self.cells(sid, given, 20))
                self.add(name, line, self.steady(sid, lambda: line.start(self.flow(sid), s["temperature"])), {"in": sid})
                self.holders.append((sid + "'", name, "out", "", True))
        delays = [link for link in p.links if link[0] == "delay"]
        p.links = [link for link in p.links if link[0] != "delay"]
        rules = {k: v or {} for k, v in (self.request.get("outlets") or {}).items()}
        known = {sid.rstrip("'") for sid, *_ in self.holders}
        for sid in rules:
            if sid not in known:
                raise DiagramError("inventory_outlet", stream=sid)
        for sid, uid, port, quantity, own in self.holders:
            if own:
                p.outlet(sid, uid, port)
            else:
                given = rules.get(sid.rstrip("'"), {})
                kind, F = given.get("kind", "hold"), self.state(sid.rstrip("'"))["molar_flow"]
                if kind == "flow":
                    rule = Outlet("flow", F)
                elif kind == "hold":
                    rule = Outlet("hold", F, hold=_number(given, "strength", sid, HOLD), quantity=quantity)
                elif kind == "valve":
                    rule = self._valve(sid, uid, port, given, F)
                else:
                    raise DiagramError("invalid_option", target=sid, option="kind")
                p.outlet(sid, uid, port, rule)
            ready.append(sid)
        # units that act at once, as soon as everything that enters them is known
        waiting = [u for u in self.fs.units if u.type in INSTANT]
        done = set(ready)

        def end(sid: str) -> str:
            return self.after.get(sid, sid)

        while waiting or delays:
            moved = False
            for link in list(delays):
                if link[2] in done:
                    p.links.append(link)
                    delays.remove(link)
                    done.add(link[1])
                    moved = True
            for u in list(waiting):
                ins, outs = [end(s) for s in self.into[u.id].values()], self.out_of[u.id]
                if not all(s in done for s in ins):
                    continue
                if u.type == "mixer":
                    p.mix(next(iter(outs.values())), ins)
                elif u.type == "splitter":
                    F = self.state(ins[0].rstrip("'"))["molar_flow"]
                    p.divide(ins[0], {sid: self.state(sid)["molar_flow"] / F for sid in outs.values()}, u.id)
                else:
                    a, b = self.flow(ins[0].rstrip("'")), self.flow(outs["out"])
                    given = b.H - a.H
                    F = float(a.n.sum())
                    p.change(outs["out"], ins[0], u.id, given if u.type == "heater" else 0.0, given / F if u.type in ("pump", "compressor") else 0.0)
                done |= set(outs.values())
                waiting.remove(u)
                moved = True
            if not moved:
                raise DiagramError("inventory_loop", units=", ".join([u.id for u in waiting] + [link[2] for link in delays]))
        for (uid, port), sid in list(p.enter.items()):
            p.enter[uid, port] = sid if uid == f"in {sid}" else end(sid)
        p.products = [end(s) for u in self.fs.units if u.type == "product" for s in self.into[u.id].values()]

    def differences(self, plant: Any) -> list[tuple[str, float]]:
        """Largest difference of a component flow from the solved flowsheet at the start, as a share of the stream (T490)."""
        y = plant.begin()
        streams = plant.flows(0.0, y, plant.views(y), plant.inputs)[0]
        out = []
        for sid in self.streams:
            wanted = self.flow(sid).n
            out.append((sid, float(np.max(np.abs(streams[sid].n - wanted)) / wanted.sum())))
        return out

    def _valve(self, sid: str, uid: str, port: str, given: dict[str, Any], F: float) -> Any:
        """Valve sized for the steady flow at its opening. The pressure behind it: given, or found by following the stream to the next inventory or product."""
        from .inventory.fluid import opening_share, valve_flow
        from .inventory.plant import Outlet
        from .inventory.units import Vessel

        opening, kind = _number(given, "opening", sid, 0.5, high=1.0), given.get("characteristic", "linear")
        if kind not in ("linear", "equal_percentage"):
            raise DiagramError("invalid_option", target=sid, option="characteristic")
        source = self.plant.units[uid].view(self.plant.starts[uid]).out[port]
        to, lost, here = None, 0.0, sid.rstrip("'")
        behind = given.get("pressure_behind")
        if behind is None:
            P = self.state(here)["pressure"]
            while True:
                if here in self.inserted and here != sid.rstrip("'"):
                    break
                u = self.units[self.streams[here].to.unit]
                if u.type not in INSTANT:
                    if u.id in self.plant.units and isinstance(self.plant.units[u.id], Vessel):
                        to = u.id
                    break
                following = next(iter(self.out_of[u.id].values()))
                after = self.state(following)["pressure"]
                if u.type != "valve":
                    lost += self.state(here)["pressure"] - after
                here = following
            P = self.state(here)["pressure"]
            if to:
                P = self.plant.units[to].view(self.plant.starts[to]).values["pressure"]
            behind = P
        rule = Outlet("valve", 1.0, opening, _number({"p": behind}, "p", sid), to, lost, kind)
        full = valve_flow(opening_share(opening, kind), source.P, rule.P_down + lost, source.v, self.f.molar_mass(source.z), source.gas, rule.limit)
        if full <= 0:
            raise DiagramError("inventory_valve", stream=sid.rstrip("'"))
        rule.rate = F / full
        return rule


def _keys(plant: Any, setpoints: int) -> tuple[set[str], set[str]]:
    """Keys that can be measured and set."""
    ids = plant.f.ids
    y = plant.begin()
    views = plant.views(y)
    measure = {f"unit:{u}:{name}" for u, v in views.items() for name in v.values}
    measure |= {f"unit:{u}:{port}:x:{cid}" for u, v in views.items() for port in v.out for cid in ids}
    streams = [link[1] for link in plant.links if link[0] != "divide"] + [s for link in plant.links if link[0] == "divide" for s in link[2]]
    measure |= {f"stream:{s}:{what}" for s in streams for what in ("flow", "mass_flow", *(f"x:{cid}" for cid in ids))}
    put = set(plant.inputs) | {f"feed:{s}:x:{cid}" for s in plant.feeds for cid in ids} | {f"setpoint:{k}" for k in range(setpoints)}
    put |= {f"unit:{link[3]}:{s}" for link in plant.links if link[0] == "divide" for s in link[2]}
    put |= {f"product:{link[1]}:pressure" for link in plant.links if link[0] == "outlet" and (rule := plant.outlets.get((link[2], link[3]))) and rule.kind == "valve" and rule.to is None}
    return measure, put


def _schedule(plant: Any, request: dict[str, Any]) -> None:
    from .inventory.plant import PID, Step

    rules = request.get("controllers") or []
    measure, put = _keys(plant, len(rules))

    def known(key: Any, names: set[str], where: str) -> str:
        if key not in names:
            raise DiagramError("inventory_key", key=str(key), where=where)
        return key

    for k, c in enumerate(rules):
        name = f"controller {k + 1}"
        gain = c.get("gain")
        if not isinstance(gain, (int, float)) or isinstance(gain, bool) or not math.isfinite(gain) or gain == 0:
            raise DiagramError("out_of_range", target=name, spec="gain", min=None, max=None)
        output = known(c.get("output"), put, name)
        if output.startswith("setpoint:") and int(output[9:]) <= k:
            raise DiagramError("inventory_cascade", controller=k + 1)
        low, high = (0.0, 1.0) if output.startswith("outlet:") and plant.outlets[tuple(output.split(":")[1:])].kind == "valve" else (0.0 if output.startswith(("outlet:", "feed:")) else -math.inf, math.inf)
        plant.loops.append(PID(known(c.get("measure"), measure, name), output, float(gain), _number(c, "integral_time", name, math.inf), _number(c, "derivative_time", name, 0.0, closed=True),
                               c.get("setpoint"), low if c.get("lower") is None else float(c["lower"]), high if c.get("upper") is None else float(c["upper"]), _number(c, "filter", name, 10.0),
                               _number(c, "weight", name, 1.0, closed=True), c.get("tracking_time"), _number(c, "sensor_time", name, 0.0, closed=True), _number(c, "dead_time", name, 0.0, closed=True),
                               _number(c, "actuator_time", name, 0.0, closed=True)))
        if plant.loops[-1].lower >= plant.loops[-1].upper:
            raise DiagramError("out_of_range", target=name, spec="upper", min=plant.loops[-1].lower, max=None)
    if len({c.output for c in plant.loops}) < len(plant.loops):
        raise DiagramError("inventory_two_controllers")
    for k, c in enumerate(request.get("changes") or []):
        name, when = f"change {k + 1}", c.get("when")
        target = None if c.get("stop") else known(c.get("target"), put, name)
        if target in {loop.output for loop in plant.loops}:
            raise DiagramError("inventory_controlled", key=target)
        value = 0.0
        if target is not None:
            value = c.get("value")
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or (target.split(":")[0] in ("feed", "outlet", "product") and value < 0):
                raise DiagramError("out_of_range", target=name, spec="value", min=0, max=None)
        ramp = _number(c, "ramp", name, 0.0, closed=True)
        if when:
            plant.steps.append(Step(target, float(value), ramp, None, known(when.get("measure"), measure, name), bool(when.get("above", True)), _number(when, "value", name, None, low=-math.inf), name))
        else:
            plant.steps.append(Step(target, float(value), ramp, _number(c, "time", name, 0.0, closed=True), name=name))


UNITS = {"temperature": "K", "pressure": "Pa", "level": "m", "volume": "m3", "filled": "1", "duty": "W"}


def _unit(name: str) -> str:
    return "K" if name.startswith("stage_") or name.endswith("temperature") else UNITS.get(name.rsplit("_", 1)[-1], "1")


def dynamic_plant(doc: dict[str, Any], request: dict[str, Any], engine: EngineAdapter, progress: Any = None) -> dict[str, Any]:
    from .inventory.dae import DAEError

    issues: list[Issue] = []
    try:
        result = engine.simulate({k: v for k, v in doc.items() if k != "study"})
        if not result.converged:
            errors = [i for i in result.issues if i.severity is Severity.ERROR]
            return {"ok": False, "columns": {}, "issues": errors or [_issue(Severity.ERROR, "inventory_steady")]}
        duration = _number(request, "duration", "run")
        settle = _number(request, "settle", "run", 0.0, closed=True)
        points = int(_number(request, "points", "run", 200, low=10, high=2000, closed=True))
        first = _Builder(result.document, request)
        first.build()
        plant = first.plant
        _schedule(plant, request)
        _references(plant)
        if settle:
            steps, plant.steps = plant.steps, []
            before = plant.run(settle, 1e-6)
            if before.stop:
                raise DiagramError("inventory_settle", time=round(before.end, 1))
            plant.steps = steps
            _go_on(plant, before)
            _references(plant)
        rest = _drift(plant)
        away = max(first.differences(plant), key=lambda d: d[1], default=("", 0.0)) if not settle else ("", 0.0)
        run = plant.run(duration, 1e-6, progress=progress and (lambda t: progress({"step": round(100 * t / duration), "steps": 100, "columns": {}})))
    except DiagramError as exc:
        return {"ok": False, "columns": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except DAEError as exc:
        return {"ok": False, "columns": {}, "issues": [_issue(Severity.ERROR, "inventory_failed", time=round(exc.time, 3))]}
    if away[1] > 0.01:
        issues.append(_issue(Severity.WARNING, "inventory_difference", stream=away[0], share=float(f"{100 * away[1]:.2g}")))
    if rest > 1e-3:
        issues.append(_issue(Severity.WARNING, "inventory_drift", share=float(f"{100 * rest:.2g}")))
    issues += [_issue(Severity.WARNING, code, **params) for code, params in plant.issues]
    ends = sorted({0.0, run.end, *(run.end * k / points for k in range(points + 1)), *(t for t, _ in run.log)})
    rows = run.rows(ends)
    ids = plant.f.ids
    columns: dict[str, Any] = {"time": {"unit": "s", "values": ends}}
    for uid, view in rows[0][1].items():
        for name in view.values:
            if name != "filled" or not name.startswith("stage_"):
                columns[f"unit:{uid}:{name}"] = {"unit": _unit(name), "values": [r[1][uid].values[name] for r in rows]}
    for sid in rows[0][2]:
        total = [float(r[2][sid].n.sum()) for r in rows]
        columns[f"stream:{sid}:flow"] = {"unit": "mol/s", "values": total}
        for i, cid in enumerate(ids):
            columns[f"stream:{sid}:x:{cid}"] = {"unit": "1", "values": [float(r[2][sid].n[i]) / F if F > 0 else None for r, F in zip(rows, total)]}
    for k, c in enumerate(plant.loops):
        for j, what in enumerate(("measured", "setpoint", "", "output")):
            if what:
                columns[f"{what}:{k}"] = {"unit": "", "values": [r[4][k][j] for r in rows]}
        columns[f"measured:{k}"]["unit"] = columns[f"setpoint:{k}"]["unit"] = columns.get(c.measure, {}).get("unit", "1")
        kind = c.output.split(":")
        columns[f"output:{k}"]["unit"] = {"duty": "W", "reflux": "mol/s", "flow": "mol/s"}.get(kind[-1], _unit(kind[-1]))
    energy = abs(run.energy_gap) / max(abs(float(run.moved[len(ids)])), sum(float(np.sum(u.E)) for u in plant.units.values()), 1.0)
    values = {"material_error": {"value": abs(run.material_error), "unit": "1"}, "energy_error": {"value": energy, "unit": "1"}, "steps": {"value": run.steps, "unit": "1"}, "end_time": {"value": run.end, "unit": "s"}}
    return {"ok": True, "columns": columns, "values": values, "issues": issues + list(first.th.issues),
            "events": [{"time": t, "name": s.name, "target": s.target, "value": s.to} for t, s in run.log], "stopped": run.stop}


def _references(plant: Any) -> None:
    """Start values that the rules at the outlets keep."""
    views = {uid: unit.view(plant.starts[uid]) for uid, unit in plant.units.items()}
    for (uid, _), rule in plant.outlets.items():
        if rule.kind == "hold":
            rule.reference = views[uid].values[rule.quantity]


def _go_on(plant: Any, run: Any) -> None:
    """Make the end of a run the start of the next one."""
    y = run.last
    _, views, streams, given, loops = run.rows([run.end])[0]
    for uid in plant.units:
        plant.starts[uid] = y[plant.slices[uid]].copy()
    for link in plant.links:
        if link[0] == "outlet" and (rule := plant.outlets.get((link[2], link[3]))) and rule.kind == "hold":
            plant.inputs[f"outlet:{link[2]}:{link[3]}"] = float(streams[link[1]].n.sum())
    for c, row in zip(plant.loops, loops):
        if c.output in plant.inputs:
            plant.inputs[c.output] = row[4]
    plant.issues.clear()


def _drift(plant: Any) -> float:
    """Largest relative change of an inventory in the time that its feed needs to fill it (T490); 0 at a steady state."""
    y = plant.begin()
    plant.quick = 1.0
    d = plant.f_(0.0, y)
    views = plant.views(y)
    streams, left = plant.flows(0.0, y, views, plant._control(0.0, y, views, plant.inputs)[0])
    worst = 0.0
    for uid, unit in plant.units.items():
        came = sum(float(streams[sid].n.sum()) for (u, _), sid in plant.enter.items() if u == uid)
        part = d[plant.slices[uid]]
        if came > 0:
            states = np.flatnonzero(unit.mass)
            rates = part[states]
            scale = np.where(unit.typical[states] > 1e3 * unit.typical[0], came * 8.314 * 300 * 30, came)
            worst = max(worst, float(np.max(np.abs(rates[: plant.f.nc] / scale[: plant.f.nc]))))
    return worst
