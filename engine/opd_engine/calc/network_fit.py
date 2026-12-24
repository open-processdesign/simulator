"""Rate constants of several coupled reactions from concentration histories (T414), SI.

    {"reactions": text, "data": text, "reference_temperature": or None, "weighting": "absolute" | "relative"}

One reaction per line, `A + 2 B -> C ; k = 1e-3 ; Ea = 50000 ; orders A 1 B 1`. `k` is the first guess at the reference
temperature. A constant written with `*` behind it (`k = 1e-3*`) is kept. Without `orders` the law is that of mass action; without
`Ea` the activation energy is zero and kept. An activation energy is fitted if it is given and the data have more than one
temperature. The data are a table: a line `T t A B C`, then one sample a line; t = 0 starts an experiment and `-` is a
value that was not measured (the format of the single-reaction tool, T293).

Balance of a batch of constant volume or of plug flow at constant volumetric flow, dC/dt = Σ ν_k k_k ΠC^n, integrated with
its sensitivities by differences. The logarithms of the k at the reference temperature are fitted together with Ea/(R T_ref)
(`scipy.least_squares`, up to five starts, until two agree); the reparameterisation at the mean temperature takes most of the correlation out.

Identifiability: the singular values of the Jacobian of the logarithms. With s the residual standard deviation, a direction in which a
change by a factor e moves the predictions by less than 2 s cannot be found from the data; it is reported with the constants in it. Standard
errors, correlations and 95 % intervals are the linear approximation (Seber and Wild, Nonlinear Regression).
Method and reference data: Box, Hunter, MacGregor and Erjavec, Technometrics 15 (1973) 33, on α-pinene.
"""

from __future__ import annotations

import math
import re
from typing import Any

from .core import Problem, answer, choice, known, optional, q, warning

R = 8.314462618
_MAX = 20000
_NAME = re.compile(r"^[A-Za-z_][\w().\-]*$")


def _side(text: str, sign: int, line: int) -> dict[str, float]:
    out: dict[str, float] = {}
    for part in text.split("+"):
        found = re.match(r"^\s*(\d+(?:\.\d+)?)?\s*\*?\s*([A-Za-z_][\w().\-]*)\s*$", part)
        if not found:
            raise Problem("network_reaction", line=line)
        out[found[2]] = out.get(found[2], 0.0) + sign * float(found[1] or 1)
    return out


def parse_reactions(text: str) -> list[dict[str, Any]]:
    reactions = []
    for line, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        head, *settings = raw.split(";")
        if head.count("->") != 1:
            raise Problem("network_reaction", line=line)
        left, right = head.split("->")
        used, made = _side(left, -1, line), _side(right, 1, line)
        nu = {c: used.get(c, 0) + made.get(c, 0) for c in {**used, **made}}
        r: dict[str, Any] = {"nu": nu, "orders": {c: -v for c, v in used.items()}, "k": None, "keep_k": False, "Ea": 0.0, "keep_Ea": True}
        for setting in settings:
            word = setting.strip()
            constant = re.match(r"^(k|Ea)\s*=?\s*([-+.\deE]+)\s*(\*?)$", word)
            if constant:
                try:
                    value = float(constant[2])
                except ValueError:
                    raise Problem("network_reaction", line=line) from None
                r[constant[1]], r[f"keep_{constant[1]}"] = value, bool(constant[3])
            elif word.startswith("orders"):
                parts = word.split()[1:]
                try:
                    r["orders"] = {c: float(n) for c, n in zip(parts[::2], parts[1::2])}
                except ValueError:
                    raise Problem("network_reaction", line=line) from None
                if not parts or len(parts) % 2 or min(r["orders"].values()) < 0:
                    raise Problem("network_reaction", line=line)
            elif word:
                raise Problem("network_reaction", line=line)
        if r["k"] is None or not math.isfinite(r["k"]) or r["k"] <= 0 or not math.isfinite(r["Ea"]):
            raise Problem("network_constant", line=line)
        reactions.append(r)
    if not 1 <= len(reactions) <= 12:
        raise Problem("network_reaction", line=1)
    return reactions


def parse_data(text: str) -> tuple[list[str], list[dict[str, Any]]]:
    lines = [(k, line.split()) for k, line in enumerate(text.splitlines(), start=1) if line.strip()]
    if not lines or len(lines[0][1]) < 3 or not all(_NAME.match(s) for s in lines[0][1][2:]) or len(set(lines[0][1][2:])) != len(lines[0][1]) - 2:
        raise Problem("network_data", line=lines[0][0] if lines else 1)
    species, experiments = lines[0][1][2:], []
    for line, cells in lines[1:]:
        try:
            T, t, *values = [None if c in ("-", "–") else float(c.replace(",", ".")) for c in cells]
        except ValueError:
            raise Problem("network_data", line=line) from None
        if T is None or t is None or T <= 0 or t < 0 or len(values) != len(species) or any(v is not None and not (v >= 0 and math.isfinite(v)) for v in values):
            raise Problem("network_data", line=line)
        if t == 0:
            if None in values:
                raise Problem("network_data", line=line)
            experiments.append({"T": T, "start": dict(zip(species, values)), "times": [], "rows": []})
        elif not experiments or experiments[-1]["T"] != T or (experiments[-1]["times"] and t <= experiments[-1]["times"][-1]):
            raise Problem("network_data", line=line)
        else:
            experiments[-1]["times"].append(t)
            experiments[-1]["rows"].append(values)
    experiments = [e for e in experiments if e["times"]]
    if not experiments or len(lines) > _MAX:
        raise Problem("network_data", line=lines[-1][0])
    return species, experiments


def network_fit(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.integrate import solve_ivp
    from scipy.optimize import least_squares
    from scipy.stats import t as student

    known(request, ("reactions", "data", "reference_temperature", "weighting"))
    for name in ("reactions", "data"):
        if not isinstance(request.get(name), str) or not request[name].strip():
            raise Problem("missing_spec", spec=name)
    reactions = parse_reactions(request["reactions"])
    measured, experiments = parse_data(request["data"])
    species = [*measured, *sorted({c for r in reactions for c in (*r["nu"], *r["orders"])} - set(measured))]
    index = {c: i for i, c in enumerate(species)}
    nu = np.array([[r["nu"].get(c, 0.0) for r in reactions] for c in species])
    orders = np.array([[r["orders"].get(c, 0.0) for c in species] for r in reactions])
    temperatures = [e["T"] for e in experiments]
    several = max(temperatures) - min(temperatures) > 0.1
    T_ref = optional(request, "reference_temperature") or len(temperatures) / sum(1 / T for T in temperatures)
    weighting = choice(request, "weighting", ("absolute", "relative"), "absolute")

    names, start = [], []
    for k, r in enumerate(reactions, start=1):
        if not r["keep_k"]:
            names.append(("k", k - 1))
            start.append(math.log(r["k"]))
        if not r["keep_Ea"] and several:
            names.append(("Ea", k - 1))
            start.append(r["Ea"] / (R * T_ref))
    observed = np.array([v for e in experiments for row in e["rows"] for v in row if v is not None])
    mask = np.array([v is not None for e in experiments for row in e["rows"] for v in row])
    if not names:
        raise Problem("network_nothing")
    if len(observed) <= len(names):
        raise Problem("network_too_few", needed=len(names) + 1)
    largest = {c: max([e["start"][c] for e in experiments] + [row[i] for e in experiments for row in e["rows"] if row[i] is not None]) for i, c in enumerate(measured)}
    if weighting == "relative":
        weight = np.array([1 / (max(largest[c], 1e-300)) for e in experiments for _ in e["rows"] for c in measured])[mask]
    else:
        weight = np.full(len(observed), 1 / max(largest.values()))

    def predict(values: Any) -> Any:
        k_ref, energy = np.array([r["k"] for r in reactions]), np.array([r["Ea"] / (R * T_ref) for r in reactions])
        for (kind, j), value in zip(names, values):
            if kind == "k":
                k_ref[j] = math.exp(min(max(value, -200), 200))
            else:
                energy[j] = value
        out = []
        for e in experiments:
            k = k_ref * np.exp(np.clip(energy * (1 - T_ref / e["T"]), -200, 200))
            c0 = np.array([e["start"].get(c, 0.0) for c in species])

            def rhs(_: float, c: Any) -> Any:
                c = np.maximum(c, 0.0)
                return nu @ (k * np.prod(np.where(orders > 0, c ** orders, 1.0), axis=1))

            sol = solve_ivp(rhs, (0.0, e["times"][-1]), c0, method="LSODA", t_eval=e["times"], rtol=1e-9, atol=1e-11 * max(c0.max(), 1e-300))
            if not sol.success or sol.y.shape[1] != len(e["times"]):
                return None
            out.append(sol.y[: len(measured)].T.ravel())
        return np.concatenate(out)[mask]

    def residual(values: Any) -> Any:
        found = predict(values)
        return np.full(len(observed), 1e3) if found is None or not np.all(np.isfinite(found)) else (found - observed) * weight

    best, agreed = None, 0
    for shift in (0.0, 1.0, -1.0, 2.5, -2.5):  # until two starts end at the same sum of squares
        first = [s + (shift if kind == "k" else 0.0) for (kind, _), s in zip(names, start)]
        fit = least_squares(residual, first, x_scale=1.0, xtol=1e-10, ftol=1e-10, gtol=1e-14, diff_step=1e-4, max_nfev=60)
        if best is not None and abs(fit.cost - best.cost) <= 1e-6 * best.cost + 1e-14:
            agreed += 1
        if best is None or fit.cost < best.cost:
            best = fit
        if agreed:
            break
    if best is None or np.all(best.fun == 1e3):
        raise Problem("network_no_fit")
    free = len(observed) - len(names)
    s = math.sqrt(2 * best.cost / free)
    _, singular, right = np.linalg.svd(best.jac, full_matrices=False)
    issues, label = [], [f"{kind}{j + 1}" for kind, j in names]
    weak = [m for m, value in enumerate(singular) if value < max(2 * s, 1e-5 * singular[0])]
    for m in weak[:3]:
        parts = [label[i] for i in np.argsort(-abs(right[m])) if abs(right[m][i]) > 0.3]
        issues.append(warning("network_unidentified", constants=", ".join(parts)))
    covariance = s * s * (right.T / np.maximum(singular, 1e-300) ** 2) @ right
    errors = np.sqrt(np.diag(covariance))
    band = float(student.ppf(0.975, free))
    rows = []
    for i, ((kind, j), value) in enumerate(zip(names, best.x)):
        if weak and any(abs(right[m][i]) > 0.3 for m in weak):
            rows.append([label[i], math.exp(value) if kind == "k" else value * R * T_ref, None, None, None])
        elif kind == "k":
            rows.append([label[i], math.exp(value), math.exp(value) * errors[i], math.exp(value - band * errors[i]), math.exp(value + band * errors[i])])
        else:
            scale = R * T_ref
            rows.append([label[i], value * scale, errors[i] * scale, (value - band * errors[i]) * scale, (value + band * errors[i]) * scale])
    correlation = covariance / np.outer(errors, errors)
    pairs = sorted(((abs(correlation[a][b]), label[a], label[b], float(correlation[a][b])) for a in range(len(names)) for b in range(a)), reverse=True)
    if not weak and pairs and pairs[0][0] > 0.95:
        issues.append(warning("network_correlated", first=pairs[0][2], second=pairs[0][1], value=round(pairs[0][3], 3)))
    predicted = iter(best.fun / weight + observed)
    points = [[e["T"], t, c, v, float(next(predicted))] for e in experiments for t, row in zip(e["times"], e["rows"]) for c, v in zip(measured, row) if v is not None]
    total = float(np.sum((best.fun / weight) ** 2))
    return answer(
        {"sum_of_squares": q(total, "1"), "standard_deviation": q(math.sqrt(total / free), "mol/m3"), "points": q(len(observed), "1"), "constants": q(len(names), "1"),
         "condition_number": q(float(singular[0] / max(singular[-1], 1e-300)), "1"), "reference_temperature": q(T_ref, "K")}, issues, None,
        {"fitted": {"columns": [{"key": "constant", "unit": "name"}, {"key": "value", "unit": "free"}, {"key": "standard_error", "unit": "free"}, {"key": "low_95", "unit": "free"}, {"key": "high_95", "unit": "free"}], "rows": rows},
         **({"correlations": {"columns": [{"key": "constant", "unit": "name"}, {"key": "with_constant", "unit": "name"}, {"key": "correlation", "unit": "free"}],
                              "rows": [[a, b, c] for _, a, b, c in pairs[:10]]}} if pairs else {}),
         "comparison": {"columns": [{"key": "temperature", "unit": "K"}, {"key": "time", "unit": "s"}, {"key": "species", "unit": "name"}, {"key": "measured", "unit": "mol/m3"}, {"key": "calculated", "unit": "mol/m3"}],
                        "rows": points[:400]}})
