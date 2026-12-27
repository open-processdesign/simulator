"""Equipment cost of a solved flowsheet (T154), module costing method.

`costing(doc, request)` reads the sizes in the `results` of a simulated document. Turton, Bailie,
Whiting, Shaeiwitz & Bhattacharyya, *Analysis, Synthesis, and Design of Chemical Processes*,
appendix A (base year 2001, CEPCI 397):

    log10 Cp° = K1 + K2 log10 A + K3 (log10 A)²      carbon steel, ambient pressure
    C_BM = Cp° (B1 + B2 F_M F_P)                     installed, "bare module"
    C_TM = 1.18 Σ C_BM                               plus contingency and fee
    C_GR = C_TM + 0.5 Σ C_BM,base                    plus auxiliary facilities (new site)

Request, all optional: {"cepci": number (else economics.estimate_cepci, else 397),
"materials": {unit: "CS" | "SS"}, "heat_transfer_coefficient": W/m²/K, "column_extra_height": m}

A size above the range of a correlation is split into equal parallel items. Below the range the
smallest item is scaled with the six-tenths rule and the row is marked `extrapolated`.

Our assumptions: a heater, cooler, condenser or reboiler gets an area from the utility that
`utilities` picks, the log-mean temperature difference and one heat transfer coefficient
(500 W/m²/K); reactor vessels have a height of three diameters; a column has 4 m on top of its
active height. Vessels stand upright.

Equipment that the book's table here lacks (T502) is priced from DOE/NETL-2002/1169 (`calc/equipment_price.py`): crushers, ball mills,
bag filters, rotary and tray dryers and evaporators, with the installed cost printed there as the bare module cost. A rotary dryer is sized
by the surface of its shell. Packed, trickle and stirred gas-liquid reactors are vessels of the bed or liquid volume, without catalyst.

`traces` holds the calculation steps of each row, under "<unit>/<equipment>", and of the totals, under "total", in the format of
`adapters/trace.py` (T1407, D916). The numbers are the variables of the calculation, noted where it uses them.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.trace import q, step, table, trace
from .diagrams import DiagramError, _issue, _number

BASE_CEPCI = 397.0
_VESSEL_MATERIAL = {"CS": 1.0, "SS": 3.1}
_EXCHANGER_MATERIAL = {"CS": 1.0, "SS": 2.7}
#: K1–K3, smallest and largest capacity, B1, B2 (or 0 and the module factor), material factors,
#: C1–C3 of the pressure factor with the gauge pressure (bar) from which it counts.
#: K1–K3 and ranges: compared with the table A.1 transcription in OpenPyTEA 3.2.3 (D088). Module
#: factors of turbines (stainless), trays and loose packing are not confirmed by an open source.
_DATA: dict[str, dict[str, Any]] = {
    "centrifugal_pump": {"K": (3.3892, 0.0536, 0.1538), "range": (1, 300), "unit": "kW", "B": (1.89, 1.35),
                         "materials": {"CS": 1.6, "SS": 2.3}, "C": (-0.3935, 0.3957, -0.00226), "from": 10, "to": 100},
    "centrifugal_compressor": {"K": (2.2897, 1.3604, -0.1027), "range": (450, 3000), "unit": "kW", "B": (0.0, 1.0),
                               "materials": {"CS": 2.8, "SS": 5.8}},
    "electric_drive": {"K": (1.9560, 1.7142, -0.2282), "range": (75, 2600), "unit": "kW", "B": (0.0, 1.5),
                       "materials": {"CS": 1.0, "SS": 1.0}},
    "axial_gas_turbine": {"K": (2.7051, 1.4398, -0.1776), "range": (100, 4000), "unit": "kW", "B": (0.0, 1.0),
                          "materials": {"CS": 3.5, "SS": 6.1}},
    "fixed_tube_sheet": {"K": (4.3247, -0.3030, 0.1634), "range": (10, 1000), "unit": "m2", "B": (1.63, 1.66),
                         "materials": _EXCHANGER_MATERIAL, "C": (0.03881, -0.11272, 0.08183), "from": 5, "to": 140},
    "kettle_reboiler": {"K": (4.4646, -0.5277, 0.3955), "range": (10, 100), "unit": "m2", "B": (1.63, 1.66),
                        "materials": _EXCHANGER_MATERIAL, "C": (0.03881, -0.11272, 0.08183), "from": 5, "to": 140},
    "fired_heater": {"K": (7.3488, -1.1666, 0.2028), "range": (1000, 100000), "unit": "kW", "B": (0.0, 1.0),
                     "materials": {"CS": 2.1, "SS": 2.8}, "C": (0.1347, -0.2368, 0.1021), "from": 10, "to": 200},
    "vertical_vessel": {"K": (3.4974, 0.4485, 0.1074), "range": (0.3, 520), "unit": "m3", "B": (2.25, 1.82),
                        "materials": _VESSEL_MATERIAL},
    "sieve_trays": {"K": (2.9949, 0.4465, 0.3961), "range": (0.07, 12.3), "unit": "m2", "B": (0.0, 1.0),
                    "materials": {"CS": 1.0, "SS": 1.8}},
    "loose_packing": {"K": (2.4493, 0.9744, 0.0055), "range": (0.03, 628), "unit": "m3", "B": (0.0, 1.0),
                      "materials": {"CS": 4.1, "SS": 7.1}},
}
_COMPRESSORS = {"compressor", "polytropic_compressor", "multistage_compressor", "rated_compressor"}
_REACTORS = {"cstr", "pfr"}
#: Units priced from the open tables: (equipment, result that sizes it).
_OPEN = {"bag_filter": ("fabric_filter", "filter_area"), "crusher": ("gyratory_crusher", "power"), "ball_mill": ("ball_mill", "power"),
         "batch_dryer": ("tray_dryer", "drying_surface")}


def _base_cost(data: dict[str, Any], size: float) -> float:
    k1, k2, k3 = data["K"]
    s = math.log10(size)
    return 10 ** (k1 + k2 * s + k3 * s * s)


def _vessel_wall(gauge: float, diameter: float) -> tuple[float, float | None]:
    """Pressure factor and the wall thickness (m) that it comes from; no thickness under vacuum."""
    if gauge < -0.5:
        return 1.25, None
    if gauge + 1 >= 850 / 0.6:
        raise DiagramError("cost_pressure", pressure=gauge)
    thickness = (gauge + 1) * diameter / (2 * (850 - 0.6 * (gauge + 1))) + 0.00315
    return max(1.0, thickness / 0.0063), thickness


def vessel_pressure_factor(gauge: float, diameter: float) -> float:
    """Wall thickness against the 6.3 mm minimum (ASME, carbon steel); gauge pressure in bar."""
    return _vessel_wall(gauge, diameter)[0]


def _tray_factor(trays: float) -> float:
    """Few trays cost more each (below 20)."""
    s = math.log10(trays)
    return 10 ** (0.4771 + 0.08561 * s - 0.3473 * s * s) if trays < 20 else 1.0


def _log_mean(a: float, b: float) -> float:
    return a if abs(a - b) < 1e-9 * max(a, b) else (a - b) / math.log(a / b)


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


class _Costing:
    def __init__(self, doc: dict[str, Any], request: dict[str, Any]) -> None:
        from .utilities import _catalogue, utilities

        self.doc = doc
        results = doc.get("results") or {}
        if not results.get("converged") or not results.get("units"):
            raise DiagramError("costing_needs_results")
        self.results = results["units"]
        cepci = request.get("cepci") or (doc.get("economics") or {}).get("estimate_cepci") or BASE_CEPCI
        self.cepci = _number({"cepci": cepci}, "cepci")
        self.coefficient = _number({"heat_transfer_coefficient": 500.0, **request}, "heat_transfer_coefficient")
        self.extra_height = _number({"column_extra_height": 4.0, **request}, "column_extra_height")
        materials = request.get("materials") or {}
        units = {u["id"] for u in doc.get("units", [])}
        if not isinstance(materials, dict) or set(materials) - units or set(materials.values()) - {"CS", "SS"}:
            raise DiagramError("cost_material")
        self.materials = materials
        self.pressures: dict[str, float] = {}
        for s in doc.get("streams", []):
            P = ((results.get("streams", {}).get(s["id"]) or {}).get("pressure") or {}).get("value")
            if P is not None:
                for end in (s["from"], s["to"]):
                    self.pressures[end["unit"]] = max(self.pressures.get(end["unit"], 0.0), P)
        plan = utilities(doc, {})
        self.loads = {load["id"]: load for load in plan["loads"]}
        self.catalogue = _catalogue({})
        self.rows: list[dict[str, Any]] = []
        self.traces: dict[str, dict[str, Any]] = {}
        self.issues: list[Issue] = []

    def warn(self, code: str, unit: str, **params: Any) -> None:
        self.issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", unit), {"target": unit, **params}))

    def add(self, unit: str, kind: str, size: float, count: int = 1, pressure_factor: float | None = None,
            quantity_factor: float = 1.0, steps: list[dict[str, Any]] | None = None) -> None:
        """One line of the estimate; `count` items of `size`. `steps` say where the size and the factors come from."""
        if size <= 0:
            return
        data = _DATA[kind]
        smallest, largest = data["range"]
        parallel = max(1, math.ceil(size / largest - 1e-9))
        each, extrapolated = size / parallel, size < smallest
        on_curve = max(each, smallest)
        curve = _base_cost(data, on_curve)
        cost = curve * (each / smallest) ** 0.6 if extrapolated else curve
        items = count * parallel
        dimension = data["unit"]
        steps = [*(steps or [step("cost.size_from_result", {"capacity": q(size, dimension)})])]
        if parallel > 1:
            steps.append(step("cost.parallel_items", {
                "capacity": q(size, dimension), "largest_capacity": q(largest, dimension), "parallel_items": q(parallel, "1"),
                "capacity_each": q(each, dimension)}))
        steps.append(step("cost.base_curve", {
            "capacity_on_curve": q(on_curve, dimension), **{f"K{i}": q(k, "1") for i, k in enumerate(data["K"], 1)},
            "curve_cost": q(curve, "USD")}, limits={"capacity_on_curve": (smallest, largest)}))
        if extrapolated:
            steps.append(step("cost.six_tenths", {
                "capacity_each": q(each, dimension), "smallest_capacity": q(smallest, dimension), "curve_cost": q(curve, "USD"),
                "base_cost": q(cost, "USD")}))
        gauge = self.pressures.get(unit, 0.0) / 1e5 - 1.01325
        factor = pressure_factor or 1.0
        if "C" in data and gauge > data["from"]:
            if gauge > data["to"]:
                self.warn("cost_pressure", unit, pressure=round(gauge, 1))
                return
            c1, c2, c3 = data["C"]
            s = math.log10(gauge)
            factor = max(1.0, 10 ** (c1 + c2 * s + c3 * s * s))
            steps.append(step("cost.pressure_curve", {
                "gauge_pressure_bar": q(gauge, "bar"), "C1": q(c1, "1"), "C2": q(c2, "1"), "C3": q(c3, "1"),
                "pressure_factor": q(factor, "1")}, limits={"gauge_pressure_bar": (data["from"], data["to"])}))
        b1, b2 = data["B"]
        material = self.materials.get(unit, "CS")
        base_material = data["materials"]["CS"] if b1 == 0 else 1.0
        index = self.cepci / BASE_CEPCI
        purchase = cost * items * quantity_factor * index
        installed = purchase * (b1 + b2 * data["materials"][material] * factor)
        base_module = purchase * (b1 + b2 * base_material)
        self.rows.append({
            "unit": unit, "equipment": kind, "items": items, "size": _q(each, data["unit"]), "material": material,
            "extrapolated": extrapolated, "pressure_factor": _q(factor, "1"), "purchase_cost": _q(purchase, "USD"),
            "bare_module_cost": _q(installed, "USD"), "base_module_cost": _q(base_module, "USD"),
        })
        steps += [
            step("cost.purchase", {
                "base_cost": q(cost, "USD"), "items": q(items, "1"), "quantity_factor": q(quantity_factor, "1"),
                "cepci": q(self.cepci, "1"), "base_cepci": q(BASE_CEPCI, "1"), "purchase_cost": q(purchase, "USD")}),
            step("cost.bare_module", {
                "purchase_cost": q(purchase, "USD"), "B1": q(b1, "1"), "B2": q(b2, "1"),
                "material_factor": q(data["materials"][material], "1"), "base_material_factor": q(base_material, "1"),
                "pressure_factor": q(factor, "1"), "bare_module_cost": q(installed, "USD"), "base_module_cost": q(base_module, "USD")}),
        ]
        self.traces[f"{unit}/{kind}"] = trace(steps, ["turton"])
        if extrapolated:
            self.warn("cost_extrapolated", unit, equipment=kind, size=float(f"{size:.3g}"), min=smallest,
                      dimension=data["unit"])

    def exchanger(self, unit: str, result: str, kind: str = "fixed_tube_sheet") -> None:
        """Heater, cooler, condenser or reboiler, sized with its utility."""
        load = self.loads.get(f"{unit}/{result}")
        if load is None:  # no duty
            return
        name = load["utility"]
        if name is None:
            return self.warn("cost_size_missing", unit)
        if name == "fired_heat":
            return self.add(unit, "fired_heater", load["duty"]["value"] / 1000, steps=[step("cost.fired_duty", {
                "duty": load["duty"], "capacity": q(load["duty"]["value"] / 1000, "kW")})])
        utility = self.catalogue[name]
        low, high = load["low_temperature"]["value"], load["high_temperature"]["value"]
        supply, back = utility["supply_temperature"], utility["return_temperature"]
        ends = (abs(supply - high), abs(back - low)) if load["kind"] == "heating" else (abs(high - back), abs(low - supply))
        mean = _log_mean(*ends)
        area = load["duty"]["value"] / (self.coefficient * mean)
        self.add(unit, kind, area, steps=[step("cost.utility_exchanger", {
            "duty": load["duty"], "low_temperature": load["low_temperature"], "high_temperature": load["high_temperature"],
            "difference_a": q(ends[0], "K"), "difference_b": q(ends[1], "K"), "utility_lmtd": q(mean, "K"),
            "assumed_u": q(self.coefficient, "W/m2/K"), "capacity": q(area, "m2"),
        }, table([("supply_temperature", "K"), ("return_temperature", "K")], [(name, [supply, back])]))])

    def price(self, unit: str, kind: str, size: float, count: int = 1, steps: list[dict[str, Any]] | None = None) -> None:
        """One line from the open tables of 1998; `size` in the SI unit of the table."""
        from .calc.equipment_price import base_costs, limits
        from .data.netl_costs import BASE_INDEX, CURVES, MATERIALS

        smallest, largest, si = limits(kind)
        parallel = max(1, math.ceil(size / largest - 1e-9))
        each, extrapolated = size / parallel, size < smallest
        purchase, installed, _ = base_costs(kind, max(each, smallest))
        scale = count * parallel * self.cepci / BASE_INDEX * ((each / smallest) ** 0.6 if extrapolated else 1.0)
        factors = MATERIALS.get(CURVES[kind][2] or "", {})
        chosen = self.materials.get(unit, "CS")
        extra = purchase * (factors.get("ss304", 1.0) - 1) if chosen == "SS" else 0.0
        shown = 1000.0 if si == "W" else 1.0
        dimension = "kW" if si == "W" else si
        bought, module, base_module = (purchase + extra) * scale, (installed + extra) * scale, installed * scale
        self.rows.append({
            "unit": unit, "equipment": kind, "items": count * parallel, "size": _q(each / shown, dimension), "material": chosen if factors else "CS",
            "extrapolated": extrapolated, "pressure_factor": _q(1.0, "1"), "purchase_cost": _q(bought, "USD"),
            "bare_module_cost": _q(module, "USD"), "base_module_cost": _q(base_module, "USD")})
        steps = [*(steps or [step("cost.size_from_result", {"capacity": q(size / shown, dimension)})])]
        if parallel > 1:
            steps.append(step("cost.parallel_items", {
                "capacity": q(size / shown, dimension), "largest_capacity": q(largest / shown, dimension),
                "parallel_items": q(parallel, "1"), "capacity_each": q(each / shown, dimension)}))
        steps.append(step("cost.open_curve", {
            "capacity_on_curve": q(max(each, smallest) / shown, dimension), "curve_cost": q(purchase, "USD"),
            "curve_installed_cost": q(installed, "USD")}, limits={"capacity_on_curve": (smallest / shown, largest / shown)}))
        if extra:
            steps.append(step("cost.open_material", {
                "curve_cost": q(purchase, "USD"), "material_factor": q(factors["ss304"], "1"), "material_extra": q(extra, "USD")}))
        if extrapolated:
            steps.append(step("cost.open_six_tenths", {
                "capacity_each": q(each / shown, dimension), "smallest_capacity": q(smallest / shown, dimension),
                "size_factor": q((each / smallest) ** 0.6, "1")}))
        steps.append(step("cost.open_total", {
            "items": q(count * parallel, "1"), "cepci": q(self.cepci, "1"), "base_cepci": q(BASE_INDEX, "1"),
            "scale_factor": q(scale, "1"), "purchase_cost": q(bought, "USD"), "bare_module_cost": q(module, "USD"),
            "base_module_cost": q(base_module, "USD")}))
        self.traces[f"{unit}/{kind}"] = trace(steps, ["netl_costs"])
        if extrapolated:
            self.warn("cost_extrapolated", unit, equipment=kind, size=float(f"{size / shown:.3g}"), min=float(f"{smallest / shown:.3g}"), dimension="kW" if si == "W" else si)

    def vessel(self, unit: str, volume: float, diameter: float, sizing: dict[str, Any]) -> None:
        gauge = self.pressures.get(unit, 0.0) / 1e5 - 1.01325
        parallel = max(1, math.ceil(volume / _DATA["vertical_vessel"]["range"][1] - 1e-9))
        each = diameter / parallel ** (1 / 3)
        factor, thickness = _vessel_wall(gauge, each)
        wall = step("cost.vessel_vacuum", {"gauge_pressure_bar": q(gauge, "bar"), "pressure_factor": q(factor, "1")}) if thickness is None else step(
            "cost.vessel_wall", {"gauge_pressure_bar": q(gauge, "bar"), "vessel_diameter": q(each, "m"),
                                 "wall_thickness": q(thickness, "m"), "pressure_factor": q(factor, "1")})
        self.add(unit, "vertical_vessel", volume, pressure_factor=factor, steps=[sizing, wall])

    def reactor(self, unit: str, volume: float) -> None:
        """A vessel three diameters high."""
        diameter = (4 * volume / (3 * math.pi)) ** (1 / 3)
        self.vessel(unit, volume, diameter, step("cost.reactor_vessel", {"capacity": q(volume, "m3"), "vessel_diameter": q(diameter, "m")}))

    def unit(self, u: dict[str, Any]) -> None:
        uid, kind, res = u["id"], u["type"], self.results.get(u["id"], {})
        specs = u.get("specs") or {}

        def value(name: str) -> float | None:
            return (res.get(name) or {}).get("value")

        if kind in ("pump", "rated_pump"):
            self.add(uid, "centrifugal_pump", (value("rated_shaft_power") or value("power") or 0.0) / 1000)
        elif kind in _COMPRESSORS:
            power = (value("power") or 0.0) / 1000
            self.add(uid, "centrifugal_compressor", power)
            self.add(uid, "electric_drive", power)
            self.exchanger(uid, "intercooling_duty")
        elif kind == "expander":
            self.add(uid, "axial_gas_turbine", abs(value("power") or 0.0) / 1000)
        elif kind == "heat_exchanger":
            if value("area"):
                self.add(uid, "fixed_tube_sheet", value("area"))
            elif value("ua"):
                area = value("ua") / self.coefficient
                self.add(uid, "fixed_tube_sheet", area, steps=[step("cost.area_from_ua", {
                    "ua": q(value("ua"), "W/K"), "assumed_u": q(self.coefficient, "W/m2/K"), "capacity": q(area, "m2")})])
            else:
                self.warn("cost_size_missing", uid)
        elif kind == "heater":
            self.exchanger(uid, "duty")
        elif value("vessel_diameter"):
            D, H = value("vessel_diameter"), value("vessel_height")
            volume = math.pi / 4 * D * D * H
            self.vessel(uid, volume, D, step("cost.vessel_volume", {
                "vessel_diameter": q(D, "m"), "vessel_height": q(H, "m"), "capacity": q(volume, "m3")}))
        elif kind in _REACTORS:
            volume = value("volume") or ((u.get("specs") or {}).get("volume") or {}).get("value")
            if volume:
                self.reactor(uid, volume)
            else:
                self.warn("cost_size_missing", uid)
        elif kind in ("distillation_column", "shortcut_column"):
            self.exchanger(uid, "condenser_duty")
            self.exchanger(uid, "reboiler_duty", "kettle_reboiler")
            D = value("column_diameter")
            if not D:
                return self.warn("cost_size_missing", uid)
            area, height = math.pi / 4 * D * D, value("column_active_height")
            volume = area * (height + self.extra_height)
            self.vessel(uid, volume, D, step("cost.column_shell", {
                "vessel_diameter": q(D, "m"), "active_height": q(height, "m"), "extra_height": q(self.extra_height, "m"),
                "capacity": q(volume, "m3")}))
            trays = value("column_actual_trays")
            if trays:
                factor = _tray_factor(trays)
                self.add(uid, "sieve_trays", area, count=round(trays), quantity_factor=factor, steps=[step("cost.tray_area", {
                    "vessel_diameter": q(D, "m"), "capacity": q(area, "m2"), "trays": q(trays, "1"), "quantity_factor": q(factor, "1")})])
            else:
                self.add(uid, "loose_packing", area * height, steps=[step("cost.packing_volume", {
                    "vessel_diameter": q(D, "m"), "active_height": q(height, "m"), "capacity": q(area * height, "m3")})])
        elif kind == "fired_heater":
            self.add(uid, "fired_heater", (value("duty") or 0.0) / 1000)
        elif kind in _OPEN and value(_OPEN[kind][1]):
            self.price(uid, _OPEN[kind][0], value(_OPEN[kind][1]))
        elif kind == "rotary_dryer":
            D, L = value("equipment_diameter"), value("equipment_length")
            surface = math.pi * D * L
            self.price(uid, "direct_rotary_dryer", surface, steps=[step("cost.dryer_shell", {
                "vessel_diameter": q(D, "m"), "shell_length": q(L, "m"), "capacity": q(surface, "m2")})])
        elif kind == "multi_effect_evaporator":
            self.price(uid, "vertical_tube_evaporator", value("effect_area"), count=max(1, round(value("total_area") / value("effect_area"))))
        elif kind in ("packed_bed_reactor", "trickle_bed_reactor") and "bed_diameter" in specs and "bed_length" in specs:
            D, L = specs["bed_diameter"]["value"], specs["bed_length"]["value"]
            volume = math.pi / 4 * D * D * L
            self.vessel(uid, volume, D, step("cost.vessel_volume", {
                "vessel_diameter": q(D, "m"), "vessel_height": q(L, "m"), "capacity": q(volume, "m3")}))
        elif kind == "gas_liquid_reactor" and "liquid_volume" in specs:
            self.reactor(uid, specs["liquid_volume"]["value"])
        elif kind not in ("feed", "product", "mixer", "splitter", "valve", "pipe", "rated_valve", "line_manifold"):
            self.warn("cost_size_missing", uid)

    def run(self) -> dict[str, Any]:
        for u in self.doc.get("units", []):
            self.unit(u)
        total = lambda key: math.fsum(row[key]["value"] for row in self.rows)
        installed = total("bare_module_cost")
        module = 1.18 * installed
        purchase, base_module = total("purchase_cost"), total("base_module_cost")
        grassroots = module + 0.5 * base_module
        if self.rows:
            self.traces["total"] = trace([
                step("cost.sum", {"purchase_cost": q(purchase, "USD"), "bare_module_cost": q(installed, "USD"), "base_module_cost": q(base_module, "USD")},
                     table([(key, "USD") for key in ("purchase_cost", "bare_module_cost", "base_module_cost")],
                           [(f"{row['unit']}/{row['equipment']}", [row[key]["value"] for key in ("purchase_cost", "bare_module_cost", "base_module_cost")])
                            for row in self.rows])),
                step("cost.total_module", {"bare_module_cost": q(installed, "USD"), "total_module_cost": q(module, "USD")}),
                step("cost.grassroots", {"total_module_cost": q(module, "USD"), "base_module_cost": q(base_module, "USD"),
                                         "grassroots_cost": q(grassroots, "USD")}),
            ], ["turton"])
        return {
            "ok": True, "equipment": self.rows,
            "traces": self.traces,
            "totals": {"purchase_cost": _q(purchase, "USD"), "bare_module_cost": _q(installed, "USD"),
                       "total_module_cost": _q(module, "USD"),
                       "grassroots_cost": _q(grassroots, "USD")},
            "complete": not any(i.code in ("cost_size_missing", "cost_pressure") for i in self.issues),
            "cepci": self.cepci, "issues": self.issues}


def costing(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Cost per item and totals; never raises for bad input."""
    try:
        return _Costing(doc, request).run()
    except DiagramError as exc:
        return {"ok": False, "equipment": [], "totals": {}, "traces": {}, "complete": False,
                "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
