"""Double-pipe (hairpin) heat exchanger: sizing and rating (T418), all quantities in SI.

`double_pipe(doc, request)` reads the duty and the streams of a solved `heat_exchanger` unit, or takes
both streams as typed values (`"hot"` and `"cold"`, see `solved.typed_exchanger`):

    {"unit" | "hot" + "cold", "hairpins"?, "branches"?, "tube_inner_diameter"?, "tube_outer_diameter"?, "pipe_inner_diameter"?,
     "hairpin_length"?, "wall_conductivity"?, "fouling_tube"?, "fouling_annulus"?, "tube_side"?,
     "roughness"?, "hairpin_loss"?, "max_pressure_drop"?}

`hairpin_length` is the length of one leg, so a hairpin has two. `hairpins` are in series in each of the
`branches` in parallel. With `hairpins` the given exchanger is rated; without, the fewest hairpins that
transfer the duty and keep both pressure drops within `max_pressure_drop` are found.

The same geometry can be given to a heat exchanger of the flowsheet as `options.geometry` with
`"type": "double_pipe"` (see `exchanger_types.py`).

Model, one tube in one pipe, single phase, no fins, no loss to the surroundings:

- Tube and annulus use the correlations of a round tube with the hydraulic diameter (annulus: D − d),
  as in F. P. Incropera et al., Fundamentals of Heat and Mass Transfer, sections 8.5–8.7. Turbulent:
  Gnielinski (1976) with Petukhov's friction factor, from `ht`. Laminar tube: Hausen's thermal entry
  at constant wall temperature, from `ht`. Between Re 2300 and 4000 the coefficient and the friction
  factor are interpolated between the laminar and the turbulent value.
- Laminar annulus: fully developed flow with an isothermal inner wall and an insulated outer wall. Nu
  is the first eigenvalue of the energy equation with the exact velocity profile, solved here; it
  agrees with the table of Kays and Perkins that the book prints. The friction factor is exact too.
- Heat transfer takes smooth walls. The pressure drop takes the `roughness` of commercial steel in both
  channels (Clamond's solution of Colebrook, `fluids.friction_factor`), plus `hairpin_loss` velocity heads per hairpin (bend, inlet and outlet),
  1.5 by default. The 1.5 is an assumption; nozzles are not in it.
- Properties at the mean temperature and pressure of each side; the wall viscosity is not corrected.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable

from ..adapters.hx_geometry import Fluid
from .core import Problem, answer, choice, known, number, optional, q, warning

_LAMINAR, _TURBULENT = 2300.0, 4000.0
_MAX_HAIRPINS, _MAX_BRANCHES = 200, 20

FIELDS: dict[str, tuple[float, dict[str, Any]]] = {  # name: (default, limits); a 2 in tube in a 3 in pipe, schedule 40
    "tube_inner_diameter": (0.0525, {"high": 1.0}),
    "tube_outer_diameter": (0.0603, {"high": 1.0}),
    "pipe_inner_diameter": (0.0779, {"high": 2.0}),
    "hairpin_length": (6.0, {"high": 30.0}),
    "wall_conductivity": (45.0, {"high": 500.0}),
    "fouling_tube": (0.0, {"high": 0.05, "closed": True}),
    "fouling_annulus": (0.0, {"high": 0.05, "closed": True}),
    "roughness": (4.6e-5, {"high": 0.005, "closed": True}),
    "hairpin_loss": (1.5, {"high": 20.0, "closed": True}),
}


@lru_cache(maxsize=256)
def laminar_annulus(ratio: float) -> tuple[float, float]:
    """(Nu on the inner wall, f·Re) of developed laminar flow for d/D = `ratio`, both on D_h = D − d.

    Inner wall isothermal, outer wall insulated. With r from the inner radius a to b, the velocity
    u = 1 − r² + B ln r (b = 1) and θ = R(r) exp(−λ z): (r R')' = −λ r u R. Finite volumes with u from
    the exact profile give a symmetric tridiagonal eigenvalue problem; Nu = λ D_h ∫r u dr / a.
    """
    import numpy as np
    from scipy.linalg import eigh_tridiagonal

    a, n = ratio, 2000
    faces = np.linspace(a, 1.0, n + 1)
    r = 0.5 * (faces[1:] + faces[:-1])
    dr = (1 - a) / n
    b = (1 - a * a) / math.log(1 / a)
    u = 1 - r**2 + b * np.log(r)
    weight = r * u * dr
    between = faces[1:-1] / dr
    diagonal = np.zeros(n)
    diagonal[:-1] += between
    diagonal[1:] += between
    diagonal[0] += a / (dr / 2)  # isothermal wall
    scaled = 1 / np.sqrt(weight)
    first = eigh_tridiagonal(diagonal * scaled**2, -between * scaled[:-1] * scaled[1:], eigvals_only=True,
                             select="i", select_range=(0, 0))[0]
    nusselt = first * weight.sum() * 2 * (1 - a) / a
    friction = 64 * (1 - a) ** 2 / (1 + a * a - b)
    return float(nusselt), float(friction)


def _between(re: float, laminar: float, turbulent: Callable[[float], float]) -> float:
    """`laminar` up to Re 2300, `turbulent(Re)` from 4000, linear in between."""
    if re <= _LAMINAR:
        return laminar
    share = min((re - _LAMINAR) / (_TURBULENT - _LAMINAR), 1.0)
    return (1 - share) * laminar + share * turbulent(max(re, _TURBULENT))


def _nusselt(re: float, pr: float, laminar: float) -> float:
    from ht import turbulent_Gnielinski

    return _between(re, laminar, lambda x: float(turbulent_Gnielinski(Re=x, Pr=pr, fd=(0.79 * math.log(x) - 1.64) ** -2)))


def _friction(re: float, laminar: float, relative_roughness: float) -> float:
    """Darcy friction factor; `laminar` is f·Re."""
    from fluids import friction_factor

    return _between(re, laminar / min(re, _LAMINAR), lambda x: float(friction_factor(Re=x, eD=relative_roughness)))


def channel(fluid: Fluid, area: float, d_h: float, length: float, bends: float, roughness: float,
            ratio: float | None) -> dict[str, float]:
    """Film coefficient and pressure drop of the tube (`ratio` None) or the annulus (d/D)."""
    from ht import laminar_entry_thermal_Hausen

    velocity = fluid.m / (fluid.rho * area)
    re = fluid.rho * velocity * d_h / fluid.mu
    if ratio is None:
        laminar = float(laminar_entry_thermal_Hausen(Re=min(re, _LAMINAR), Pr=fluid.pr, L=length, Di=d_h)), 64.0
    else:
        laminar = laminar_annulus(ratio)
    nu = _nusselt(re, fluid.pr, laminar[0])
    f = _friction(re, laminar[1], roughness / d_h)
    head = fluid.rho * velocity**2 / 2
    return {"h": nu * fluid.k / d_h, "velocity": velocity, "reynolds": re, "friction_factor": f,
            "pressure_drop": head * (f * length / d_h + bends)}


@dataclass
class DoublePipe:
    """Geometry of `branches` parallel rows of `hairpins` in series."""

    tube_inner_diameter: float
    tube_outer_diameter: float
    pipe_inner_diameter: float
    hairpin_length: float
    wall_conductivity: float
    fouling_tube: float
    fouling_annulus: float
    roughness: float
    hairpin_loss: float
    tube_side: str = "cold"
    hairpins: int = 1
    branches: int = 1

    type = "double_pipe"
    tube_passes = 1

    @property
    def area(self) -> float:
        """Outside area of the inner tubes."""
        return math.pi * self.tube_outer_diameter * 2 * self.hairpin_length * self.hairpins * self.branches

    def rate(self, hot: Fluid, cold: Fluid) -> dict[str, Any]:
        """U on the outside tube area and both sides."""
        length = 2 * self.hairpin_length * self.hairpins
        d_i, d_o, pipe = self.tube_inner_diameter, self.tube_outer_diameter, self.pipe_inner_diameter
        inner, outer = (hot, cold) if self.tube_side == "hot" else (cold, hot)

        def share(fluid: Fluid) -> Fluid:
            return Fluid(fluid.m / self.branches, fluid.rho, fluid.cp, fluid.mu, fluid.k)

        tube = channel(share(inner), math.pi * d_i**2 / 4, d_i, length, self.hairpin_loss * self.hairpins, self.roughness, None)
        annulus = channel(share(outer), math.pi * (pipe**2 - d_o**2) / 4, pipe - d_o, length,
                          self.hairpin_loss * self.hairpins, self.roughness, d_o / pipe)
        resistance = (d_o / (d_i * tube["h"]) + self.fouling_tube * d_o / d_i
                      + d_o * math.log(d_o / d_i) / (2 * self.wall_conductivity) + self.fouling_annulus + 1 / annulus["h"])
        hot_side, cold_side = (tube, annulus) if self.tube_side == "hot" else (annulus, tube)
        return {"u": 1 / resistance, "hot": hot_side, "cold": cold_side, "issues": []}


def geometry(request: dict[str, Any]) -> DoublePipe:
    """The checked geometry of a request or of `options.geometry`."""
    values = {name: number(request, name, default, **limits) for name, (default, limits) in FIELDS.items()}
    if not values["tube_inner_diameter"] < values["tube_outer_diameter"] < values["pipe_inner_diameter"]:
        raise Problem("double_pipe_diameters")
    return DoublePipe(**values, tube_side=choice(request, "tube_side", ("hot", "cold"), "cold"),
                      hairpins=int(number(request, "hairpins", 1, high=_MAX_HAIRPINS, whole=True)),
                      branches=int(number(request, "branches", 1, high=_MAX_BRANCHES, whole=True)))


def _size(model: DoublePipe, hot: Fluid, cold: Fluid, ua: float, limit: float, branches: float | None) -> DoublePipe:
    """The fewest hairpins in total; more branches lower the velocity and with it the pressure drop."""
    best = None
    for count in [int(branches)] if branches else range(1, _MAX_BRANCHES + 1):
        model.branches = count
        for hairpins in range(1, _MAX_HAIRPINS + 1):
            model.hairpins = hairpins
            if best and hairpins * count >= best[0]:
                break
            r = model.rate(hot, cold)
            if max(r["hot"]["pressure_drop"], r["cold"]["pressure_drop"]) > limit:
                break
            if r["u"] * model.area >= ua:
                best = (hairpins * count, hairpins, count)
                break
    if best is None:
        raise Problem("double_pipe_not_found", limit=_MAX_HAIRPINS)
    model.hairpins, model.branches = best[1:]
    return model


def double_pipe(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .solved import exchanger, typed_exchanger

    known(request, [*FIELDS, "unit", "hot", "cold", "hairpins", "branches", "tube_side", "max_pressure_drop"])
    model = geometry(request)
    limit = number(request, "max_pressure_drop", 1e5)
    solved = typed_exchanger(request) if "hot" in request or "cold" in request else exchanger(doc, request.get("unit"))
    hot, cold = solved.fluids
    given = request.get("hairpins") is not None
    if not given:
        _size(model, hot, cold, solved.ua, limit, optional(request, "branches", high=_MAX_BRANCHES, whole=True))
    rated = model.rate(hot, cold)
    issues = []
    if solved.co_current:
        issues.append(warning("double_pipe_co_current", solved.unit))
    ua = rated["u"] * model.area
    if given and ua < solved.ua:
        issues.append(warning("exchanger_undersized", solved.unit, share=round(100 * ua / solved.ua)))
    if given and max(rated["hot"]["pressure_drop"], rated["cold"]["pressure_drop"]) > limit:
        issues.append(warning("exchanger_pressure_drop", solved.unit))
    for side in ("hot", "cold"):
        if _LAMINAR < rated[side]["reynolds"] < _TURBULENT:
            issues.append(warning(f"transition_flow_{side}", solved.unit, re=round(rated[side]["reynolds"])))
    units = {"velocity": "m/s", "reynolds": "1", "friction_factor": "1", "h": "W/m2/K", "pressure_drop": "Pa"}
    return answer({
        "hairpins": q(model.hairpins, "1"), "branches": q(model.branches, "1"), "area": q(model.area, "m2"),
        "u_overall": q(rated["u"], "W/m2/K"), "duty": q(solved.duty, "W"), "ua_required": q(solved.ua, "W/K"),
        "area_required": q(solved.ua / rated["u"], "m2"), "overdesign": q(ua / solved.ua - 1, "1"),
        "mean_temperature_difference": q(solved.duty / solved.ua, "K"),
    }, issues, sides={side: {name: q(rated[side][name], unit) for name, unit in units.items()} for side in ("hot", "cold")})
