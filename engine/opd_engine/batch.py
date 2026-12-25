"""Batch reactor and simple (Rayleigh) batch distillation (T151).

A batch has no steady streams, so these are separate calculations next to the flowsheet.
`batch(doc, request)` reads `components` and `thermo` of the document. Requests (SI units):

    {"type": "reactor", "charge": {component: mol}, "temperature", "pressure", "time",
     "phase": "gas" | "liquid", "constant": "volume" | "pressure", "volume"?, "catalyst_mass"?,
     "energy": "isothermal" | "duty", "duty"? (W), "reactions": [rate laws as in the CSTR]}

    {"type": "distillation", "charge", "pressure", "stop": {"distilled": fraction of the charge}
     or {"component", "still_fraction"}, "boilup"? (mol/s)}

Reactor: dn_i/dt = V Σ_k ν_ik r_k (Fogler, *Elements of Chemical Reaction Engineering*, ch. 2
and 13). Energy balance on a formation-enthalpy basis: enthalpy changes by the duty at constant
pressure, internal energy at constant volume. A liquid keeps its charged volume; with
"constant": "volume" the pressure of a gas follows from its amount and temperature. With feeds, a
withdrawal or a jacket the request goes to `semibatch` (T404-T406).

Distillation: vapour leaves in equilibrium with the well-mixed still (Rayleigh, Phil. Mag. 4
(1902) 521): dx_i/ds = x_i − y_i with s = ln(L₀/L), at the bubble point of the still.
"""

from __future__ import annotations

import math
from typing import Any

from . import semibatch
from .adapter import Severity
from .adapters.equilibrium import EquilibriumError
from .adapters.kinetics import KineticsError, check_feed, molar_volume, parse_rate_laws, rates
from .adapters.reference import _check_kinetics, _Thermo
from .diagrams import DiagramError, _column, _issue, _number
from .models import Flowsheet, Unit, load

_POINTS = 61
_TRACE = 1e-6


def _charge(fs: Flowsheet, request: dict[str, Any]) -> list[float]:
    charge = request.get("charge")
    ids = [c.id for c in fs.components]
    if not isinstance(charge, dict) or not charge:
        raise DiagramError("batch_charge")
    unknown = sorted(set(charge) - set(ids))
    if unknown:
        raise DiagramError("unknown_component", components=unknown)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in charge.values()):
        raise DiagramError("batch_charge")
    amounts = [float(charge.get(cid, 0.0)) for cid in ids]
    if sum(amounts) <= 0:
        raise DiagramError("batch_charge")
    return amounts


def _choice(request: dict[str, Any], name: str, options: tuple[str, ...]) -> str:
    value = request.get(name, options[0])
    if value not in options:
        raise DiagramError("invalid_option", target="batch", option=name)
    return value


# ---------------------------------------------------------------------------- reactor


def _reactor(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    n0 = _charge(fs, request)
    T0, P0, t_end = (_number(request, k) for k in ("temperature", "pressure", "time"))
    phase = _choice(request, "phase", ("gas", "liquid"))
    constant = _choice(request, "constant", ("volume", "pressure"))
    energy = _choice(request, "energy", ("isothermal", "duty"))
    duty = float(request.get("duty", 0.0)) if energy == "duty" else 0.0
    ids = [c.id for c in fs.components]
    reactor = Unit(id="batch", type="pfr", options={"reactions": request.get("reactions"), "phase": phase})
    problems = _check_kinetics(reactor, ids)
    if problems:
        return {"ok": False, "columns": {}, "issues": problems}
    th = _Thermo(fs)
    laws = parse_rate_laws(request["reactions"], ids, th)
    for k, law in enumerate(laws, start=1):
        masses = [v * m for v, m in zip(law.stoichiometry, th.constants.MWs)]
        if abs(math.fsum(masses)) > 1e-3 * sum(map(abs, masses)):
            raise DiagramError("unbalanced_reaction", target="batch", reaction=k, imbalance=round(math.fsum(masses), 4))
    catalyst = _number(request, "catalyst_mass") if any(law.per_mass for law in laws) else 0.0

    if any(request.get(k) for k in semibatch.KEYS):
        volume = _number(request, "volume") if request.get("volume") is not None else None
        return semibatch.semibatch(th, ids, laws, request, n0, phase, constant, energy, catalyst, volume)
    try:
        check_feed(laws, ids, n0)
    except KineticsError as exc:
        raise DiagramError(exc.code, target="batch", **exc.params) from exc
    model = th.flasher.gas if phase == "gas" else th.flasher.liquid
    fixed_volume = constant == "volume" or phase == "liquid"

    def state(T: float, P: float, n: list[float]) -> Any:
        total = sum(n)
        return model.to(T=T, P=P, zs=[v / total for v in n])

    def contents(T: float, n: list[float]) -> float:
        """Volume of the contents at the starting pressure."""
        total = sum(n)
        return total * molar_volume(th, phase, T, P0, [v / total for v in n])

    V0 = contents(T0, n0)
    if "volume" in request and request["volume"] is not None:
        V0 = _number(request, "volume")
        if phase == "gas" and constant == "volume":
            P0 = _pressure(state, T0, n0, V0, P0)

    def conditions(T: float, n: list[float]) -> tuple[float, float]:
        """(P, V) of the contents."""
        if not fixed_volume:
            return P0, contents(T, n)
        return (_pressure(state, T, n, V0, P0) if phase == "gas" else P0), V0

    def content(T: float, n: list[float]) -> float:
        """Enthalpy, or internal energy of a gas at constant volume, with formation enthalpy (J)."""
        total = sum(n)
        P, V = conditions(T, n)
        H = total * (state(T, P, n).H() + th.Hf([v / total for v in n]))
        return H - P * V if fixed_volume and phase == "gas" else H

    start = content(T0, n0) if energy == "duty" else 0.0
    last = [T0]

    def temperature(t: float, n: list[float]) -> float:
        if energy == "isothermal":
            return T0
        target = start + duty * t
        low, high = last[0] - 5.0, last[0] + 5.0
        while content(low, n) > target:
            low -= 2 * (high - low)
            if low < 50.0:
                raise DiagramError("batch_temperature")
        while content(high, n) < target:
            high += 2 * (high - low)
            if high > 5000.0:
                raise DiagramError("batch_temperature")
        last[0] = float(brentq(lambda T: content(T, n) - target, low, high, xtol=1e-9))
        return last[0]

    count = len(n0)

    def derivative(t: float, y: Any) -> list[float]:
        n = [max(float(v), 0.0) for v in y[:count]]
        T = temperature(t, n)
        P, V = conditions(T, n)
        total = sum(n)
        r = rates(laws, T, P, [v / total for v in n], V / total, catalyst / V)
        return [V * sum(law.stoichiometry[i] * rk for law, rk in zip(laws, r)) for i in range(count)]

    grid = [t_end * k / (_POINTS - 1) for k in range(_POINTS)]
    sol = solve_ivp(derivative, (0.0, t_end), n0, method="LSODA", t_eval=grid, rtol=1e-8, atol=1e-11 * sum(n0))
    if not sol.success or sol.y.shape[1] != _POINTS:
        raise DiagramError("batch_not_converged")
    amounts = [[max(float(v), 0.0) for v in sol.y[:, k]] for k in range(_POINTS)]
    last[0] = T0
    temperatures, pressures, volumes, heats = [], [], [], []
    initial = content(T0, n0) if energy == "isothermal" and _has_formation(th, n0, amounts[-1]) else None
    for t, n in zip(grid, amounts):
        T = temperature(t, n)
        P, V = conditions(T, n)
        temperatures.append(T)
        pressures.append(P)
        volumes.append(V)
        heats.append(duty * t if energy == "duty" else None if initial is None else content(T, n) - initial)
    return {"ok": True, "columns": {
        "time": _column("s", grid),
        "temperature": _column("K", temperatures),
        "pressure": _column("Pa", pressures),
        "volume": _column("m3", volumes),
        "heat": _column("J", heats),
        **{f"n_{cid}": _column("mol", [n[i] for n in amounts]) for i, cid in enumerate(ids)},
    }, "values": {f"conversion_{cid}": {"value": 1 - amounts[-1][i] / n0[i], "unit": "1"}
                  for i, cid in enumerate(ids) if n0[i] > 0}, "issues": list(th.issues)}


def _pressure(state: Any, T: float, n: list[float], V: float, guess: float) -> float:
    """Pressure at which the gas fills V."""
    from scipy.optimize import brentq

    total = sum(n)
    ideal = total * 8.314462618 * T / V
    error = lambda P: total * state(T, P, n).V() / V - 1
    if abs(error(ideal)) < 1e-12:
        return ideal
    low, high = 0.5 * ideal, 1.5 * ideal
    while error(low) < 0:
        low *= 0.5
        if low < 1.0:
            raise DiagramError("batch_not_converged")
    while error(high) > 0:
        high *= 1.5
        if high > 1e10:
            raise DiagramError("batch_not_converged")
    return float(brentq(error, low, high, rtol=1e-12))


def _has_formation(th: Any, *compositions: list[float]) -> bool:
    return all(hf is not None or not any(n[i] > 0 for n in compositions) for i, hf in enumerate(th.constants.Hfgs))


# ----------------------------------------------------------------------- distillation


def _distillation(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    from scipy.integrate import solve_ivp

    n0 = _charge(fs, request)
    P = _number(request, "pressure")
    ids = [c.id for c in fs.components]
    if sum(v > 0 for v in n0) < 2:
        raise DiagramError("batch_mixture")
    L0 = sum(n0)
    x0 = [v / L0 for v in n0]
    stop = request.get("stop") if isinstance(request.get("stop"), dict) else {}
    distilled = stop.get("distilled")
    key = target = None
    if distilled is not None:
        if isinstance(distilled, bool) or not isinstance(distilled, (int, float)) or not 0 < distilled < 1:
            raise DiagramError("out_of_range", target="distilled", spec="distilled", min=0, max=1)
        s_end = -math.log(1 - distilled)
    else:
        if stop.get("component") not in ids:
            raise DiagramError("batch_stop")
        key, target = ids.index(stop["component"]), stop.get("still_fraction")
        if isinstance(target, bool) or not isinstance(target, (int, float)) or not 0 < target < 1:
            raise DiagramError("out_of_range", target="still_fraction", spec="still_fraction", min=0, max=1)
        s_end = -math.log(1e-4)  # at most 99.99 % distilled
    boilup = _number(request, "boilup") if request.get("boilup") is not None else None
    th = _Thermo(fs)

    def boil(x: Any) -> tuple[float, list[float], float, float]:
        """Bubble temperature, vapour composition, and enthalpies of liquid and vapour."""
        # The flash is unreliable near 1e-9 and below: calculate at 1e-6 and scale by Henry's law, y ∝ x.
        raised = [max(float(v), _TRACE) if start > 0 else 0.0 for v, start in zip(x, x0)]
        total = sum(raised)
        try:
            res = th.flash_raw([v / total for v in raised], P=P, VF=0.0)
            y = [float(v) * max(float(w), 0.0) / r if r > 0 else 0.0 for v, w, r in zip(res.gas.zs, x, raised)]
            return float(res.T), [v / sum(y) for v in y], float(res.liquid0.H()), float(res.gas.H())
        except Exception as exc:
            raise DiagramError("diagram_no_equilibrium") from exc

    def derivative(s: float, y: Any) -> list[float]:
        vapor = boil(y)[1]
        return [float(x) - v for x, v in zip(y, vapor)]

    events = None
    if key is not None:
        def reached(s: float, y: Any) -> float:
            return float(y[key]) - target

        reached.terminal = True  # type: ignore[attr-defined]
        if abs(x0[key] - target) < 1e-12:
            raise DiagramError("batch_stop_unreachable")
        events = reached
    sol = solve_ivp(derivative, (0.0, s_end), x0, method="LSODA", events=events, dense_output=True, rtol=1e-8, atol=1e-11)
    if not sol.success:
        raise DiagramError("batch_not_converged")
    if key is not None:
        if sol.status != 1:
            raise DiagramError("batch_stop_unreachable")
        s_end = float(sol.t_events[0][0])
    # Equal steps in the amount distilled.
    fractions = [(1 - math.exp(-s_end)) * k / (_POINTS - 1) for k in range(_POINTS)]
    rows = []
    for f in fractions:
        x = [max(float(v), 0.0) for v in sol.sol(-math.log1p(-f))]
        x = [v / sum(x) for v in x]
        rows.append((f, x, *boil(x)))
    distillate = [[(n0[i] - L0 * (1 - f) * x[i]) / (L0 * f) if f > 0 else y[i] for i in range(len(ids))]
                  for f, x, _, y, _, _ in rows]
    # Heat to the still: enthalpy left in it plus the vapour carried away minus the charge.
    heat, carried = [0.0], 0.0
    for a, b in zip(rows, rows[1:]):
        carried += L0 * (b[0] - a[0]) * 0.5 * (a[5] + b[5])
        heat.append(L0 * (1 - b[0]) * b[4] + carried - L0 * rows[0][4])
    columns = {
        "distilled": _column("1", fractions),
        "temperature": _column("K", [r[2] for r in rows]),
        "heat": _column("J", heat),
        **{f"x_{cid}": _column("1", [r[1][i] for r in rows]) for i, cid in enumerate(ids)},
        **{f"y_{cid}": _column("1", [r[3][i] for r in rows]) for i, cid in enumerate(ids)},
        **{f"distillate_{cid}": _column("1", [d[i] for d in distillate]) for i, cid in enumerate(ids)},
    }
    if boilup is not None:
        columns["time"] = _column("s", [L0 * f / boilup for f in fractions])
    return {"ok": True, "columns": columns, "values": {
        "distillate": {"value": L0 * fractions[-1], "unit": "mol"},
        "residue": {"value": L0 * (1 - fractions[-1]), "unit": "mol"},
        "heat": {"value": heat[-1], "unit": "J"},
    }, "issues": list(th.issues)}


def batch(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `columns`, `values` and `issues`; never raises for bad input."""
    kind = request.get("type")
    draft = {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
             "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
             "units": [], "streams": []}
    failed = {"ok": False, "type": kind, "columns": {}, "values": {}}
    try:
        fs = load(draft)
        if fs.thermo.package == "IAPWS97":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        if kind == "reactor":
            return {"values": {}, "type": kind, **_reactor(fs, request)}
        if kind == "distillation":
            return {"type": kind, **_distillation(fs, request)}
        raise DiagramError("invalid_option", target="batch", option="type")
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except EquilibriumError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, target="batch", **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
