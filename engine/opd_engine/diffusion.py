"""Binary diffusion coefficients with their applicability (T198).

`diffusion(doc, request)` for two components of the document (SI):

    {"a": component id, "b": component id, "temperature", "pressure": 101325, "fraction_a": 0.5}

Gas, at low pressure (Poling, Prausnitz and O'Connell, *The Properties of Gases and Liquids*, 5th ed.,
ch. 11):
- Fuller, Schettler and Giddings (1966), with the diffusion volumes of table 11-1 (`mass_transfer.py`);
  average error about 5 % in Poling's comparison.
- Chapman–Enskog, eq. 11-3.2, D = 0.00266 T^1.5 / (P M_AB^0.5 σ_AB² Ω_D) in cm²/s with P in bar,
  Ω_D of Neufeld, Janzen and Aziz (1972); Lennard-Jones parameters from Poling's table B-1 (through
  `chemicals`), else from the critical point after Bird, Stewart and Lightfoot (ε/k = 0.77 T_c,
  σ = 2.44 (T_c/P_c)^⅓ with P_c in atm). ε_AB = √(ε_A ε_B), σ_AB = (σ_A + σ_B)/2. Polar gases fit
  the Lennard-Jones potential poorly.
- Both are low-pressure methods; above 10 bar a warning says so (Poling, §11-5).

Liquid:
- Wilke and Chang (1955) at infinite dilution of each in the other (`mass_transfer.py`), with the
  pure solvent's viscosity at T; average error about 10 % (Poling, §11-9), not for viscous
  solvents (a warning above 20 mPa·s).
- Vignes' logarithmic mean at the given mole fraction, without the thermodynamic factor.
- No liquid values when either component is above its critical temperature.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue
from .models import load
from .mass_transfer import _ASSOCIATION, diffusion_volume, gas_diffusion, liquid_diffusion

_ATM = 101325.0


def lennard_jones(cas: str, Tc: float, Pc: float) -> tuple[float, float, str]:
    """(ε/k in K, σ in Å, source) for one molecule."""
    from chemicals.lennard_jones import (Stockmayer, Stockmayer_methods, epsilon_Bird_Stewart_Lightfoot_critical, molecular_diameter,
                                         molecular_diameter_methods)

    poling = "Poling et al. (2001)"
    if poling in Stockmayer_methods(CASRN=cas) and poling in molecular_diameter_methods(CASRN=cas):
        return Stockmayer(CASRN=cas, method=poling), molecular_diameter(CASRN=cas, method=poling), "table"
    return epsilon_Bird_Stewart_Lightfoot_critical(Tc), 2.44 * (Tc / (Pc / _ATM)) ** (1 / 3), "critical"


def chapman_enskog(T: float, P: float, m1: float, m2: float, lj1: tuple[float, float], lj2: tuple[float, float]) -> float:
    """m²/s; molar masses in kg/mol, (ε/k, σ) pairs in K and Å."""
    from chemicals.lennard_jones import collision_integral_Neufeld_Janzen_Aziz

    mass = 2 / (1 / (1000 * m1) + 1 / (1000 * m2))
    epsilon, sigma = math.sqrt(lj1[0] * lj2[0]), (lj1[1] + lj2[1]) / 2
    omega = collision_integral_Neufeld_Janzen_Aziz(T / epsilon, 1, 1)
    return 1e-4 * 0.00266 * T ** 1.5 / (P / 1e5 * math.sqrt(mass) * sigma ** 2 * omega)


def _q(value: float | None, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .adapters.reference import _Thermo

    ids = [c["id"] for c in doc.get("components") or []]
    a, b = request.get("a"), request.get("b")
    if a not in ids or b not in ids or a == b:
        raise DiagramError("diffusion_pair")
    values_in = {}
    for name, default in (("temperature", None), ("pressure", _ATM), ("fraction_a", 0.5)):
        v = request.get(name, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (name != "fraction_a" and v == 0) \
                or (name == "fraction_a" and v > 1):
            raise DiagramError("out_of_range", target="diffusion", spec=name, min=0, max=1 if name == "fraction_a" else None)
        values_in[name] = float(v)
    T, P, xa = values_in["temperature"], values_in["pressure"], values_in["fraction_a"]
    th = _Thermo(load({k: v for k, v in doc.items() if k != "results"}))
    i, j = ids.index(a), ids.index(b)
    c = th.constants
    mass = [mw / 1000 for mw in c.MWs]
    issues: list[Issue] = []

    def warn(code: str, **params: Any) -> None:
        issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", "diffusion"), {"target": "diffusion", **params}))

    values: dict[str, dict[str, Any]] = {}
    volumes = [diffusion_volume(str(th.cas[k]), c.atomss[k], c.smiless[k]) for k in (i, j)]
    if None in volumes:
        warn("diffusion_no_fuller_volume")
    else:
        values["gas_fuller"] = _q(gas_diffusion(T, P, mass[i], mass[j], volumes[0], volumes[1]), "m2/s")
    sources = []
    if all(c.Tcs[k] and c.Pcs[k] for k in (i, j)):
        lj = [lennard_jones(str(th.cas[k]), c.Tcs[k], c.Pcs[k]) for k in (i, j)]
        sources = [s for _, _, s in lj]
        values["gas_chapman_enskog"] = _q(chapman_enskog(T, P, mass[i], mass[j], lj[0][:2], lj[1][:2]), "m2/s")
    if P > 1e6:
        warn("diffusion_high_pressure")

    def viscosity(k: int) -> float | None:
        try:
            mu = th.props.ViscosityLiquids[k](T, P)
        except Exception:  # noqa: BLE001 - a correlation outside its range
            return None
        return mu if mu and math.isfinite(mu) and mu > 0 else None

    supercritical = any(c.Tcs[k] and T >= c.Tcs[k] for k in (i, j))
    mu = [None, None] if supercritical else [viscosity(k) for k in (i, j)]
    if None in mu or not all(c.Vcs[k] for k in (i, j)):
        warn("diffusion_no_liquid")
    else:
        a_in_b = liquid_diffusion(T, mu[1], mass[j], _ASSOCIATION.get(str(th.cas[j]), 1.0), c.Vcs[i])
        b_in_a = liquid_diffusion(T, mu[0], mass[i], _ASSOCIATION.get(str(th.cas[i]), 1.0), c.Vcs[j])
        values.update({"liquid_a_in_b": _q(a_in_b, "m2/s"), "liquid_b_in_a": _q(b_in_a, "m2/s"),
                       "liquid_vignes": _q(a_in_b ** (1 - xa) * b_in_a ** xa, "m2/s"),
                       "viscosity_a": _q(mu[0], "Pa*s"), "viscosity_b": _q(mu[1], "Pa*s")})
        if max(mu) > 0.02:
            warn("diffusion_viscous_solvent")
        boiling = [c.Tbs[k] for k in (i, j)]
        melting = [c.Tms[k] for k in (i, j)]
        if any(t and T > t for t in boiling) and P <= 2 * _ATM or any(t and T < t for t in melting):
            warn("diffusion_liquid_range")
    if not values:
        raise DiagramError("diffusion_no_method")
    return {"ok": True, "values": values, "diffusion": {"lennard_jones_sources": sources,
                                                         "fuller_volumes": [v for v in volumes]}, "issues": issues}


def diffusion(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Gas and liquid diffusion coefficients of a pair; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "diffusion": {"lennard_jones_sources": [], "fuller_volumes": []},
            "issues": [_issue(Severity.ERROR, code, **params)]}
