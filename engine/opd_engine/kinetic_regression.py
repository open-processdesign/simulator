"""Fit one engine rate law to isothermal concentration histories (T293).

Request: `reaction` uses the kinetics adapter's reaction options, `fit` lists
`k0`, `Ea`, or `orders.<component>`, and `experiments` contains records such as
`{"temperature": 320, "initial": {"A": 2, "B": 0}, "points":
[{"time": 1, "concentrations": {"A": 1.5}}]}`. For `mode: "pfr"` use
`residence_time` in place of `time`. Specify all initial concentrations in
each experiment and any subset of measured components at each time.

Uses the constant-volume batch balance dC/dt = nu*r, equivalent to plug flow
at constant volumetric flow (Fogler, Elements of Chemical Reaction Engineering,
5th ed., ch. 1-3). SI throughout. Partial pressures and equilibrium activities
assume an ideal gas. Equilibrium requires the supplied ln K correlation.
Catalyst-based rates require `catalyst_density` in kg/m3. Optional reverse,
equilibrium and adsorption parameters are held fixed.

Least squares weights every measured concentration equally. The reference
temperature is the reciprocal of the mean reciprocal temperature across
informative experiments. Optional `bounds` are [lower, upper] in SI, keyed by
the fitted names except that `k_ref` replaces `k0`. The numerical defaults are
1e-30 to 1e30 for k_ref, 0 to 500 kJ/mol for Ea, and 0 to 8 for orders, raised
as needed for an equilibrium rate law. Three starts perturb the supplied
reaction parameters within these bounds. The returned standard
errors, correlation and marginal Student-t intervals are local linear
approximations in the reported k0, Ea and order coordinates (Seber and Wild,
Nonlinear Regression). Intervals are untruncated and are unreliable at bounds.
"""

from __future__ import annotations

import json
import math
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, FiniteFloat, ValidationError
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares
from scipy.stats import t as student_t

from .adapter import Severity
from .adapters.kinetics import R_GAS, parse_rate_laws, rates
from .models import _Strict
from .regression import DiagramError, _issue
from .runtime import _issue_dict

Nonnegative = Annotated[FiniteFloat, Field(ge=0)]
Positive = Annotated[FiniteFloat, Field(gt=0)]


class _Arrhenius(_Strict):
    k0: Nonnegative
    Ea: Nonnegative = 0.0
    orders: dict[str, Nonnegative] = Field(default_factory=dict)


class _AdsorptionTerm(_Strict):
    K0: Nonnegative
    dH: FiniteFloat = 0.0
    orders: dict[str, Nonnegative] = Field(default_factory=dict)


class _Adsorption(_Strict):
    terms: list[_AdsorptionTerm] = Field(min_length=1)
    exponent: Nonnegative = 1.0


class _Equilibrium(_Strict):
    ln_k: dict[Literal["a", "b", "c"], FiniteFloat] = Field(min_length=1)


class _Reaction(_Arrhenius):
    stoichiometry: dict[str, FiniteFloat]
    basis: Literal["concentration", "partial_pressure"] = "concentration"
    per: Literal["volume", "catalyst_mass"] = "volume"
    reverse: _Arrhenius | None = None
    equilibrium: _Equilibrium | None = None
    adsorption: _Adsorption | None = None


class _Point(_Strict):
    time: Nonnegative | None = None
    residence_time: Nonnegative | None = None
    concentrations: dict[str, Nonnegative] = Field(min_length=1)


class _Experiment(_Strict):
    temperature: Positive
    initial: dict[str, Nonnegative] = Field(min_length=1)
    points: list[_Point] = Field(min_length=1)


class _Request(_Strict):
    reaction: _Reaction
    fit: list[str] = Field(min_length=1)
    experiments: list[_Experiment] = Field(min_length=1)
    mode: Literal["batch", "pfr"] = "batch"
    bounds: dict[str, tuple[FiniteFloat, FiniteFloat]] = Field(default_factory=dict)
    catalyst_density: Positive | None = None


def _history(law, temperature, initial, nu, times, density):
    """Integrate the single extent up to a depletion boundary, if reached."""
    def limit(sign):
        indices = sign * nu > 0
        return min(initial[indices] / (sign * nu[indices]), default=math.inf)

    lower, upper = -limit(1), limit(-1)
    extent = np.zeros_like(times)
    if times[-1] > 0 and lower < upper:
        def rhs(_, state):
            x = np.clip(state[0], lower, upper)
            concentrations = np.maximum(0, initial + nu * x)
            total = float(sum(concentrations))
            if total == 0:
                return [0.0]
            pressure = total * R_GAS * temperature
            return rates([law], temperature, pressure, (concentrations / total).tolist(), 1 / total, density)

        def depleted(_, state):
            return upper - state[0]

        def exhausted(_, state):
            return state[0] - lower

        depleted.terminal = exhausted.terminal = True
        depleted.direction = exhausted.direction = -1
        event_bounds = [(event, bound) for event, bound in [(depleted, upper), (exhausted, lower)]
                        if math.isfinite(bound)]
        atol = 1e-13 * max(float(max(initial)) / float(max(abs(nu))), 1e-12)
        sol = solve_ivp(rhs, (0, times[-1]), [0.0], dense_output=True, events=[event for event, _ in event_bounds],
                        method="LSODA", rtol=1e-11, atol=atol)
        if not sol.success:
            raise ValueError(sol.message)
        extent = np.clip(sol.sol(np.minimum(times, sol.t[-1]))[0], lower, upper)
        for terminal, (_, bound) in zip(sol.t_events, event_bounds):
            if terminal.size:
                extent[times >= terminal[0]] = bound
    return np.maximum(0, initial + extent[:, None] * nu)


def _fit(ask):
    def invalid(option):
        raise DiagramError("invalid_option", target="kinetic regression", option=option)

    reaction = ask.reaction
    ids = list(ask.experiments[0].initial)
    orders = [f"orders.{cid}" for cid in ids]
    names = ask.fit
    if len(set(names)) != len(names) or set(names) - {"k0", "Ea", *orders}:
        invalid("fit")
    if reaction.equilibrium and reaction.reverse:
        invalid("equilibrium and reverse")
    if reaction.per == "catalyst_mass" and ask.catalyst_density is None:
        invalid("catalyst_density")
    if not any(value < 0 for value in reaction.stoichiometry.values()):
        invalid("stoichiometry")
    try:
        law, = parse_rate_laws([reaction.model_dump(exclude_none=True)], ids)
    except KeyError as exc:
        invalid(f"unknown reaction component {exc}")
    nu = np.array(law.stoichiometry)
    histories, temperatures, observed = [], [], []
    informative = 0
    clock = "time" if ask.mode == "batch" else "residence_time"
    other = "residence_time" if clock == "time" else "time"
    for exp in ask.experiments:
        if exp.initial.keys() != set(ids):
            invalid("initial concentrations must name the same components")
        times, rows, columns = [], [], []
        for i, point in enumerate(exp.points):
            at = getattr(point, clock)
            if at is None or getattr(point, other) is not None or point.concentrations.keys() - set(ids):
                invalid(f"points[{i}].{clock} or concentrations")
            times.append(at)
            rows.extend([i] * len(point.concentrations))
            indices = [ids.index(cid) for cid in point.concentrations]
            columns.extend(indices)
            observed.extend(point.concentrations.values())
            informative += sum(at > 0 and nu[j] != 0 for j in indices)
        if any(times[i] > 0 and nu[j] != 0 for i, j in zip(rows, columns)):
            temperatures.append(exp.temperature)
        histories.append((exp.temperature, np.array([exp.initial[c] for c in ids]), np.array(times), rows, columns))
    if informative <= len(names):
        raise DiagramError("regression_too_few", needed=len(names) + 1)
    if "Ea" in names and min(temperatures) == max(temperatures):
        invalid("fitting Ea requires more than one temperature")

    inv_ref = float(np.mean(1 / np.array(temperatures)))
    # Scale energy so one unit produces about one log-rate unit across the data.
    energy_scale = R_GAS / max(1 / min(temperatures) - 1 / max(temperatures), inv_ref * 1e-6)
    bound_names = ["k_ref" if n == "k0" else n for n in names]
    if ask.bounds.keys() - set(bound_names):
        invalid("bounds")
    initial_orders = list(law.orders)
    minimum_orders = [max(0.0, -v) if law.ln_k else 0.0 for v in nu]
    ea, k0 = law.Ea, law.k0
    log_seed = math.log(k0) - ea * inv_ref / R_GAS if k0 > 0 else 0.0
    low, high, seed = [], [], []
    for n in bound_names:
        if n == "k_ref":
            a, b = ask.bounds.get(n, (1e-30, 1e30))
            if not 0 < a < b:
                invalid(f"bounds.{n}")
            a, b, start = math.log(a), math.log(b), log_seed
        elif n == "Ea":
            a, b = ask.bounds.get(n, (0.0, 5e5))
            if not 0 <= a < b:
                invalid(f"bounds.{n}")
            a, b, start = a / energy_scale, b / energy_scale, ea / energy_scale
        else:
            j = orders.index(n)
            minimum = minimum_orders[j]
            a, b = ask.bounds.get(n, (minimum, max(8.0, minimum + 4.0)))
            if not minimum <= a < b:
                invalid(f"bounds.{n}")
            start = initial_orders[j]
        low.append(a)
        high.append(b)
        seed.append(start)
    if any(n not in names and order < minimum for n, order, minimum in zip(orders, initial_orders, minimum_orders)):
        invalid("equilibrium orders")

    low, high = np.array(low), np.array(high)
    y = np.array(observed)
    scale = max(max(observed), *(max(h[1]) for h in histories), 1e-12)

    def predict(values):
        params = dict(zip(names, map(float, values)))
        energy = params["Ea"] * energy_scale if "Ea" in params else ea
        law.orders = [params.get(n, order) for n, order in zip(orders, initial_orders)]
        law.Ea = 0.0
        predicted = []
        for temperature, initial, times, rows, columns in histories:
            if "k0" in params:
                law.k0 = math.exp(params["k0"] + energy * (inv_ref - 1 / temperature) / R_GAS)
            else:
                law.k0 = k0 * math.exp(-energy / (R_GAS * temperature))
            grid, index = np.unique(times, return_inverse=True)
            history = _history(law, temperature, initial, nu, grid, ask.catalyst_density or 1.0)
            predicted.extend(history[index[rows], columns])
        return np.array(predicted)

    def residuals(values):
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                return (predict(values) - y) / scale
        except (ArithmeticError, ValueError):
            return np.full(len(y), 1e6)

    # Keep starts just inside bounds, including when the supplied seed is at zero.
    width = high - low
    center = np.clip(seed, low + 1e-7 * width, high - 1e-7 * width)
    step = np.array([2.0 if n == "k0" else min(1.0, w / 8) for n, w in zip(names, width)])
    starts = [np.clip(center + offset * step, low + 1e-7 * width, high - 1e-7 * width)
              for offset in (0, -1, 1)]
    fits = [least_squares(residuals, start, bounds=(low, high), jac="3-point", x_scale="jac",
                          max_nfev=150, ftol=1e-10, gtol=1e-12, xtol=1e-10) for start in starts]
    best = min((fit for fit in fits if fit.success and not np.all(fit.fun == 1e6)), key=lambda fit: fit.cost, default=None)
    if best is None:
        raise DiagramError("regression_failed")
    predicted = predict(best.x)
    values = dict(zip(names, map(float, best.x)))
    energy = values["Ea"] * energy_scale if "Ea" in values else ea
    transform = np.eye(len(names))
    if "Ea" in values:
        transform[names.index("Ea"), names.index("Ea")] = energy_scale
        values["Ea"] = energy
    if "k0" in values:
        i = names.index("k0")
        values["k0"] = math.exp(values["k0"] + energy * inv_ref / R_GAS)
        transform[i, i] = values["k0"]
        if "Ea" in values:
            transform[i, names.index("Ea")] = values["k0"] * inv_ref * energy_scale / R_GAS

    issues = []
    errors, correlation = dict.fromkeys(names), None
    _, singular, vectors = np.linalg.svd(best.jac, full_matrices=False)
    if singular[-1] <= 1e-6 * singular[0]:
        issues.append(_issue_dict(_issue(Severity.WARNING, "regression_undetermined")))
    else:
        # Only time-varying observations of reacting components inform the
        # fit. All readings with specified initial conditions still contribute
        # to the residual variance under the common measurement error model.
        dof = len(y) - len(names)
        jacobian_inverse = (transform @ vectors.T) / singular
        norm = np.linalg.norm(jacobian_inverse, axis=1)
        normalized = jacobian_inverse / norm[:, None]
        correlation = np.clip(normalized @ normalized.T, -1, 1).tolist()
        errors = dict(zip(names, (norm * math.sqrt(2 * best.cost / dof)).tolist()))
    if np.any(best.active_mask):
        issues.append(_issue_dict(_issue(Severity.WARNING, "regression_limit")))
    critical = float(student_t.ppf(0.975, len(y) - len(names)))
    intervals = {n: None if errors[n] is None else [v - critical * errors[n], v + critical * errors[n]]
                 for n, v in values.items()}
    residual = (predicted - y).tolist()
    fitted_points, offset = [], 0
    for exp in ask.experiments:
        points = []
        for point in exp.points:
            components = point.concentrations
            end = offset + len(components)
            points.append({clock: getattr(point, clock), "measured": components,
                           "calculated": dict(zip(components, predicted[offset:end].tolist())),
                           "residuals": dict(zip(components, residual[offset:end]))})
            offset = end
        fitted_points.append({"temperature": exp.temperature, "points": points})
    return {"ok": True, "parameters": values, "parameter_order": names, "standard_errors": errors,
            "correlation": correlation, "intervals_95": intervals, "reference_temperature": 1 / inv_ref,
            "k_ref": math.exp(math.log(values.get("k0", k0)) - energy * inv_ref / R_GAS)
            if values.get("k0", k0) > 0 else 0.0,
            "rmse": math.sqrt(math.fsum(r * r for r in residual) / len(y)),
            "experiments": fitted_points, "issues": issues}


def fit_kinetics(request: dict) -> dict:
    """Fit the selected reaction parameters and return a JSON-ready result."""
    try:
        result = _fit(_Request.model_validate(request))
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        issue = _issue(Severity.ERROR, exc.code, **exc.params)
    except ValidationError as exc:
        error = exc.errors()[0]
        option = ".".join(map(str, error["loc"]))
        issue = _issue(Severity.ERROR, "invalid_option", target="kinetic regression", option=option)
    except (ArithmeticError, ValueError, np.linalg.LinAlgError):
        issue = _issue(Severity.ERROR, "regression_failed")
    return {"ok": False, "issues": [_issue_dict(issue)]}
