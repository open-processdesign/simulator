"""Constants of a property equation from measured values, with residuals and uncertainty (T371).

    {"equation": name, "data": text, "terms": n, "exponent": E of DIPPR 101, "weighting": "relative" | "absolute" | "given",
     "critical_temperature": K, "critical_pressure": Pa, "factor": unit of the data in SI, "temperature": K or None}

One point a line, `T value` or, for "given" weights, `T value standard_uncertainty`. The equations and the order of the constants are
those of `Component.correlations` (`adapters/correlations.py`), so that a result can be entered there with the same factor.

Least squares of the relative deviations, the absolute ones or those divided by the given uncertainty. Relative deviations of equations that are
the exponential of a sum are taken as ln(calculated/measured), which makes them linear. Constants that enter linearly are solved for
exactly (singular value decomposition of the scaled columns); the others start on a grid (variable projection, Golub and Pereyra, SIAM J.
Numer. Anal. 10 (1973) 413) and all are refined together. Derivatives are complex steps, exact to rounding.

Standard errors, 95 % intervals and the band of the curve are the linear approximation with Student's t (Seber and Wild, Nonlinear Regression).
Checks of the residuals: Student's test of the largest externally studentized residual with Bonferroni's correction (outlier), and
the runs test of Wald and Wolfowitz on their signs (an equation of the wrong shape).
"""

from __future__ import annotations

import math
from itertools import product
from typing import Any, Callable

from .core import Problem, answer, choice, known, number, optional, q, warning

_MAX = 5000
_LETTERS = "ABCDEFG"
#: equation: (least, usual and most constants to fit). DIPPR 101 has its exponent besides, DIPPR 105 the critical temperature.
TERMS = {"DIPPR100": (1, 3, 7), "DIPPR101": (2, 3, 4), "DIPPR102": (2, 3, 4), "DIPPR105": (3, 3, 3), "DIPPR106": (2, 2, 5),
         "DIPPR107": (5, 5, 5), "DIPPR116": (2, 4, 5), "ANTOINE": (3, 3, 3), "WAGNER25": (4, 4, 4), "WAGNER36": (4, 4, 4)}
_CRITICAL = {"DIPPR105", "DIPPR106", "DIPPR116", "WAGNER25", "WAGNER36"}
_EXPONENTIAL = {"DIPPR101", "DIPPR102", "DIPPR105", "DIPPR106", "ANTOINE", "WAGNER25", "WAGNER36"}


def read(text: str, width: int) -> list[list[float]]:
    rows = []
    for line, raw in enumerate(text.splitlines(), start=1):
        cells = raw.replace(";", " ").replace("\t", " ").split()
        if not cells:
            continue
        try:
            values = [float(c.replace(",", ".")) for c in cells]
        except ValueError:
            if not rows and not any(c[0].isdigit() for c in cells):  # a heading
                continue
            raise Problem("property_data_line", line=line) from None
        if len(values) < width or len(values) > 3 or not all(math.isfinite(v) and v > 0 for v in (values[0], *values[2:width])) or not math.isfinite(values[1]):
            raise Problem("property_data_line", line=line)
        rows.append(values[:width])
    if len(rows) > _MAX:
        raise Problem("out_of_range", spec="data", min=1, max=_MAX)
    return rows


def equation(name: str, n: int, exponent: float, Tc: float, Pc: float) -> tuple[Callable[[Any, Any], Any], list[int], list[list[float]]]:
    """(ln Y or Y as a function of the inner constants and T, places of the nonlinear constants, their starting grids).

    Inner constants are those of the equation but for a leading factor A, which enters as ln A where ln Y is used."""
    import numpy as np

    if name == "DIPPR100":
        return lambda p, T: sum(p[i] * T ** i for i in range(n)), [], []
    if name == "DIPPR101":
        return lambda p, T: p[0] + p[1] / T + (p[2] * np.log(T) if n > 2 else 0) + (p[3] * T ** exponent if n > 3 else 0), [], []
    if name == "DIPPR102":
        places = list(range(2, n))
        return (lambda p, T: p[0] + p[1] * np.log(T) - np.log(1 + (p[2] / T if n > 2 else 0) + (p[3] / T ** 2 if n > 3 else 0)), places,
                [[0.0, 50.0, 100.0, 200.0, 400.0, 800.0], [0.0, 1e4, 1e5]][: n - 2])
    if name == "DIPPR105":  # p = ln A, ln B, D
        return lambda p, T: p[0] - p[1] * (1 + (1 - T / Tc) ** p[2]), [2], [[0.2, 0.25, 0.2857, 0.32, 0.36, 0.42, 0.5]]
    if name == "DIPPR106":
        return lambda p, T: p[0] + sum(p[i] * (T / Tc) ** (i - 1) for i in range(1, n)) * np.log(1 - T / Tc), [], []
    if name == "DIPPR107":
        return (lambda p, T: p[0] + p[1] * ((p[2] / T) / np.sinh(p[2] / T)) ** 2 + p[3] * ((p[4] / T) / np.cosh(p[4] / T)) ** 2, [2, 4],
                [[600.0, 900.0, 1300.0, 1800.0, 2500.0], [300.0, 500.0, 750.0, 1100.0, 1600.0, 2400.0]])
    if name == "DIPPR116":
        powers = (0.0, 0.35, 2 / 3, 1.0, 4 / 3)
        return lambda p, T: sum(p[i] * (1 - T / Tc) ** powers[i] for i in range(n)), [], []
    if name == "ANTOINE":
        return lambda p, T: math.log(10) * (p[0] - p[1] / (T + p[2])), [2], [[-150.0, -100.0, -70.0, -50.0, -35.0, -20.0, 0.0, 30.0]]
    powers = (1.0, 1.5, 2.5, 5.0) if name == "WAGNER25" else (1.0, 1.5, 3.0, 6.0)
    return lambda p, T: math.log(Pc) + Tc / T * sum(p[i] * (1 - T / Tc) ** powers[i] for i in range(4)), [], []


def property_fit(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.optimize import least_squares
    from scipy.stats import norm
    from scipy.stats import t as student

    known(request, ("equation", "data", "terms", "exponent", "weighting", "critical_temperature", "critical_pressure", "factor", "temperature"))
    name = choice(request, "equation", TERMS)
    least, usual, most = TERMS[name]
    n = int(number(request, "terms", usual, low=least, high=most, closed=True, whole=True)) if least < most else usual
    weighting = choice(request, "weighting", ("relative", "absolute", "given"), "relative")
    exponent = number(request, "exponent", 6.0, low=-20, high=20) if name == "DIPPR101" and n == 4 else 0.0
    if name == "DIPPR101" and n == 4 and exponent == 0:
        raise Problem("out_of_range", spec="exponent", min=None, max=None)
    factor = number(request, "factor", 1.0)
    Tc = number(request, "critical_temperature") if name in _CRITICAL else math.inf
    Pc = number(request, "critical_pressure") / factor if name.startswith("WAGNER") else 1.0
    if not isinstance(request.get("data"), str) or not request["data"].strip():
        raise Problem("missing_spec", spec="data")
    rows = read(request["data"], 3 if weighting == "given" else 2)
    T, y = (np.array([row[i] for row in rows], dtype=float) for i in (0, 1))
    if len(T) < n + 1 or len(set(T)) < n:
        raise Problem("property_too_few", needed=n + 1)
    if T.max() >= Tc:
        raise Problem("property_critical", limit=Tc)
    logs = name in _EXPONENTIAL
    if (logs or weighting == "relative") and y.min() <= 0:
        raise Problem("property_positive")

    f, bent, grids = equation(name, n, exponent, Tc, Pc)
    # Deviations are (g(T) - g(y)) * weight, with g = ln for the relative ones of an exponential.
    in_logs = logs and weighting == "relative"
    weight = {"relative": 1 / np.abs(y) if weighting == "relative" and not logs else np.ones(len(y)), "absolute": np.ones(len(y)),
              "given": 1 / np.array([row[2] for row in rows]) if weighting == "given" else None}[weighting]
    target = np.log(y) if in_logs else y

    def curve(p: Any, at: Any) -> Any:
        inner = f(p, at)
        return np.exp(inner) if logs and not in_logs else inner

    def slopes(p: Any, at: Any) -> Any:
        out = []
        for i in range(n):
            moved = np.array(p, dtype=complex)
            moved[i] += 1e-30j * max(abs(moved[i]), 1.0)
            out.append(np.broadcast_to(np.imag(curve(moved, at)), at.shape) / (1e-30 * max(abs(p[i]), 1.0)))
        return np.array(out).T

    def linear(kept: tuple[float, ...]) -> tuple[Any, float]:
        """Constants that enter linearly, for given others: exact in ln Y or in Y, whichever is linear."""
        p = np.zeros(n)
        p[bent] = kept
        free = [i for i in range(n) if i not in bent]
        base = f(p, T)
        columns = np.array([f(p + np.eye(n)[i], T) - base for i in free]).T
        w = (weight * y if weighting != "relative" else np.ones(len(y))) if logs else weight  # d ln y = dy / y
        rhs = ((np.log(y) if logs else y) - base) * w
        columns = columns * w[:, None]
        size = np.linalg.norm(columns, axis=0)
        size[size == 0] = 1.0
        solution = np.linalg.lstsq(columns / size, rhs, rcond=1e-15)[0]
        p[free] = solution / size
        return p, float(np.sum((columns @ p[free] - rhs) ** 2))

    best: Any = None
    with np.errstate(all="ignore"):
        starts = sorted((linear(kept) for kept in product(*grids) if name != "ANTOINE" or kept[0] > -0.95 * T.min()), key=lambda s: s[1] if math.isfinite(s[1]) else math.inf)
        for start, _ in starts[:3]:
            if not bent and (in_logs or not logs):
                best = (start, float(np.sum(((curve(start, T) - target) * weight) ** 2)))
                break
            scale = np.maximum(np.abs(start), 1e-12)

            def misfit(z: Any) -> Any:
                r = (curve(z * scale, T) - target) * weight
                return np.where(np.isfinite(r), r, 1e10)

            fit = least_squares(misfit, start / scale, jac=lambda z: np.nan_to_num(slopes(z * scale, T) * weight[:, None] * scale), x_scale="jac", method="lm",
                                xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=2000)
            total = float(np.sum(fit.fun ** 2))
            if math.isfinite(total) and (best is None or total < best[1]):
                best = (fit.x * scale, total)
    if best is None or not math.isfinite(best[1]) or not np.all(np.isfinite(best[0])):
        raise Problem("property_no_fit")
    p, total = best
    deviations = (curve(p, T) - target) * weight
    degrees = len(T) - n
    s = math.sqrt(total / degrees)
    J = slopes(p, T) * weight[:, None]
    size = np.linalg.norm(J, axis=0)
    U, singular, right = np.linalg.svd(J / size, full_matrices=False)
    issues = []
    if singular[-1] < 1e-13 * singular[0]:
        raise Problem("property_too_few", needed=n + 1)
    root = s * (right.T / singular) / size[:, None]  # covariance = root rootᵀ
    errors, band = np.sqrt(np.sum(root ** 2, axis=1)), float(student.ppf(0.975, degrees))

    # The largest externally studentized residual, and the runs of signs along the temperature.
    leverage = np.minimum(np.sum(U ** 2, axis=1), 1 - 1e-12)
    noise = s > 1e-10 * float(np.max(np.abs(target * weight)))
    if noise and degrees > 1:
        internal = deviations / (s * np.sqrt(1 - leverage))
        external = internal * np.sqrt((degrees - 1) / np.maximum(degrees - internal ** 2, 1e-12))
        worst = int(np.argmax(np.abs(external)))
        if 2 * student.sf(abs(float(external[worst])), degrees - 1) * len(T) < 0.01:
            issues.append(warning("property_outlier", temperature=round(float(T[worst]), 3), value=float(y[worst])))
    if noise and len(T) >= 10:
        signs = deviations[np.argsort(T, kind="stable")] > 0
        up, down = int(signs.sum()), int((~signs).sum())
        if up and down:
            runs = 1 + int(np.sum(signs[1:] != signs[:-1]))
            mean, m = 2 * up * down / (up + down) + 1, up + down
            spread = math.sqrt(2 * up * down * (2 * up * down - m) / (m * m * (m - 1))) if 2 * up * down > m else 0.0
            if spread and norm.cdf((runs + 0.5 - mean) / spread) < 0.01:
                issues.append(warning("property_pattern"))

    def outer(i: int, v: float) -> float:
        """The constant as the equation is written: A and B of DIPPR 102, 105 and 106 are found as logarithms."""
        return math.exp(v) if (name in ("DIPPR102", "DIPPR105", "DIPPR106") and i == 0) or (name == "DIPPR105" and i == 1) else v

    names = ["A", "B", "D"] if name == "DIPPR105" else list(_LETTERS[:n])
    fitted, loose = [], []
    for i, letter in enumerate(names):
        value, half = outer(i, p[i]), band * float(errors[i])
        logged = value != p[i]
        ends = [float(outer(i, p[i] + d)) if not logged or half < 700 else None for d in (-half, half)]
        fitted.append([letter, float(value), float(errors[i] * (value if logged else 1)), *ends])
        if noise and not logged and abs(p[i]) < half:
            loose.append(letter)
    if loose:
        issues.append(warning("property_loose", constants=", ".join(loose)))
    if name == "DIPPR101" and n == 4:
        fitted.append(["E", exponent, None, None, None])
    if name == "DIPPR105":
        fitted.insert(2, ["C", Tc, None, None, None])

    def at(points: Any) -> tuple[Any, Any]:
        """Property and half width of the 95 % band of the curve."""
        inner = f(p, points)
        value = np.exp(inner) if logs else inner
        width = band * np.sqrt(np.sum((slopes(p, points) @ root) ** 2, axis=1)) * (value if in_logs else 1)
        return value, np.abs(width)

    calculated, width = at(T)
    relative = np.where(y != 0, calculated / np.where(y != 0, y, 1) - 1, np.nan)
    good = relative[np.isfinite(relative)]
    values = {"points": q(len(T), "1"), "constants": q(n, "1"), "standard_deviation": q(s, "1"), "sum_of_squares": q(total, "1"),
              "mean_deviation": q(float(np.mean(np.abs(good))) if len(good) else 0.0, "1"), "largest_deviation": q(float(np.max(np.abs(good))) if len(good) else 0.0, "1"),
              "condition_number": q(float(singular[0] / singular[-1]), "1"), "lowest_temperature": q(T.min(), "K"), "highest_temperature": q(T.max(), "K")}
    asked = optional(request, "temperature")
    if asked is not None:
        if asked >= Tc:
            raise Problem("property_critical", limit=Tc)
        value, half = at(np.array([asked]))
        if not math.isfinite(value[0]) or not math.isfinite(half[0]):
            raise Problem("property_no_fit")
        values |= {"value_there": q(value[0], "1"), "band_there": q(half[0], "1")}
        if not T.min() <= asked <= T.max():
            issues.append(warning("property_outside", temperature=asked, low=float(T.min()), high=float(T.max())))
    table = [[float(a), float(b), float(c), None if not math.isfinite(d) else 100 * float(d), float(e)] for a, b, c, d, e in zip(T, y, calculated, relative, width)]
    grid = np.linspace(T.min(), T.max(), 60)
    line, half = at(grid)
    return answer(values, issues, {"temperature": {"unit": "K", "values": grid.tolist()}, "curve": {"unit": "1", "values": line.tolist()},
                                   "curve_low": {"unit": "1", "values": (line - half).tolist()}, "curve_high": {"unit": "1", "values": (line + half).tolist()}},
                  {"fitted": {"columns": [{"key": "constant", "unit": "name"}, {"key": "value", "unit": "free"}, {"key": "standard_error", "unit": "free"},
                                          {"key": "low_95", "unit": "free"}, {"key": "high_95", "unit": "free"}], "rows": fitted},
                   "comparison": {"columns": [{"key": "temperature", "unit": "K"}, {"key": "measured", "unit": "free"}, {"key": "calculated", "unit": "free"},
                                              {"key": "deviation_percent", "unit": "free"}, {"key": "curve_band", "unit": "free"}], "rows": table[:400]}})
