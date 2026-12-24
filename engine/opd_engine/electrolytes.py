"""Salts, acids and bases in water (T187), for a request in SI units:

    {"type", "substances": [{"formula", "molality" (mol/kg of water)}], "temperature", "pressure"?,
     "end_temperature"? (temperature and solubility)}

`type` is the curve that goes with the state of the solution:
- "activity": the same mixture from dilute up to the given amounts, nothing precipitates;
- "evaporation": water is taken away; which salts come out, and when;
- "temperature": the same amounts from `temperature` to `end_temperature` (cooling crystallisation);
- "solubility": of the first substance, in water that holds the others, over the temperatures.

The state itself: species, pH, activity coefficients, osmotic coefficient and water activity from
Pitzer's model with reactions and precipitation (`adapters/pitzer.py`); vapour pressure, boiling and
freezing point and osmotic pressure from the water activity; density, heat capacity and viscosity
from Laliberté (J. Chem. Eng. Data 54 (2009) 1725).
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.pitzer import (MW_WATER, ElectrolyteError, Solution, charge, equilibrate, in_masters, solid_in_masters,
                              vapour_pressure)
from .data.electrolytes import IONS, LALIBERTE, PAIRS, SOLIDS, SPECIES
from .diagrams import DiagramError, _number

_R = 8.314462618
_LOW, _HIGH = 263.15, 423.15
_FUSION, _T_ICE, _CP_ICE = 6009.5, 273.15, 37.9  # J/mol, K, J/(mol·K) liquid less ice
_USUAL = 6.0  # mol/kg up to which most parameters were fitted
_TYPES = ("activity", "evaporation", "temperature", "solubility")


def _name(ion: str) -> str:
    return ion.rstrip("0123456789").rstrip("+-") if ion[-1].isdigit() else ion.rstrip("+-")


def _formula(cation: str, anion: str) -> str:
    zc, za = charge(cation), -charge(anion)
    g = math.gcd(zc, za)

    def part(name: str, n: int) -> str:
        return name if n == 1 else f"({name}){n}" if sum(c.isupper() for c in name) > 1 else f"{name}{n}"

    return part(_name(cation), za // g) + part(_name(anion), zc // g)


def _ions(cation: str, anion: str) -> dict[str, float]:
    zc, za = charge(cation), -charge(anion)
    g = math.gcd(zc, za)
    return {cation: za // g, anion: zc // g}


SUBSTANCES: dict[str, dict[str, float]] = {
    **{_formula(c, a): _ions(c, a) for c, a in PAIRS if c != "MgOH+" and (c, a) != ("H+", "HSO4-")},
    **{_formula(c, "CO3-2"): _ions(c, "CO3-2") for c in ("NH4+", "Mg+2", "Ca+2")},
    "CO2": {"CO2": 1}, "NH3": {"NH3": 1}, "HF": {"HF": 1},
}


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _issue(code: str, severity: Severity = Severity.WARNING, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("flowsheet", None), params)


def _amounts(substances: list[tuple[dict[str, float], float]], scale: float = 1.0) -> dict[str, float]:
    out: dict[str, float] = {}
    for ions, n in substances:
        for ion, k in ions.items():
            out[ion] = out.get(ion, 0.0) + k * n * scale
    return out


def _dissolved(s: Solution, ion: str) -> float:
    """Molality of an ion in all its forms; ions made from others only as themselves."""
    if ion in SPECIES:
        return s.molality[s.names.index(ion)] if ion in s.names else 0.0
    return sum(m * max(in_masters(n).get(ion, 0.0), 0.0) for n, m in zip(s.names, s.molality))


def _mean_gamma(s: Solution, ions: dict[str, float]) -> float | None:
    """Stoichiometric mean activity coefficient of a salt."""
    if len(ions) < 2:
        k = s.names.index(next(iter(ions)))
        return math.exp(s.ln_gamma[k])
    total = 0.0
    for ion, n in ions.items():
        k, m = s.names.index(ion), _dissolved(s, ion)
        if m <= 0:
            return None
        total += n * (math.log(s.molality[k] / m) + s.ln_gamma[k])
    return math.exp(total / sum(ions.values()))


def _liquid(s: Solution) -> dict[str, float]:
    """Amounts of ions in the liquid."""
    return {n: float(m) * s.water for n, m in zip(s.names, s.molality)}


def _at(s: Solution, T: float) -> Solution:
    """The same liquid at another temperature, all its salts still dissolved."""
    amounts = {}
    for name, n in _liquid(s).items():
        for ion, k in in_masters(name).items():
            amounts[ion] = amounts.get(ion, 0.0) + n * k
    water = s.water + amounts.pop("H2O", 0.0) * MW_WATER
    return equilibrate(amounts, water, T, precipitate=False)


def _root(f, low: float, high: float) -> float | None:
    """Bisection of a rising function; None if it does not change sign or the model fails."""
    try:
        if f(low) > 0 or f(high) < 0:
            return None
        for _ in range(40):
            middle = 0.5 * (low + high)
            low, high = (low, middle) if f(middle) > 0 else (middle, high)
            if high - low < 1e-4:
                break
    except (ElectrolyteError, ValueError, OverflowError):
        return None
    return 0.5 * (low + high)


def ice_activity(T: float) -> float:
    """ln of the water activity at which a solution is in equilibrium with ice."""
    return (_FUSION - _CP_ICE * _T_ICE) / _R * (1 / _T_ICE - 1 / T) + _CP_ICE / _R * math.log(T / _T_ICE)


def _freezing(s: Solution) -> float | None:
    if s.ln_water > -1e-7:
        return _T_ICE
    return _root(lambda T: ice_activity(T) - _at(s, T).ln_water, 233.15, _T_ICE)


def _boiling(s: Solution, P: float) -> float | None:
    return _root(lambda T: vapour_pressure(_at(s, T)) - P, max(s.T, 283.15) if vapour_pressure(s) < P else 283.15, 473.15)


def _mixture(s: Solution) -> tuple[float, list[tuple[float, tuple]]] | None:
    """Mass per kg of water and the mass fractions of salts that make up the ions, by shares of the charge."""
    from chemicals.elements import molecular_weight, nested_formula_parser

    ions: dict[str, float] = {}
    for name, m in zip(s.names, s.molality):
        for ion, k in (in_masters(name) if name == "HSO4-" else {name: 1.0}).items():
            if charge(ion):
                ions[ion] = ions.get(ion, 0.0) + k * float(m)
    small = 1e-4 * max(sum(ions.values()), 1e-9)
    if any(m > max(small, 1e-6) for n, m in zip(s.names, s.molality) if not charge(n)):
        return None
    ions = {n: m for n, m in ions.items() if m > small}
    plus = {n: m * charge(n) for n, m in ions.items() if charge(n) > 0}
    minus = {n: -m * charge(n) for n, m in ions.items() if charge(n) < 0}
    if not plus or not minus:
        return 1.0, []
    whole = sum(minus.values())
    rows = []
    for c, qc in plus.items():
        for a, qa in minus.items():
            row = LALIBERTE.get((c, a))
            if row is None:
                if qc * qa < 0.01 * whole * whole:
                    continue
                return None
            pair = _ions(c, a)
            moles = qc * qa / whole / (pair[c] * charge(c))
            rows.append((moles * sum(n * molecular_weight(nested_formula_parser(_name(i))) for i, n in pair.items()) / 1000, row))
    mass = 1 + sum(m for m, _ in rows)
    return mass, [(m / mass, row) for m, row in rows]


def _physical(s: Solution) -> dict[str, dict[str, Any]]:
    """Density, heat capacity and viscosity, where coefficients of every salt are known."""
    from thermo.electrochem import Laliberte_density_mix, Laliberte_heat_capacity_mix, Laliberte_viscosity_mix

    mixture = _mixture(s)
    if mixture is None:
        return {}
    ws = [w for w, _ in mixture[1]]
    if sum(ws) > max([row[3] for _, row in mixture[1]], default=1) * 1.05:
        return {}
    out = {}
    for key, unit, k, function in (("density", "kg/m3", 0, Laliberte_density_mix), ("viscosity", "Pa*s", 1, Laliberte_viscosity_mix),
                                   ("specific_heat", "J/(kg*K)", 2, Laliberte_heat_capacity_mix)):
        rows = [row[k] for _, row in mixture[1]]
        if all(row is not None for row in rows):
            columns = [list(c) for c in zip(*rows)] or [[]] * (5 if k == 0 else 6)
            value = function(s.T, ws, *columns)
            if math.isfinite(value) and value > 0:
                out[key] = _q(value, unit)
    return out


def _state(s: Solution, substances: list[tuple[dict[str, float], float]], P: float) -> dict[str, Any]:
    from chemicals.iapws import iapws95_rhol_sat

    ln_w = min(s.ln_water, 0.0)
    values: dict[str, Any] = {
        "ph": _q(s.pH, "1"),
        "ionic_strength": _q(s.ionic_strength, "mol/kg"),
        "water_activity": _q(math.exp(ln_w), "1"),
        "vapor_pressure": _q(vapour_pressure(s), "Pa"),
        "osmotic_pressure": _q(-ln_w * _R * s.T * iapws95_rhol_sat(max(s.T, 273.16)) / MW_WATER, "Pa"),
    }
    if not s.solids:
        gamma = _mean_gamma(s, substances[0][0])
        if gamma is not None:
            values["mean_activity_coefficient"] = _q(gamma, "1")
        particles = sum(_amounts(substances).values())
        values["osmotic_coefficient"] = _q(-s.ln_water / (MW_WATER * particles), "1")
    else:
        values["water_left"] = _q(s.water, "kg")
    boiling, freezing = _boiling(s, P), _freezing(s)
    if boiling is not None:
        values["boiling_point"] = _q(boiling, "K")
    if freezing is not None:
        values["freezing_point"] = _q(freezing, "K")
    values |= _physical(s)
    species = []
    for name, m, g in sorted(zip(s.names, s.molality, s.ln_gamma), key=lambda r: -r[1]):
        if m > 1e-12:
            data = IONS.get(name)
            species.append({"species": name, "molality": _q(m, "mol/kg"), "activity_coefficient": float(math.exp(g)),
                            "enthalpy_of_formation": _q(data[0], "J/mol") if data and data[0] is not None else None,
                            "gibbs_energy_of_formation": _q(data[1], "J/mol") if data and data[1] is not None else None,
                            "ionic_conductivity": _q(data[4], "S*m2/mol") if data and data[4] is not None else None})
    minerals = [{"solid": name, "formula": SOLIDS[name][0], "saturation_index": float(index) + 0.0, "amount": _q(s.solids.get(name, 0.0), "mol")}
                for name, index in sorted(s.saturation.items(), key=lambda r: (-s.solids.get(r[0], 0.0), -r[1])) if index > -3]
    return {"temperature": s.T, "values": values, "species_table": species, "minerals": minerals}


def _solids_columns(states: list[Solution | None]) -> dict[str, dict[str, Any]]:
    """Mol of every salt that comes out somewhere, and mol of its ions left in the liquid."""
    names = sorted({n for s in states if s for n, v in s.solids.items() if v > 1e-9})
    return {f"solid_{k}": {"unit": "mol", "label": f"{name} · {SOLIDS[name][0]}" if name != SOLIDS[name][0] else name,
                           "values": [None if s is None else s.solids.get(name, 0.0) for s in states]} for k, name in enumerate(names)}


def _series(solve, points: list[float]) -> list[Solution | None]:
    """States along a path, each from the one before; None where the model has no answer."""
    out: list[Solution | None] = []
    for x in points:
        try:
            out.append(solve(x, next((s for s in reversed(out) if s), None)))
        except (ElectrolyteError, OverflowError):
            out.append(None)
    return out


def _solubility(ions: dict[str, float], others: list[tuple[dict[str, float], float]], T: float, near: float | None) -> tuple[float, str] | None:
    """Molality at which the first salt made only of `ions` (and water) is saturated."""
    masters = {m for ion in ions for m in in_masters(ion)} | {"H2O"}
    own = [n for n in SOLIDS if set(solid_in_masters(n)) <= masters and SOLIDS[n][3]]

    def index(m: float) -> tuple[float, str]:
        s = equilibrate(_amounts([(ions, m), *others]), 1.0, T, precipitate=False)
        known = [(s.saturation[n], n) for n in own if n in s.saturation]
        if not known:
            raise ElectrolyteError("no solid")
        return max(known)

    try:
        if index(1e-7)[0] > 0:
            return None
        # Bracket from the last answer, or from dilute; then false position (Illinois) on ln m.
        low, high = (0.8 * near, 1.25 * near) if near else (1e-5, 1e-2)
        f_low, f_high = index(low)[0], index(high)[0]
        while f_low > 0:
            low, high, f_high = low / 4, low, f_low
            f_low = index(low)[0]
        while f_high < 0:
            low, f_low = high, f_high
            high = high * 4 if high < 0.1 else high * 1.6 if high < 1 else high + 0.6
            if high > 40:
                return None
            f_high = index(high)[0]
        for _ in range(60):
            middle = math.exp((f_high * math.log(low) - f_low * math.log(high)) / (f_high - f_low))
            value, solid = index(middle)
            if abs(value) < 1e-7 or high / low - 1 < 1e-7:
                return middle, solid
            if value > 0:
                high, f_high, f_low = middle, value, f_low / 2
            else:
                low, f_low, f_high = middle, value, f_high / 2
    except (ElectrolyteError, OverflowError):
        pass
    return None


def _temperature(request: dict[str, Any], key: str) -> float:
    T = _number(request, key)
    if not _LOW <= T <= _HIGH:
        raise DiagramError("out_of_range", target=key, spec=key, min=_LOW, max=_HIGH)
    return T


def _curve(kind: str, substances: list[tuple[dict[str, float], float]], T: float, request: dict[str, Any]) -> tuple[dict[str, Any], list[Solution | None]]:
    if kind == "activity":
        shares = [(k / 40) ** 2 for k in range(1, 41)]
        states = _series(lambda x, _: equilibrate(_amounts(substances, x), 1.0, T, precipitate=False), shares)
        ions, n = substances[0]
        return {"molality": {"unit": "mol/kg", "values": [x * n for x in shares]},
                "mean_activity_coefficient": {"unit": "1", "values": [s and _mean_gamma(s, ions) for s in states]},
                "osmotic_coefficient": {"unit": "1", "values": [s and -s.ln_water / (MW_WATER * sum(_amounts(substances, x).values())) for s, x in zip(states, shares)]},
                "water_activity": {"unit": "1", "values": [s and math.exp(s.ln_water) for s in states]}}, states
    if kind == "evaporation":
        shares = [k * 0.03 for k in range(30)] + [0.9 + k * 0.005 for k in range(20)]
        states = _series(lambda x, last: equilibrate(_amounts(substances), 1 - x, T, guess=last), shares)
        return {"evaporated": {"unit": "1", "values": shares}, "ph": {"unit": "1", "values": [s and s.pH for s in states]},
                "water_activity": {"unit": "1", "values": [s and math.exp(s.ln_water) for s in states]}, **_solids_columns(states)}, states
    end = _temperature(request, "end_temperature")
    if abs(end - T) < 1:
        raise DiagramError("out_of_range", target="end_temperature", spec="end_temperature", min=_LOW, max=_HIGH)
    Ts = [T + (end - T) * k / 40 for k in range(41)]
    if kind == "temperature":
        states = _series(lambda x, last: equilibrate(_amounts(substances), 1.0, x), Ts)
        return {"temperature": {"unit": "K", "values": Ts}, **_solids_columns(states)}, states
    found: list[tuple[float, str] | None] = []
    for x in Ts:
        last = found[-1] if found else None
        found.append(_solubility(substances[0][0], substances[1:], x, last and last[0]))
    labels = sorted({f[1] for f in found if f})
    columns = {f"solubility_{k}": {"unit": "mol/kg", "label": f"{name} · {SOLIDS[name][0]}" if name != SOLIDS[name][0] else name,
                                   "values": [f[0] if f and f[1] == name else None for f in found]} for k, name in enumerate(labels)}
    return {"temperature": {"unit": "K", "values": Ts}, **columns}, []


def electrolytes(request: dict[str, Any]) -> dict[str, Any]:
    try:
        kind = request.get("type")
        if kind not in _TYPES:
            raise DiagramError("invalid_option", target="electrolytes", option="type")
        T = _temperature(request, "temperature")
        P = _number(request, "pressure") if request.get("pressure") is not None else 101325.0
        substances = []
        for row in request.get("substances") or []:
            formula = row.get("formula")
            if formula not in SUBSTANCES:
                raise DiagramError("unknown_substance", target="substances", formula=str(formula))
            n = _number(row, "molality")
            substances.append((SUBSTANCES[formula], n))
        if not substances:
            raise DiagramError("missing_spec", target="substances", spec="substances")
        try:
            state = equilibrate(_amounts(substances), 1.0, T)
        except (ElectrolyteError, OverflowError):
            raise DiagramError("electrolyte_failed", target="substances") from None
        columns, states = _curve(kind, substances, T, request)
    except DiagramError as error:
        return {"ok": False, "issues": [Issue(Severity.ERROR, error.code, f"issues.{error.code}", Target("flowsheet", None), error.params)]}
    issues: list[Issue] = []
    present = {n for n, m in zip(state.names, state.molality) if m > 1e-2}

    def named(pairs: list[tuple[str, str]]) -> str:
        return ", ".join(f"{c} – {a}" for c, a in pairs if c in present and a in present)

    if missing := named(state.model.missing):
        issues.append(_issue("electrolyte_pair_missing", pairs=missing))
    temperatures = [T] if kind in ("activity", "evaporation") else [T, request["end_temperature"]]
    if any(abs(x - 298.15) > 10 for x in temperatures):
        if fixed := named(state.model.only_25):
            issues.append(_issue("electrolyte_only_25", pairs=fixed))
    peak = max((float(s.molality.max()) for s in [state, *states] if s), default=0.0)
    if peak > 2 * _USUAL:
        issues.append(_issue("electrolyte_concentrated", Severity.INFO, value=round(peak, 1)))
    if not any(any(v is not None for v in c["values"]) for k, c in columns.items() if k.startswith("solubility")) and kind == "solubility":
        issues.append(_issue("electrolyte_no_solid"))
    return {"ok": True, "issues": issues, **_state(state, substances, P), "columns": columns}
