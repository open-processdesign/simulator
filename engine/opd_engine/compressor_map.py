"""Compressor performance maps: speed lines, surge and choke limits, operating point (T202, T203).

`compressor_map(doc, request)` reads a solved gas stream of the document and a map that the user
enters or imports (SI, speed in rpm or any one unit of speed):

    {"type": "rate", "stream", "speed", "lines", "reference"?}        # discharge at a given speed
    {"type": "speed", "stream", "pressure", "lines", "reference"?}    # speed for a discharge pressure
    "lines": [{"speed", "points": [{"flow", "head", "efficiency"}, ...]}, ...]   # m3/s at the inlet,
                                                      # polytropic head in J/kg, polytropic efficiency
    "reference": {"temperature", "molar_mass", "compressibility"?}    # inlet gas of the map

The first and last point of every speed line are its surge and choke limits (T203).

Corrected speed and flow (T202). Machines run alike at equal flow coefficient Q/N and equal machine
Mach number N/a (ASME PTC 10-1997, similarity; Lüdtke, *Process Centrifugal Compressors*, Springer,
2004, ch. 2). With s = √[(Z R T/M) / (Z R T/M)_ref] of the inlet gases and the same isentropic
exponent, N_c = N/s, Q_c = Q/s and head = s² · head_c. Without a reference the map is taken to be
drawn for the inlet gas of the stream (s = 1).

Along a line, head and efficiency are monotone cubic splines of the flow (as the pump curves). Between
two lines both limits are linear in the speed, and head/N² and efficiency are interpolated at equal
relative distance between surge and choke; lines that follow the fan laws are met exactly. Nothing is
extrapolated beyond the lines or the points.

Discharge state: the polytropic path dh = v dP/η of the real gas. With the polytropic head w = ∫ v dP
as the variable, h = h₁ + w/η is exact and dP/dw = 1/v is integrated by the Runge–Kutta method.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number
from .pumps import _Monotone

_R = 8.31446261815324
_STEPS = 16


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


def _finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


class SpeedLine:
    def __init__(self, line: Any) -> None:
        points = line.get("points") if isinstance(line, dict) else None
        if not isinstance(points, list) or len(points) < 3 or not _finite(line.get("speed")) or line["speed"] <= 0:
            raise DiagramError("compressor_map_points")
        for p in points:
            if not isinstance(p, dict) or not all(_finite(p.get(k)) and p[k] > 0 for k in ("flow", "head", "efficiency")) or p["efficiency"] > 1:
                raise DiagramError("compressor_map_points")
        rows = sorted(points, key=lambda p: p["flow"])
        if any(b["flow"] <= a["flow"] for a, b in zip(rows, rows[1:])):
            raise DiagramError("compressor_map_points")
        self.speed = float(line["speed"])
        self.flows = [float(p["flow"]) for p in rows]
        self.surge, self.choke = self.flows[0], self.flows[-1]
        self.head = _Monotone(self.flows, [float(p["head"]) for p in rows])
        self.efficiency = _Monotone(self.flows, [float(p["efficiency"]) for p in rows])


class CompressorMap:
    """Speed lines in corrected quantities."""

    def __init__(self, lines: Any) -> None:
        if not isinstance(lines, list) or len(lines) < 2:
            raise DiagramError("compressor_map_points")
        self.lines = sorted((SpeedLine(x) for x in lines), key=lambda x: x.speed)
        if any(b.speed <= a.speed for a, b in zip(self.lines, self.lines[1:])):
            raise DiagramError("compressor_map_points")

    @property
    def speeds(self) -> tuple[float, float]:
        return self.lines[0].speed, self.lines[-1].speed

    def _between(self, speed: float) -> tuple[SpeedLine, SpeedLine, float]:
        k = next((k for k in range(len(self.lines) - 1) if speed <= self.lines[k + 1].speed), len(self.lines) - 2)
        a, b = self.lines[k], self.lines[k + 1]
        return a, b, (speed - a.speed) / (b.speed - a.speed)

    def limits(self, speed: float) -> tuple[float, float]:
        """Surge and choke flow at a speed."""
        a, b, w = self._between(speed)
        return (1 - w) * a.surge + w * b.surge, (1 - w) * a.choke + w * b.choke

    def at(self, speed: float, flow: float) -> tuple[float, float]:
        """Head and efficiency; a flow beyond surge or choke takes the value at that limit."""
        a, b, w = self._between(speed)
        surge, choke = self.limits(speed)
        share = min(max((flow - surge) / (choke - surge), 0.0), 1.0)
        qa, qb = (x.surge + share * (x.choke - x.surge) for x in (a, b))
        head = speed**2 * ((1 - w) * a.head(qa) / a.speed**2 + w * b.head(qb) / b.speed**2)
        return head, (1 - w) * a.efficiency(qa) + w * b.efficiency(qb)

    def speed_for(self, flow: float, head: float, n: int = 200) -> float | None:
        """Lowest speed that gives the head at a flow (surge and choke limits are not checked here)."""
        from scipy.optimize import brentq

        lo, hi = self.speeds
        gap = lambda speed: self.at(speed, flow)[0] - head  # noqa: E731
        grid = [lo + (hi - lo) * k / n for k in range(n + 1)]
        values = [gap(s) for s in grid]
        for k, v in enumerate(values):
            if v == 0:
                return grid[k]
            if k and values[k - 1] < 0 < v:
                return float(brentq(gap, grid[k - 1], grid[k], xtol=1e-10 * hi, rtol=1e-12))
        return None


# ---------------------------------------------------------------------- gas

class _Gas:
    """The inlet gas of the stream and its polytropic compression."""

    def __init__(self, th: Any, zs: list[float], T: float, P: float, name: str) -> None:
        self.th, self.zs, self.P, self.name = th, zs, P, name
        try:
            res = th.flash_raw(zs, T=T, P=P)
        except Exception as exc:  # noqa: BLE001
            raise DiagramError("diagram_no_equilibrium") from exc
        self.V = self._volume(res)
        self.H = float(res.H())
        self.M = sum(z * m for z, m in zip(zs, th.constants.MWs)) / 1000.0  # kg/mol
        self.a2 = P * self.V / self.M  # Z R T/M, J/kg

    def _volume(self, res: Any) -> float:
        from .adapters.reference import _supercritical, _vapor_fraction

        phase = res.liquid0 if _supercritical(res) else res.gas
        if phase is None or _vapor_fraction(res) < 1 - 1e-8:
            raise DiagramError("compressor_map_gas", stream=self.name)
        return float(phase.V())

    def _specific(self, P: float, H: float) -> float:
        return self._volume(self.th.flash_raw(self.zs, P=P, H=H))

    def compress(self, head: float, eta: float) -> tuple[float, float]:
        """Discharge pressure and temperature for a polytropic head in J/kg."""
        total, step = head * self.M, head * self.M / _STEPS
        slope = lambda w, lnP: 1.0 / (math.exp(lnP) * self._specific(math.exp(lnP), self.H + w / eta))  # noqa: E731
        w, y = 0.0, math.log(self.P)
        for _ in range(_STEPS):
            k1 = slope(w, y)
            k2 = slope(w + step / 2, y + step * k1 / 2)
            k3 = slope(w + step / 2, y + step * k2 / 2)
            k4 = slope(w + step, y + step * k3)
            w, y = w + step, y + step * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        P = math.exp(y)
        return P, float(self.th.flash_raw(self.zs, P=P, H=self.H + total / eta).T)

    def head_to(self, P: float, eta: float) -> float:
        """Polytropic head in J/kg up to a pressure."""
        from .adapters.pressure_equipment import polytropic_enthalpy

        H = polytropic_enthalpy(self.H, self.P, P, eta, self._specific)
        return eta * (H - self.H) / self.M


def _speed_ratio(gas: _Gas, reference: Any) -> float:
    if reference is None:
        return 1.0
    if not isinstance(reference, dict):
        raise DiagramError("invalid_option", target="compressor_map", option="reference")
    T, M = _number(reference, "temperature"), _number(reference, "molar_mass")
    Z = _number(reference, "compressibility") if reference.get("compressibility") is not None else 1.0
    return math.sqrt(gas.a2 / (Z * _R * T / M))


def compressor_catalog():
    """Equinor eCalc advanced example, transformed from m3/h and metres to SI."""
    url = "https://github.com/equinor/ecalc/blob/854880c833f6fdcd60e0ed34b465dff52d68b54c/"
    rows = {
        7500: [(3000, 8500, .72), (3500, 8000, .75), (4000, 7500, .74), (4500, 6500, .70)],
        10500: [(4100, 16500, .72), (4600, 16000, .73), (5000, 15500, .74),
                (5500, 14500, .74), (6000, 13500, .72), (6500, 12000, .70)],
    }
    lines = [{"speed": speed, "points": [{"flow": flow/3600, "head": head*9.80665,
                                         "efficiency": eff} for flow, head, eff in points]}
             for speed, points in rows.items()]
    return {"ecalc-advanced": {
        "source": url + "src/libecalc/examples/advanced/compressor_chart.csv",
        "attribution": "Equinor eCalc", "licence": "LGPL-3.0", "licence_url": url + "LICENSE",
        "kind": "illustrative", "limits": "chart_endpoints_only",
        "units": {"flow": "m3/s", "head": "J/kg", "speed": "rpm", "efficiency": "1"},
        "speed_range": [min(rows), max(rows)], "lines": lines}}


def _calculate(gas: _Gas, mass_flow: float, name: str, request: dict[str, Any]) -> dict[str, Any]:
    kind = request["type"]
    lines = request.get("lines")
    if "map_id" in request:
        record = compressor_catalog().get(str(request["map_id"]))
        if lines is not None or record is None:
            raise DiagramError("invalid_option", target=name, option="map_id")
        lines = record["lines"]
    table = CompressorMap(lines)
    s = _speed_ratio(gas, request.get("reference"))
    flow = mass_flow / gas.M * gas.V
    lo, hi = table.speeds
    issues: list[Issue] = []
    drawn = {
        "lines": [{"speed": x.speed * s, "flow": [q * s for q in grid], "head": [x.head(q) * s * s for q in grid],
                   "efficiency": [x.efficiency(q) for q in grid]}
                  for x in table.lines for grid in [[x.surge + (x.choke - x.surge) * k / 24 for k in range(25)]]],
    }
    edge = [lo + (hi - lo) * k / 24 for k in range(25)]
    for key, side in (("surge", 0), ("choke", 1)):
        flows = [table.limits(n)[side] for n in edge]
        drawn[key] = {"speed": [n * s for n in edge], "flow": [q * s for q in flows],
                      "head": [table.at(n, q)[0] * s * s for n, q in zip(edge, flows)]}
    empty = {"ok": True, "issues": issues, "values": {}, "compressor_map": drawn}

    if kind == "rate":
        corrected = _number(request, "speed") / s
        if not lo * (1 - 1e-9) <= corrected <= hi * (1 + 1e-9):
            issues.append(_issue(Severity.ERROR, "compressor_map_speed", stream=name, min=round(lo * s, 1), max=round(hi * s, 1)))
            return empty
        corrected = min(max(corrected, lo), hi)
    else:
        target = _number(request, "pressure")
        if target <= gas.P:
            raise DiagramError("out_of_range", target="pressure", spec="pressure", min=gas.P, max=None)
        # The head needed depends weakly on the efficiency, which depends on the speed.
        eta, corrected = table.at((lo + hi) / 2, flow / s)[1], None
        for _ in range(50):
            needed = gas.head_to(target, eta) / s**2
            found = table.speed_for(flow / s, needed)
            if found is None:
                lowest = table.at(lo, flow / s)[0]
                issues.append(_issue(Severity.ERROR, "compressor_map_head_low" if needed > lowest else "compressor_map_head_high", stream=name))
                return empty
            new = table.at(found, flow / s)[1]
            done = corrected is not None and abs(new - eta) < 1e-10
            eta, corrected = new, found
            if done:
                break

    surge, choke = (q * s for q in table.limits(corrected))
    if flow > choke * (1 + 1e-9):
        issues.append(_issue(Severity.ERROR, "compressor_map_choke", stream=name))
        return {**empty, "values": {"speed": {"value": corrected * s, "unit": "1"}, "flow": {"value": flow, "unit": "m3/s"},
                                    "choke_flow": {"value": choke, "unit": "m3/s"}, "surge_flow": {"value": surge, "unit": "m3/s"}}}
    through = max(flow, surge)
    head_c, eta = table.at(corrected, through / s)
    head = head_c * s * s
    P, T = gas.compress(head, eta)
    recycle = through - flow
    if recycle > 1e-9 * surge:
        issues.append(_issue(Severity.WARNING, "compressor_map_surge", stream=name))
    elif flow < 1.1 * surge:
        issues.append(_issue(Severity.WARNING, "compressor_map_surge_margin", stream=name))
    q = lambda v, unit: {"value": v, "unit": unit}  # noqa: E731
    values = {
        "speed": q(corrected * s, "1"), "flow": q(flow, "m3/s"), "head": q(head, "J/kg"), "efficiency": q(eta, "1"),
        "discharge_pressure": q(P, "Pa"), "pressure_ratio": q(P / gas.P, "1"), "discharge_temperature": q(T, "K"),
        "power": q(through / gas.V * gas.M * head / eta, "W"),
        "surge_flow": q(surge, "m3/s"), "choke_flow": q(choke, "m3/s"),
        "surge_margin": q(flow / surge - 1, "1"), "choke_margin": q(1 - flow / choke, "1"),
        "corrected_speed": q(corrected, "1"), "corrected_flow": q(flow / s, "m3/s"),
        "machine_flow": q(through, "m3/s"),
    }
    if recycle > 1e-9 * surge:
        values["recycle_flow"] = q(recycle, "m3/s")
    return {**empty, "values": values}


def compressor_map(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Operating point of a compressor on its map for a solved gas stream. Never raises."""
    from .adapters.reference import _Thermo
    from .models import load

    try:
        if request.get("type") not in ("rate", "speed"):
            raise DiagramError("invalid_option", target="compressor_map", option="type")
        name = request.get("stream")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") or not (stream.get("mass_flow") or {}).get("value"):
            raise DiagramError("safety_need_results", stream=name)
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
                   "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
                   "units": [], "streams": []})
        if fs.thermo.package == "IAPWS97":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        th = _Thermo(fs)
        zs = [max(stream["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
        zs = [z / sum(zs) for z in zs]
        gas = _Gas(th, zs, stream["temperature"]["value"], stream["pressure"]["value"], name)
        result = _calculate(gas, stream["mass_flow"]["value"], name, request)
        return {**result, "issues": [*th.issues, *result["issues"]]}
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ValueError, ArithmeticError) as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "issues": [_issue(Severity.ERROR, code, **params)]}
