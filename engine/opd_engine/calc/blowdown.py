"""Pressure, temperatures and flow while a vessel is let down through an orifice, in a fire or not (T493, T494). SI units.

The vessel is the closed vessel of `inventory/units.py`: moles and internal energy as states, vapour and liquid in equilibrium at one temperature,
integrated by `inventory/dae.py`. Added here:

* the flow through the orifice, C_d A G with the mass flux G of the isentropic nozzle (`expansion.py`). G is calculated after every step; within a step it
  follows the equation of a gas with the isentropic exponent found there, or sqrt((P0 - P)/v) for a liquid;
* the wall in horizontal bands, each with one temperature. Inside: free convection to the gas (Churchill and Chu, as coded in `ht`, with the height of
  the gas or the diameter of a lying vessel and the properties at the mean of gas and wall temperature) and a given coefficient to the liquid. Outside: a given coefficient to the surroundings, or a fire,

      q = α ε_f σ T_f⁴ + h_f (T_f - T_w) - ε σ T_w⁴

  with the heat flux of the flame and the coefficients that the HydDown documentation gives for a pool and a jet fire (Scandpower guideline).

Usual aim in a fire: half the starting gauge pressure or 6.9 bar gauge, whichever is lower, within 15 minutes; it was made for a wall of 25 mm of carbon steel
in a pool fire (IChemE Hazards 29, paper 11). A. Andreasen, "HydDown: a Python package for calculation of hydrogen (or other gas) pressure vessel filling and discharge", J. Open
Source Softw. 6 (2021) 3695.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..inventory.fluid import Fluid, Shape, drive, running
from ..inventory.units import NONE, Heating, Vessel, View
from .core import Problem, answer, choice, known, note, number, optional, q, warning
from .expansion import Medium, nozzle, quick_gas
from .relief import ATM, _stream

SIGMA = 5.670374419e-8
FIRES = {"pool": (100e3, 30.0), "jet": (100e3, 100.0)}  # heat flux to a cold surface (W/m²), convective coefficient (W/(m² K))
ABSORBED, EMITTED, FLAME = 0.85, 0.85, 1.0  # surface absorptivity and emissivity, emissivity of the flame


def flame_temperature(flux: float, h: float, cold: float = 293.15) -> float:
    from scipy.optimize import brentq

    return float(brentq(lambda T: FLAME * SIGMA * T**4 + h * (T - cold) - flux, 300, 3000))


class Walls(Heating):
    """Bands of metal between the contents and the outside; takes the place of the jacket of the vessel."""

    def __init__(self, areas: np.ndarray, bottoms: np.ndarray, tops: np.ndarray, capacity: float, lying: bool, diameter: float, liquid: float, outside: float, surroundings: float, fire: str | None) -> None:
        super().__init__()
        self.areas, self.bottoms, self.tops, self.capacity = areas, bottoms, tops, capacity  # J/(m² K)
        self.lying, self.diameter, self.liquid, self.outside, self.surroundings, self.fire = lying, diameter, liquid, outside, surroundings, fire
        self.size = len(areas)
        self.level = 0.0
        self.group = self.Pr = self.k = 0.0  # of the gas: Gr/(L³ ΔT), Prandtl number, conductivity
        if fire:
            self.flux, self.h_fire = FIRES[fire]
            self.flame = flame_temperature(self.flux, self.h_fire)
        self.first: float | None = None

    def start(self, T: float) -> list[float]:
        return [self.first if self.first is not None else T] * self.size

    def stored(self, slopes: Any) -> float:
        return self.capacity * float(self.areas @ np.asarray(slopes))

    def gas_coefficient(self, difference: np.ndarray) -> np.ndarray:
        from ht.conv_free_immersed import Nu_vertical_plate_Churchill

        height = max(self.diameter if self.lying else self.tops[-1] - self.level, 0.05)
        return np.array([Nu_vertical_plate_Churchill(self.Pr, self.group * height**3 * math.hypot(d, 1e-3)) for d in difference]) * self.k / height

    def rates(self, y: np.ndarray, T: float, given: dict[str, float]) -> tuple[float, np.ndarray, float]:  # type: ignore[override]
        wet = np.clip((self.level - self.bottoms) / (self.tops - self.bottoms), 0.0, 1.0)
        d = y - T
        inside = self.areas * d * (wet * self.liquid + (1 - wet) * self.gas_coefficient(d))
        if self.fire:
            out = self.areas * (ABSORBED * FLAME * SIGMA * self.flame**4 + self.h_fire * (self.flame - y) - EMITTED * SIGMA * y**4)
        else:
            out = self.areas * self.outside * (self.surroundings - y)
        return float(inside.sum()), (out - inside) / (self.capacity * self.areas), float(out.sum())


class Blowdown(Vessel):
    supersaturation, trace = 2e-3, 1e-4  # little liquid makes the equilibrium ill-conditioned

    def __init__(self, fluid: Fluid, shape: Shape, walls: Walls, medium: Medium, area: float, behind: float, port: str) -> None:
        super().__init__(fluid, shape, walls, NONE)
        self.medium, self.area, self.behind, self.port = medium, area, behind, port
        self.factor, self.exponent, self.ratio = 1.0, 1.3, 0.55
        self.seen: tuple[float, float, bool, float] | None = None

    def view(self, y: np.ndarray) -> View:
        seen = super().view(y)
        self.heat.level = seen.values["level"]
        return seen

    def _shape(self, P: float, v: float, gas: bool) -> float:
        """Mass flux (kg/(m² s)) before the factor."""
        if not gas:
            return drive(P - self.behind) * math.sqrt(1 / v)
        n = self.exponent
        r = max(self.behind / P, (2 / (n + 1)) ** (n / (n - 1)))
        return drive(2 * n / (n - 1) * P * max(r ** (2 / n) - r ** ((n + 1) / n), 0.0)) / math.sqrt(v) if r < 1 else 0.0

    def refresh(self, view: View, wall: float) -> None:
        s = view.out[self.port]
        self.seen = (view.values["temperature"], view.values["pressure"], self.two, wall)
        # free convection with the properties at the mean temperature of gas and wall
        gas = self.medium.th.flasher.gas.to(T=0.5 * (view.values["temperature"] + wall), P=view.values["pressure"], zs=view.out["vapor"].z.tolist())
        cp, V, M = float(gas.Cp()), float(gas.V()), float(self.f.MW @ view.out["vapor"].z)
        # The film was checked against Haque's experiment with viscosity and conductivity without the effect of pressure. With the better
        # values of D662 the gas gets 4 K colder than measured on average, so the film itself has to be checked again first (T1275).
        own = Medium(self.medium.th, view.out["vapor"].z.tolist())
        ws = [z * w / 1000 / M for z, w in zip(own.zs, own.th.constants.MWs)]
        found = []
        for table in (own.th.props.ViscosityGasMixture, own.th.props.ThermalConductivityGasMixture):
            try:
                value = float(getattr(table, "base", table).mixture_property(float(gas.T), float(gas.P), own.zs, ws) or 0.0)
            except Exception as exc:  # noqa: BLE001
                raise Problem("missing_transport_properties", target="") from exc
            if not (math.isfinite(value) and value > 0):
                raise Problem("missing_transport_properties", target="")
            found.append(value)
        mu, k = found
        walls = self.heat
        walls.k, walls.Pr = k, cp / M * mu / k
        walls.group = 9.80665 * float(gas.dV_dT() / V) * (M / V) ** 2 / mu**2
        if s.held <= 0 or s.P <= self.behind * 1.001:
            return
        m = Medium(self.medium.th, s.z.tolist())
        first = m.point(T=s.T, P=s.P)
        first.x = 1.0 if s.gas else 0.0
        if self.two:  # exactly at the dew or bubble point
            first = m.point(P=s.P, VF=1.0 if s.gas else 0.0) if self.f.nc > 1 or s.gas else m.point(P=view.values["pressure"], VF=0.0)
        if s.gas:
            flux, n, self.ratio = quick_gas(m, first, self.behind, self.ratio)
            self.exponent = min(max(n, 1.02), 5.0)
        else:
            flux = nozzle(m, first, self.behind, 16).flux
        self.factor = flux / self._shape(s.P, first.v, s.gas)

    def _dry(self, y: np.ndarray) -> float:
        """Mean temperature of the wall that the gas touches."""
        walls = self.heat
        dry = walls.areas * (1 - np.clip((walls.level - walls.bottoms) / (walls.tops - walls.bottoms), 0.0, 1.0))
        T = y[self.f.nc + 1:self.f.nc + 1 + walls.size]
        return float(dry @ T / dry.sum()) if dry.sum() > 0 else float(T[-1])

    def own_flows(self, view: View) -> dict[str, float]:
        s = view.out[self.port]
        M = float(self.f.MW @ s.z)
        F = self.factor * self.area * self._shape(s.P, s.v / M, s.gas) / M
        return {self.port: F * running(s.held, 1e-5 * self.N)}

    def rest(self, y: np.ndarray, view: View, came: Any, left: dict[str, float], given: Any) -> np.ndarray:
        self.heat.level = view.values["level"]
        return super().rest(y, view, came, left or self.own_flows(view), given)

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        found = super().check(y, view)
        T, P = view.values["temperature"], view.values["pressure"]
        wall = self._dry(y)
        if found is None and self.seen and self.seen[2] == self.two and max(abs(T / self.seen[0] - 1), abs(wall / self.seen[3] - 1)) < 5e-3 and abs(math.log(P / self.seen[1])) < 0.02 and P > 1.5 * self.behind:
            return None
        self.refresh(view if found is None else self.view(found[1]) if found[0] == "switch" else view, wall)
        return found or ("again", None)

    def _energy(self, y: np.ndarray) -> float:
        nc, walls = self.f.nc, self.heat
        return float(y[nc]) + walls.capacity * float(walls.areas @ y[nc + 1:nc + 1 + walls.size])


def _bands(lying: bool, D: float, L: float, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(area, lower and upper height) of bands of a cylinder with flat ends."""
    if not lying:
        edges = np.linspace(0, L, n + 1)
        areas = np.full(n, math.pi * D * L / n)
        areas[0] += math.pi / 4 * D * D
        areas[-1] += math.pi / 4 * D * D
        return areas, edges[:-1], edges[1:]
    edges = D / 2 * (1 - np.cos(np.linspace(0, math.pi, n + 1)))
    angle = np.arccos(1 - 2 * edges / D)
    side = np.diff(angle) * D * L
    end = np.diff(D * D / 4 * (angle - np.sin(2 * angle) / 2)) * 2
    return side + end, edges[:-1], edges[1:]


FIELDS = ("stream", "position", "diameter", "length", "wall_thickness", "metal_density", "metal_heat_capacity", "start_pressure", "temperature", "level", "outlet", "orifice", "discharge_coefficient",
          "back_pressure", "fire", "outside_coefficient", "surroundings", "liquid_coefficient", "target_pressure", "target_time", "duration")


def blowdown(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from ..inventory.dae import DAEError
    from ..inventory.plant import Plant

    known(request, FIELDS)
    m, state = _stream(doc, request)
    if not hasattr(m.th.flasher, "gas"):
        raise Problem("inventory_method", method=(doc.get("thermo") or {}).get("package"))
    keep = [i for i, z in enumerate(m.zs) if z > 1e-12]
    if len(keep) < len(m.zs):  # components that are not there only cost time
        slim = {**doc, "components": [doc["components"][i] for i in keep]}
        slim["thermo"] = {**(doc.get("thermo") or {"package": "PR"})}
        from .solved import thermo_of

        try:
            m = Medium(thermo_of(slim), [m.zs[i] for i in keep])
        except Exception:  # noqa: BLE001 — parameters name a component that is left out
            pass
    lying = choice(request, "position", ("upright", "lying"), "upright") == "lying"
    D, L = number(request, "diameter"), number(request, "length")
    metal = number(request, "wall_thickness") * number(request, "metal_density", 7800.0) * number(request, "metal_heat_capacity", 500.0)
    P0, T0 = number(request, "start_pressure", state["pressure"]["value"]), number(request, "temperature", state["temperature"]["value"])
    level = number(request, "level", 0.0, high=0.95, closed=True)
    port = {"vapour": "vapor", "liquid": "liquid"}[choice(request, "outlet", ("vapour", "liquid"), "vapour")]
    Cd, behind = number(request, "discharge_coefficient", 0.85, high=1.0), number(request, "back_pressure", ATM)
    fire = choice(request, "fire", ("none", "pool", "jet"), "none")
    aim = number(request, "target_pressure", ATM + min(0.5 * (P0 - ATM), 6.9e5))
    target_time = number(request, "target_time", 900.0)
    duration = number(request, "duration", target_time, high=1e6)
    if behind >= P0 or aim >= P0 or aim <= behind:
        raise Problem("blowdown_pressures")
    if port == "liquid" and level == 0:
        raise Problem("blowdown_no_liquid")
    fluid, z = Fluid(m.th), np.array(m.zs)
    beta, x, y = fluid.split(T0, P0, z)
    phases = None
    first = m.point(T=T0, P=P0)
    if level > 0 and fluid.nc == 1:  # a pure fluid is at its boiling point
        if T0 >= m.th.constants.Tcs[0]:
            raise Problem("blowdown_no_liquid")
        T0, phases = float(m.point(P=P0, VF=0.0).T), (z, z)
    elif level > 0 and first.x == 1:
        raise Problem("blowdown_no_liquid")
    elif level == 0 and first.x < 1:
        raise Problem("blowdown_has_liquid", vapour=round(first.x, 3))
    shape = Shape(D, L, horizontal=lying)
    bands = _bands(lying, D, L, 8 if level > 0 else 1)
    outside = number(request, "outside_coefficient", 8.0, closed=True)
    surroundings = number(request, "surroundings", T0)

    def run(orifice: float, end: float, rtol: float = 1e-5) -> Any:
        walls = Walls(*bands, metal, lying, D, number(request, "liquid_coefficient", 1000.0), outside, surroundings, None if fire == "none" else fire)
        vessel = Blowdown(fluid, shape, walls, m, Cd * math.pi / 4 * orifice**2, behind, port)
        start = vessel.start(T0, P0, z, level or None, phases)
        vessel.refresh(vessel.view(start), T0)
        plant = Plant(fluid)
        plant.add("V", vessel, start)
        plant.outlet("out", "V", port)
        plant.products.append("out")
        try:
            return plant, plant.run(end, rtol=rtol)
        except DAEError as exc:
            raise Problem("inventory_failed", time=round(getattr(exc, "time", 0.0), 1)) from exc

    issues = [warning("relief_preliminary")]
    orifice = optional(request, "orifice")
    if orifice is None:  # the smallest one that reaches the aim in time
        from scipy.optimize import brentq

        def over(logd: float) -> float:
            _, r = run(math.exp(logd), target_time, 1e-4)
            return math.log(r.rows([r.end])[0][1]["V"].values["pressure"] / aim) if r.end >= target_time * (1 - 1e-9) else math.log(2.0)

        held = fluid.vapour(T0, P0, y).v
        mass = shape.volume * (1 - level) / held * float(fluid.MW @ y)
        guess = math.sqrt(4 / math.pi * mass * math.log(P0 / aim) / target_time / (Cd * nozzle(Medium(m.th, y.tolist()), _dew(m, y, T0, P0), behind, 16).flux))
        a = b = math.log(guess)
        fa = fb = over(a)
        for _ in range(12):
            if fa > 0 >= fb or fb > 0 >= fa:
                break
            if fa > 0:
                b, fb = b + 0.35, over(b + 0.35)
                if fb <= 0:
                    a, fa = b - 0.35, 1.0
                    break
            else:
                a, fa = a - 0.35, over(a - 0.35)
                if fa > 0:
                    b = a + 0.35
                    break
            if math.exp(b) > D:
                raise Problem("blowdown_no_orifice")
        else:
            raise Problem("blowdown_no_orifice")
        orifice = 1.003 * math.exp(float(brentq(over, a, b, xtol=1e-3)))  # on the safe side of the search
    plant, result = run(orifice, duration)
    times = np.unique(np.concatenate([np.linspace(0, 0.1, 21) ** 1, np.linspace(0.1, 1, 91)])) * result.end
    rows = result.rows(times.tolist())
    values = [views["V"].values for _, views, _, _, _ in rows]
    P = np.array([v["pressure"] for v in values])
    T = np.array([v["temperature"] for v in values])
    flow = np.array([float(fluid.MW @ streams["out"].n) for _, _, streams, _, _ in rows])
    wall = np.array([_walls(result, t) for t in times])
    nozzle_T = None
    reached = None
    if P.min() <= aim:
        from scipy.optimize import brentq

        j = int(np.argmax(P <= aim))
        reached = 0.0 if j == 0 else float(brentq(lambda t: result.rows([t])[0][1]["V"].values["pressure"] - aim, times[j - 1], times[j], xtol=1e-3))
    n0, n1 = result.n0, plant.held(result.last)[0]
    if reached is None or reached > target_time * 1.002:
        issues.append(warning("blowdown_slow", pressure=round(aim / 1e5, 2), time=round(target_time)))
    if result.stop:
        issues.append(warning(result.stop, target="V", time=round(result.end)))
    if fire != "none" and wall.max() > 673.15:  # carbon steel loses much of its strength from about here on
        issues.append(warning("blowdown_hot_wall", temperature=round(float(wall.max()) - 273.15)))
    if min(T.min(), wall.min()) < 244.15:
        issues.append(warning("blowdown_cold", temperature=round(float(min(T.min(), wall.min())) - 273.15)))
    if any(v["volume"] > 0 for v in values):
        issues.append(note("blowdown_one_temperature"))
    out = {"orifice": q(orifice, "m"), "peak_flow": q(flow.max(), "kg/s"), "aim_pressure": q(aim, "Pa"), "end_pressure": q(P[-1], "Pa"),
           "lowest_temperature": q(T.min(), "K"), "lowest_wall": q(wall.min(), "K"), "highest_wall": q(wall.max(), "K"),
           "start_mass": q(float(fluid.MW @ n0), "kg"), "released_mass": q(float(fluid.MW @ (n0 - n1)), "kg"), "material_error": q(abs(result.material_error), "1"),
           "energy_error": q(abs(result.energy_gap) / max(abs(plant.units["V"].E), 1.0), "1")}
    if reached is not None:
        out["aim_time"] = q(reached, "s")
    return answer(out, issues, columns={"time": {"unit": "s", "values": times.tolist()}, "pressure": {"unit": "Pa", "values": P.tolist()}, "contents": {"unit": "K", "values": T.tolist()},
                                        "coldest_wall": {"unit": "K", "values": wall.min(axis=1).tolist()}, "hottest_wall": {"unit": "K", "values": wall.max(axis=1).tolist()},
                                        "flow": {"unit": "kg/s", "values": flow.tolist()}, "liquid_level": {"unit": "m", "values": [v["level"] for v in values]}})


def _dew(m: Medium, y: np.ndarray, T: float, P: float) -> Any:
    p = Medium(m.th, y.tolist()).point(T=T, P=P * (1 - 1e-9))
    p.x = 1.0
    return p


def _walls(result: Any, t: float) -> np.ndarray:
    piece = next((r[0] for r in result.pieces if t <= r[0].t[-1]), result.pieces[-1][0])
    y = piece.y[0] if t <= piece.t[0] else piece(min(t, piece.t[-1]))
    vessel = result.plant.units["V"]
    return y[vessel.f.nc + 1:vessel.f.nc + 1 + vessel.heat.size]
