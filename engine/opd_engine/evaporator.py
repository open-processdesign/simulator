"""Single- and multiple-effect evaporators for a solution of a non-volatile solute (T157).

`evaporator(request)` needs no flowsheet: solutes such as sugar or salts have no vapour pressure
and are described by the solution's heat capacity and boiling-point rise. Request (SI units):

    {"arrangement": "forward" | "backward",
     "feed": {"mass_flow", "temperature", "solute_fraction"},
     "product_fraction" (sizing) or "area" (rating; area of each effect),
     "steam_pressure", "last_pressure", "heat_transfer_coefficients": [U of effect 1, 2, …],
     "heat_capacity": [a, b, …] for cp = a + b x + … (default: water, 4186 J/(kg·K)),
     "boiling_point_rise": [a1, a2, …] for a1 x + a2 x² + … in K (default: none)}

Effect 1 gets the saturated steam; the vapour of each effect heats the next one, which boils at a
lower pressure. In forward feed the liquid enters effect 1, in backward feed the last effect. All
effects have the same area. Method: McCabe, Smith and Harriott, *Unit Operations of Chemical
Engineering*, ch. 16, and Geankoplis, *Transport Processes*, ch. 8, but with all balances solved
together instead of by trial:

- energy balance of each effect, with liquid enthalpy cp(x)·(T − 0 °C) and no heat of solution;
- q = U A (T_condensing − T_boiling);
- the vapour is superheated by the boiling-point rise and leaves the next heating side as
  saturated liquid. Steam properties are IAPWS-IF97.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _issue, _number

_T0 = 273.15
_MAX_EFFECTS = 10


def _polynomial(request: dict[str, Any], name: str, default: list[float]) -> list[float]:
    values = request.get(name, default)
    if not isinstance(values, list) or not values or len(values) > 5 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        raise DiagramError("invalid_option", target="evaporator", option=name)
    return [float(v) for v in values]


def _fraction(values: dict[str, Any], name: str, low: float) -> float:
    value = _number(values, name) if values.get(name) != 0 else 0.0
    if not low <= value < 1:
        raise DiagramError("out_of_range", target="evaporator", spec=name, min=low, max=1)
    return value


class _Case:
    def __init__(self, request: dict[str, Any]) -> None:
        from .adapters.steam import _MW, _at_tp, _saturation

        self._mw, self._at_tp, self._saturation = _MW, _at_tp, _saturation
        self.forward = request.get("arrangement", "forward") == "forward"
        if request.get("arrangement", "forward") not in ("forward", "backward"):
            raise DiagramError("invalid_option", target="evaporator", option="arrangement")
        feed = request.get("feed") if isinstance(request.get("feed"), dict) else {}
        self.feed, self.feed_T = _number(feed, "mass_flow"), _number(feed, "temperature", 273.0)
        self.feed_x = _fraction(feed, "solute_fraction", 0.0)
        coefficients = request.get("heat_transfer_coefficients")
        if not isinstance(coefficients, list) or not 1 <= len(coefficients) <= _MAX_EFFECTS:
            raise DiagramError("invalid_option", target="evaporator", option="heat_transfer_coefficients")
        self.U = [_number({"heat_transfer_coefficients": u}, "heat_transfer_coefficients") for u in coefficients]
        self.n = len(self.U)
        self.cp = _polynomial(request, "heat_capacity", [4186.0])
        self.rise = _polynomial(request, "boiling_point_rise", [0.0])
        self.steam_P, self.last_P = _number(request, "steam_pressure"), _number(request, "last_pressure")
        if not 700 < self.last_P < self.steam_P < 1e7:
            raise DiagramError("evaporator_pressures")
        if (request.get("product_fraction") is None) == (request.get("area") is None):
            raise DiagramError("evaporator_target")
        self.area = _number(request, "area") if request.get("area") is not None else None
        self.product = _fraction(request, "product_fraction", 0.0) if self.area is None else None
        if self.product is not None and not (0 < self.feed_x < self.product):
            raise DiagramError("evaporator_product")
        self.steam_T, water, steam = self._saturation(self.steam_P)
        self.steam_latent = (steam.H() - water.H()) / self._mw
        self.last_T = self._saturation(self.last_P)[0]

    def boiling_rise(self, x: float) -> float:
        return sum(a * x ** (k + 1) for k, a in enumerate(self.rise))

    def liquid(self, x: float, T: float) -> float:
        return sum(a * x ** k for k, a in enumerate(self.cp)) * (T - _T0)

    def vapor(self, saturation: float, T: float) -> tuple[float, float, float]:
        """Pressure, enthalpy of the superheated vapour and of its condensate, on the liquid's zero."""
        from chemicals.iapws import Psat_IAPWS

        P = float(Psat_IAPWS(saturation))
        _, water, gas = self._saturation(P)
        dry = self._at_tp(T, P).H() if T > saturation + 1e-6 else gas.H()
        return P, dry / self._mw, water.H() / self._mw

    def order(self) -> list[int]:
        """Effects in the order in which the liquid passes them."""
        return list(range(self.n)) if self.forward else list(range(self.n - 1, -1, -1))

    def balances(self, evaporated: list[float], saturation: list[float], steam: float, area: float) -> tuple[list[float], list[dict[str, float]]]:
        flow, x, T, rows = self.feed, self.feed_x, self.feed_T, [{} for _ in range(self.n)]
        for i in self.order():
            out = flow - evaporated[i]
            x_out = self.feed * self.feed_x / out
            boiling = saturation[i] + self.boiling_rise(x_out)
            P, vapor, condensate = self.vapor(saturation[i], boiling)
            need = out * self.liquid(x_out, boiling) + evaporated[i] * vapor - flow * self.liquid(x, T)
            rows[i] = {"pressure": P, "temperature": boiling, "saturation": saturation[i], "liquid": out, "fraction": x_out,
                       "evaporation": evaporated[i], "need": need, "given": evaporated[i] * (vapor - condensate)}
            flow, x, T = out, x_out, boiling
        errors = []
        for i, row in enumerate(rows):
            heat = steam * self.steam_latent if i == 0 else rows[i - 1]["given"]
            row["heating"] = self.steam_T if i == 0 else saturation[i - 1]
            row["duty"] = heat
            errors += [row["need"] - heat, self.U[i] * area * (row["heating"] - row["temperature"]) - heat]
        return errors, rows

    def solve(self) -> tuple[list[dict[str, float]], float, float]:
        if self.product is not None:
            return self.size(self.feed * (1 - self.feed_x / self.product))
        # Rating: the area grows with the evaporation, so bisect on it; where the train cannot
        # evaporate that much at all, the area counts as infinite.
        low, high, best = 0.0, 1.0, None
        for _ in range(60):
            share = (low + high) / 2
            try:
                trial = self.size(share * self.feed * (1 - self.feed_x))
            except DiagramError as exc:
                if exc.code == "evaporator_not_boiling":
                    low = share
                else:
                    high = share
                continue
            if trial[2] < self.area:
                low = share
            else:
                high = share
            if best is None or abs(trial[2] - self.area) < abs(best[2] - self.area):
                best = trial
            if abs(trial[2] / self.area - 1) < 1e-9:
                break
        if best is None or abs(best[2] / self.area - 1) > 1e-6:
            # The area is outside what this train can use: all water gone, or some effects only preheat.
            raise DiagramError("evaporator_dry" if low > 0.999 else "evaporator_not_boiling")
        return best

    def size(self, total: float) -> tuple[list[dict[str, float]], float, float]:
        """Stage conditions, steam and area of one effect for this total evaporation."""
        from scipy.optimize import least_squares

        n, span = self.n, self.steam_T - self.last_T
        lost = self.boiling_rise(self.feed * self.feed_x / (self.feed - total))
        if span <= lost:
            raise DiagramError("evaporator_no_driving_force")
        shares = [1 / u for u in self.U]
        unit, latent = total / n, self.steam_latent
        area0 = unit * latent * sum(shares) / (span - lost)
        # Unknowns, all of order one: n evaporation rates, n − 1 saturation temperatures, steam, 1/area.
        # An evaporation may become negative here; it means that an effect only preheats.
        falls = [span * sum(shares[:i + 1]) / sum(shares) for i in range(n - 1)]
        start = [1.0] * n + [1 - f / span for f in falls] + [1.2, 1.0]
        lower = [-10.0] * n + [0.0] * (n - 1) + [-math.inf, 1e-9]
        upper = [10.0] * n + [1.0] * (n - 1) + [math.inf, math.inf]

        def expand(z: Any) -> tuple[list[float], list[float], float, float]:
            return [v * unit for v in z[:n]], [self.last_T + span * v for v in z[n:2 * n - 1]] + [self.last_T], z[2 * n - 1] * unit, area0 / z[2 * n]

        def residual(z: Any) -> list[float]:
            evaporated, temperatures, steam, area = expand(z)
            left, flows = self.feed, []
            for i in self.order():
                left -= evaporated[i]
                flows.append(left)
            if min(flows) <= self.feed * self.feed_x:
                return [1e3] * (2 * n + 1)
            errors = self.balances(evaporated, temperatures, steam, area)[0]
            return [e / (unit * latent) * (z[2 * n] if k % 2 else 1.0) for k, e in enumerate(errors)] + [sum(evaporated) / total - 1]

        fit = least_squares(residual, start, bounds=(lower, upper), xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=300)
        if max(abs(e) for e in residual(fit.x)) > 1e-7:
            raise DiagramError("evaporator_no_solution")
        evaporated, temperatures, steam, area = expand(fit.x)
        if min(evaporated) <= 0 or steam <= 0:
            raise DiagramError("evaporator_not_boiling")
        return self.balances(evaporated, temperatures, steam, area)[1], float(steam), float(area)


_UNITS = {"pressure": "Pa", "temperature": "K", "saturation": "K", "heating": "K", "liquid": "kg/s", "evaporation": "kg/s",
          "fraction": "1", "duty": "W"}


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    case = _Case(request)
    rows, steam, area = case.solve()
    evaporated = sum(r["evaporation"] for r in rows)
    product = rows[case.order()[-1]]
    issues = []
    if product["fraction"] > 0.8:
        issues.append(_issue(Severity.WARNING, "evaporator_concentrated"))
    effects = [{"effect": i + 1, **{k: {"value": float(r[k]), "unit": u} for k, u in _UNITS.items()},
                "driving_force": {"value": float(r["heating"] - r["temperature"]), "unit": "K"},
                "heat_transfer_coefficient": {"value": u_value, "unit": "W/(m2*K)"}}
               for i, (r, u_value) in enumerate(zip(rows, case.U))]
    values = {"area": (area, "m2"), "total_area": (area * case.n, "m2"), "steam": (steam, "kg/s"),
              "evaporation": (evaporated, "kg/s"), "steam_economy": (evaporated / steam, "1"),
              "product_flow": (product["liquid"], "kg/s"), "product_fraction": (product["fraction"], "1"),
              "condenser_duty": (rows[-1]["given"], "W")}
    return {"ok": True, "effects": effects, "values": {k: {"value": float(v), "unit": u} for k, (v, u) in values.items()},
            "issues": issues}


def evaporator(request: dict[str, Any]) -> dict[str, Any]:
    """Areas or product, steam use and economy of an evaporator train; never raises for bad input."""
    try:
        return _calculate(request)
    except DiagramError as exc:
        return {"ok": False, "effects": [], "values": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
