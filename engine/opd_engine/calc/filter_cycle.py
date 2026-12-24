"""Filter area, cycle and cake for a filter of the solved flowsheet (T449).

Cake filtration at constant pressure (Ruth): t = K (V/A)²/2 + B (V/A), K = µ α c/ΔP, B = µ R_m/ΔP, with the solids c caught per
volume of filtrate and α = α_1 (ΔP/1 bar)^s. The filtrate, the caught solids and the liquid left in the cake are those of the
flowsheet's filter unit; its split is not changed.

batch
    Equal cycles of filtration, washing at a given share of the filtrate volume and turnaround. Washing runs at the final rate of
    filtration times `wash_rate_share` (1 when the wash takes the way of the filtrate, 1/4 for the through-washing of a plate and frame
    press: half the area and twice the cake). Either the filtration time or the area of each filter is given; `best_time` is the time of the largest
    mean rate, d/dt[V/(t + t_w + t_d)] = 0, that is K v²(1/2 + w) = t_d with v = V/A and w the wash volume ratio over `wash_rate_share`.
drum
    Every turn of duration t_c filters for the submerged share f: v = V/A per turn from t = f t_c.
"""

from __future__ import annotations

import math
from typing import Any

from ..unit_models import particles
from .core import Problem, answer, choice, known, number, optional, q


def per_area(time: float, K: float, B: float) -> float:
    """Filtrate volume per area after `time`: root of K v²/2 + B v = t."""
    return 2 * time / (B + math.sqrt(B * B + 2 * K * time))


def constants(viscosity: float, drop: float, solids: float, resistance: float, medium: float, exponent: float) -> tuple[float, float, float]:
    """(K [s/m²], B [s/m], α [m/kg])."""
    alpha = resistance * (drop / 1e5) ** exponent
    return viscosity * alpha * solids / drop, viscosity * medium / drop, alpha


def filter_cycle(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("unit", "mode", "pressure_drop", "cake_resistance", "compressibility", "medium_resistance", "cake_porosity", "wash_ratio", "wash_rate_share",
                    "turnaround_time", "filtration_time", "filter_area", "filters", "drum_turn_time", "submerged_share"))
    results, uid = doc.get("results") or {}, request.get("unit")
    unit = next((u for u in doc.get("units", []) if u["id"] == uid), None)
    if unit is None or unit["type"] != "filter" or not results.get("converged"):
        raise Problem("filter_cycle_unit")
    streams = {s["from"]["port"]: results["streams"].get(s["id"]) or {} for s in doc["streams"] if s["from"]["unit"] == uid}
    filtrate, cake = streams.get("filtrate", {}), streams.get("cake", {})
    held = cake.get("solids") or {}
    if not held or any(k not in filtrate for k in ("volumetric_flow", "viscosity")):
        raise Problem("filter_cycle_unit")
    flow, viscosity = filtrate["volumetric_flow"]["value"], filtrate["viscosity"]["value"]
    dry = particles.mass(held)
    drop = number(request, "pressure_drop")
    K, B, alpha = constants(viscosity, drop, dry / flow, number(request, "cake_resistance"), number(request, "medium_resistance", 0.0, closed=True), number(request, "compressibility", 0.0, high=1.0, closed=True))
    porosity, volume = optional(request, "cake_porosity", high=0.95), None
    if all(s.get("density") for s in held.values()):
        volume = particles.volume(held) / dry
    mode = choice(request, "mode", ("batch", "drum"), "batch")
    if mode == "batch":
        wash = number(request, "wash_ratio", 0.0, closed=True) / number(request, "wash_rate_share", 1.0, high=1.0)
        down = number(request, "turnaround_time", 0.0, closed=True)
        count = int(number(request, "filters", 1, high=1000, whole=True))
        time, area = optional(request, "filtration_time"), optional(request, "filter_area")
        if (time is None) == (area is None):
            raise Problem("filter_cycle_basis")

        def cycle(v: float) -> tuple[float, float]:
            """(filtration time, whole cycle) for the filtrate v per area."""
            t = K * v * v / 2 + B * v
            return t, t + wash * v * (K * v + B) + down

        if time is None:  # flow = n A v / cycle(v)
            need = flow / (count * area)
            top = 1 / need  # v/cycle > need: K v² (1/2 + w) + (B (1 + w) − 1/need) v + down = 0, larger root for the longer cycle
            a, b = K * (0.5 + wash), B * (1 + wash) - top
            root = b * b - 4 * a * down
            if b >= 0 or root < 0:
                raise Problem("filter_cycle_small", least=float(f"{flow * (B * (1 + wash) + 2 * math.sqrt(a * down)) / count:.4g}"))
            v = (-b + math.sqrt(root)) / (2 * a)
        else:
            v = per_area(time, K, B)
        t, whole = cycle(v)
        area = flow * whole / (v * count) if time is not None else area
        best = math.sqrt(down / (K * (0.5 + wash))) if down else 0.0
        values = {"filter_area": q(area, "m2"), "filtration_time": q(t, "s"), "washing_time": q(whole - t - down, "s"), "cycle_time": q(whole, "s"),
                  "filtrate_per_cycle": q(v * area, "m3"), "cake_per_cycle": q(v * area * dry / flow, "kg")}
        if down:
            least = flow * cycle(best)[1] / (best * count)
            values |= {"best_time": q(cycle(best)[0], "s"), "least_area": q(least, "m2")}
        steps = [t * k / 40 for k in range(41)]
        columns = {"time": {"unit": "s", "values": steps}, "filtrate": {"unit": "m3", "values": [area * per_area(x, K, B) if x else 0.0 for x in steps]}}
        spread = area * count
    else:
        turn, share = number(request, "drum_turn_time"), number(request, "submerged_share", high=0.95)
        v = per_area(share * turn, K, B)
        spread = flow * turn / v
        values = {"filter_area": q(spread, "m2"), "filtration_time": q(share * turn, "s"), "cycle_time": q(turn, "s")}
        turns = [turn * (0.25 + 3.75 * k / 40) for k in range(41)]
        columns = {"drum_turn_time": {"unit": "s", "values": turns}, "filter_area": {"unit": "m2", "values": [flow * x / per_area(share * x, K, B) for x in turns]}}
    values |= {"specific_cake_resistance": q(alpha, "m/kg"), "filtrate_flux": q(flow / spread, "m/s"), "cake_load": q(v * dry / flow, "kg/m2"), "medium_share": q(B * v / (K * v * v / 2 + B * v), "1")}
    if porosity is not None and volume is not None:
        values["cake_thickness"] = q(v * dry / flow * volume / (1 - porosity), "m")
    return answer(values, columns=columns)
