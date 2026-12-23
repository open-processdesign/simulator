"""Components defined by the user (T149): constants entered by hand, the rest estimated.

Precedence per property: the entered value, then the Joback group contributions (Joback & Reid,
Chem. Eng. Commun. 57 (1987) 233) if groups are given, then a correlation from the other
constants:

    ω    Lee–Kesler vapour-pressure equation through the boiling point (AIChE J. 21 (1975) 510)
    Vc   from Zc = 0.2905 − 0.085 ω (Reid, Prausnitz & Poling, *The Properties of Gases and
         Liquids*, 4th ed.)

Every resolved value carries its source: "user", "joback" or "correlation".
"""

from __future__ import annotations

import math
from typing import Any

from chemicals.acentric import LK_omega
from chemicals.elements import molecular_weight, nested_formula_parser
from fluids.constants import R
from thermo import ChemicalConstantsPackage, Joback
from thermo.group_contribution.joback import JOBACK_GROUPS

from ..models import Component

_T_REF = 298.15
_JOBACK_CP_RANGE = (250.0, 1500.0)
GROUPS = {g.group: number for number, g in JOBACK_GROUPS.items()}


class UserComponentError(ValueError):
    """`code` names the message the app shows beside the form."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def resolve(component: Component) -> dict[str, tuple[Any, str]]:
    """{property: (value in SI, source)} for a user component; raises if one cannot be had."""
    user = component.user
    assert user is not None
    out: dict[str, tuple[Any, str]] = {}
    counts, atoms = _groups(component)
    if atoms is None and component.formula:
        try:
            atoms = {k: float(v) for k, v in nested_formula_parser(component.formula).items()}
            molecular_weight(atoms)  # raises for an unknown element
            if not atoms:
                raise ValueError("no elements")
        except Exception as exc:
            raise UserComponentError("formula", f"{component.name}: formula {component.formula!r} not understood") from exc

    def pick(name: str, value: Any, joback: Any = None, correlation: Any = None) -> Any:
        for candidate, source in ((value, "user"), (joback, "joback"), (correlation, "correlation")):
            candidate = candidate() if callable(candidate) else candidate
            if candidate is not None:
                out[name] = (candidate, source)
                return candidate
        return None

    def estimate(function: Any) -> Any:
        return function if counts else None

    M = pick("molar_mass", user.molar_mass_kg_mol, correlation=molecular_weight(atoms) * 1e-3 if atoms else None)
    Tb = pick("boiling_point", user.boiling_point_K, estimate(lambda: Joback.Tb(counts)))
    Tc = pick("critical_temperature", user.critical_temperature_K, estimate(lambda: Joback.Tc(counts, Tb)))
    Pc = pick("critical_pressure", user.critical_pressure_Pa,
              estimate(lambda: Joback.Pc(counts, int(sum(atoms.values())))))
    missing = [n for n, v in (("molar mass", M), ("boiling point", Tb), ("critical temperature", Tc),
                              ("critical pressure", Pc)) if v is None]
    if missing:
        raise UserComponentError("incomplete", f"{component.name}: enter the {', '.join(missing)} or the Joback groups")
    if Tc <= Tb:
        raise UserComponentError("critical", f"{component.name}: the critical temperature must be above the boiling point")
    omega = pick("acentric_factor", user.acentric_factor, correlation=lambda: float(LK_omega(Tb, Tc, Pc)))
    pick("critical_volume", user.critical_volume_m3_mol, estimate(lambda: Joback.Vc(counts)),
         lambda: (0.2905 - 0.085 * omega) * R * Tc / Pc)
    pick("heat_of_formation", user.heat_of_formation_J_mol, estimate(lambda: Joback.Hf(counts)))
    pick("gibbs_of_formation", user.gibbs_of_formation_J_mol, estimate(lambda: Joback.Gf(counts)))
    cp = user.gas_heat_capacity
    pick("gas_heat_capacity", None if cp is None else (cp.T_min, cp.T_max, list(cp.coefficients)),
         estimate(lambda: (*_JOBACK_CP_RANGE, [float(c) for c in Joback.Cpig_coeffs(counts)])))
    if user.antoine is not None:
        a = user.antoine
        out["antoine"] = ((a.T_min, a.T_max, a.A, a.B, a.C), "user")
    if atoms:
        out["atoms"] = (atoms, "joback" if counts else "user")
    return out


def _groups(component: Component) -> tuple[dict[int, int] | None, dict[str, float] | None]:
    """Joback counts by group number, and the atoms they add up to."""
    given = component.user.joback_groups  # type: ignore[union-attr]
    if not given:
        return None, None
    unknown = sorted(set(given) - set(GROUPS))
    if unknown:
        raise UserComponentError("group", f"{component.name}: unknown Joback group {', '.join(unknown)}")
    counts = {GROUPS[name]: n for name, n in given.items() if n > 0}
    atoms: dict[str, float] = {}
    for number, n in counts.items():
        for element, k in JOBACK_GROUPS[number].atoms.items():
            atoms[element] = atoms.get(element, 0) + n * k
    return counts or None, atoms or None


def user_constants(component: Component) -> ChemicalConstantsPackage:
    p = {name: value for name, (value, _) in resolve(component).items()}
    Hf, Gf = p.get("heat_of_formation"), p.get("gibbs_of_formation")
    atoms = p.get("atoms")
    MW = p["molar_mass"] * 1e3
    # Atoms per gram, for heat-capacity correlations; an alkane's value if no formula is known.
    similarity = sum(atoms.values()) / MW if atoms else (3 * (MW - 2.016) / 14.027 + 2) / MW
    return ChemicalConstantsPackage(
        CASs=[""], names=[component.name], MWs=[MW], Tbs=[p["boiling_point"]],
        Tcs=[p["critical_temperature"]], Pcs=[p["critical_pressure"]], Vcs=[p["critical_volume"]],
        Zcs=[p["critical_pressure"] * p["critical_volume"] / (R * p["critical_temperature"])],
        omegas=[p["acentric_factor"]], similarity_variables=[similarity], atomss=[atoms],
        Hfgs=[Hf], Gfgs=[Gf], Sfgs=[None if Hf is None or Gf is None else (Hf - Gf) / _T_REF],
    )


def apply_correlations(components: list[Component], props: Any) -> None:
    """Give user components their own heat capacity and vapour pressure in place of estimates."""
    for k, component in enumerate(components):
        if component.user is None:
            continue
        p = {name: value for name, (value, _) in resolve(component).items()}
        if "gas_heat_capacity" in p:
            T_min, T_max, coefficients = p["gas_heat_capacity"]
            _set(props.HeatCapacityGases[k], "DIPPR100", T_min, T_max, dict(zip("ABCDE", coefficients)))
        if "antoine" in p:
            T_min, T_max, A, B, C = p["antoine"]
            _set(props.VaporPressures[k], "Antoine", T_min, T_max, {"A": A, "B": B, "C": C})


def _set(correlation: Any, model: str, T_min: float, T_max: float, coefficients: dict[str, float]) -> None:
    correlation.add_correlation(name="USER", model=model, Tmin=T_min, Tmax=T_max, **coefficients)
    correlation.method = "USER"


def property_rows(component: Component) -> list[dict[str, Any]]:
    """Resolved scalar constants with units and sources, for display."""
    units = {"molar_mass": "kg/mol", "boiling_point": "K", "critical_temperature": "K", "critical_pressure": "Pa",
             "critical_volume": "m3/mol", "acentric_factor": "1", "heat_of_formation": "J/mol",
             "gibbs_of_formation": "J/mol"}
    resolved = resolve(component)
    return [{"name": n, "value": float(resolved[n][0]), "unit": unit, "source": resolved[n][1]}
            if n in resolved and math.isfinite(resolved[n][0]) else
            {"name": n, "value": None, "unit": unit, "source": "missing"} for n, unit in units.items()]
