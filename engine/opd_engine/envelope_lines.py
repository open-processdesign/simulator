"""PR and SRK quality lines and binary critical locus (T196).

Call envelope_lines(doc, request) or put options alongside the document's
components and thermo. "mole_fractions" maps IDs to overall mole fractions
(normalized). "qualities" lists molar vapour fractions (default 0, 0.5, 1).
"start_pressure" (Pa) defaults to 1 bar. "critical_locus" requests a binary
locus using the two active components, or the two document components when
no fractions are supplied. "locus_points" sets the composition grid size.

Michelsen, Fluid Phase Equilib. 4 (1980) 1: variable-specification
continuation in log K, log T, log P. At specified quality q use
x = z / (1 + q(K - 1)), y = Kx and sum(y - x) = 0. Report the maximum
log fugacity and composition closure residual. Stop near phase coalescence
before the corrector can converge to the trivial one-phase solution.

Heidemann and Khalil, AIChE J. 26 (1980) 769–779: at fixed T,V the lowest
eigenvalue of d(ln f)/dn vanishes and the third Helmholtz derivative along
its null direction vanishes. Use central differences of EOS log fugacity
at fixed total volume and follow roots across composition. The search can
miss disconnected roots and does not certify global phase stability.
All temperatures are in K and pressures in Pa.
"""

from dataclasses import asdict
import json
import math

import numpy as np
from fluids.constants import R
from scipy.optimize import root
from thermo import PR, SRK

from .adapters.reference import _Thermo
from .diagrams import DiagramError, _number, _subset
from .models import load


def _quality(th, z, q, start):
    points = []
    reason = "initial_flash_failed"
    n = len(z)
    gas, liquid = th.flasher.gas, th.flasher.liquid

    def equilibrium(u):
        log_k = u[:n]
        k = np.exp(log_k)
        T, P = np.exp(u[n:])
        x = z / (1 + q * (k - 1))
        y = k * x
        l = liquid.to(T=T, P=P, zs=(x / x.sum()).tolist())
        g = gas.to(T=T, P=P, zs=(y / y.sum()).tolist())
        residual = np.r_[log_k + np.array(g.lnphis()) - l.lnphis(), (y - x).sum()]
        return residual, x, y, l.V(), g.V()

    try:
        seed = th.flash_raw(z.tolist(), P=start, VF=q)
        u = np.r_[np.log(np.array(seed.gas.zs) / seed.liquid0.zs), math.log(seed.T), math.log(start)]
        polished = root(lambda v: np.r_[equilibrium(v)[0], v[-1] - math.log(start)], u)
        if np.max(np.abs(polished.x - u)) < 0.05:
            u = polished.x
        direction = np.eye(n + 2)[-1]
        for _ in range(400):
            r, x, y, vl, vg = equilibrium(u)
            error = float(np.max(np.abs(r)))
            separation = max(float(np.max(np.abs(u[:n]))), abs(math.log(vg / vl)))
            if not math.isfinite(error) or error > 1e-7 or vg <= vl:
                reason = "equilibrium_residual_or_phase_order"
                break
            T, P = np.exp(u[n:]).tolist()
            points.append({"temperature": T, "pressure": P, "liquid": x.tolist(), "vapor": y.tolist(),
                           "residual": error})
            # Closer in, both phases are so alike that a residual of 1e-7 lets the temperature drift
            # by tenths of a kelvin, differently on every processor.
            if separation < 0.03:
                reason = "near_critical"
                break
            if P > 2e8 or T < 0.3 * min(th.constants.Tcs):
                reason = "trace_limit"
                break
            reason = "corrector_failed"
            basis = 1e-5 * np.eye(n + 2)
            jac = np.column_stack([(equilibrium(u + h)[0] - equilibrium(u - h)[0]) / 2e-5 for h in basis])
            tangent = np.linalg.svd(jac, full_matrices=True)[2][-1]
            if tangent @ direction < 0:
                tangent = -tangent
            axis = int(np.argmax(np.abs(tangent)))
            tangent /= abs(tangent[axis])
            step = min(0.10, 0.35 * separation)
            while step > 1e-5:
                guess = u + step * tangent
                try:
                    solved = root(lambda v: np.r_[equilibrium(v)[0], v[axis] - guess[axis]], guess,
                                  options={"maxfev": 60})
                    residual, _, _, vl, vg = equilibrium(solved.x)
                    if (np.max(np.abs(residual)) < 1e-7 and abs(solved.x[axis] - guess[axis]) < 1e-7
                            and np.max(np.abs(solved.x - guess)) < step and vg > vl
                            and max(np.max(np.abs(solved.x[:n])), abs(math.log(vg / vl))) > 1e-5):
                        break
                except (ValueError, ArithmeticError, AttributeError):
                    pass
                step *= 0.5
            if step <= 1e-5:
                break
            u, direction = solved.x, tangent
        else:
            reason = "point_limit"
    except (ValueError, ArithmeticError, AttributeError, RuntimeError, np.linalg.LinAlgError):
        pass
    return {"quality": q, "label": {0.0: "bubble", 1.0: "dew"}.get(q, "quality"),
            "points": points, "stop": {"reason": reason, "at": points[-1] if points else {"pressure": start}}}


def _locus(th, count):
    gas = th.flasher.gas
    cls, kwargs = gas.eos_class, gas.eos_kwargs
    c = th.constants
    # Seed volume from the pure EOS critical volumes, with the same EOS constants.
    pure = PR if th.package == "PR" else SRK
    ends = [(Tc, Pc, pure(Tc, Pc, omega, T=Tc, P=Pc).Vc)
            for Tc, Pc, omega in zip(c.Tcs, c.Pcs, c.omegas)]
    def critical(x, guess):
        z = np.array([x, 1 - x])
        scale = np.sqrt(z)

        def mu(moles, T, V):
            total = moles.sum()
            zs = (moles / total).tolist()
            volume = V / total
            eos = cls(**kwargs, zs=zs, T=T, V=volume, fugacities=False)
            if eos.P <= 0 or volume <= eos.b:
                raise ValueError("Invalid EOS pressure or volume")
            return np.log(eos.P * np.array(zs)) + eos.fugacity_coefficients(eos.P * volume / (R * T))

        def conditions(u):
            T, V = np.exp(u)
            # Scale mole perturbations so the ideal Hessian is the identity.
            h = min(1e-4, 0.02 * min(scale))
            offsets = h * np.diag(scale)
            matrix = np.column_stack([scale * (mu(z + d, T, V) - mu(z - d, T, V)) / (2 * h)
                                      for d in offsets])
            values, vectors = np.linalg.eigh((matrix + matrix.T) / 2)
            direction = scale * vectors[:, 0]
            # A fixed sign keeps the third derivative smooth for the corrector.
            if direction.sum() < 0:
                direction = -direction
            d = h * direction
            third = direction @ (mu(z + d, T, V) - 2 * mu(z, T, V) + mu(z - d, T, V)) / h**2
            return np.array([values[0], third])

        mixed = np.log([z @ [end[j] for end in ends] for j in (0, 2)])
        for seed in (guess, mixed):
            if seed is None:
                continue
            try:
                solution = root(conditions, seed, options={"eps": 1e-7, "maxfev": 70})
                if np.max(np.abs(conditions(solution.x))) < 1e-5:
                    T, V = np.exp(solution.x)
                    P = cls(**kwargs, zs=z.tolist(), T=T, V=V, fugacities=False).P
                    if P > 0 and all(math.isfinite(v) for v in (T, V, P)):
                        return T, P, V
            except (ValueError, ArithmeticError, AttributeError, RuntimeError, np.linalg.LinAlgError):
                pass
        return None

    states = [ends[1]] + [None] * (count - 2) + [ends[0]]
    for indices, step in ((range(1, count - 1), 1), (range(count - 2, 0, -1), -1)):
        for i in indices:
            if states[i] is None:
                previous = states[i - step]
                guess = np.log([previous[0], previous[2]]) if previous is not None else None
                states[i] = critical(i / (count - 1), guess)

    branches, points = [], []
    for i, state in enumerate(states):
        x = i / (count - 1)
        if state is None:
            if points:
                branches.append({"points": points, "stop": {"reason": "critical_root_failed",
                                                             "at": points[-1], "next_fraction": x}})
            points = []
            continue
        T, P, _ = state
        point = {"mole_fraction": x, "temperature": float(T), "pressure": float(P)}
        if points and max(abs(math.log(a / b)) for a, b in zip(state, states[i - 1])) > 0.25:
            branches.append({"points": points, "stop": {"reason": "critical_root_jump",
                                                         "at": points[-1], "next_fraction": x}})
            points = []
        points.append(point)
    branches.append({"points": points, "stop": {"reason": "pure_endpoint", "at": points[-1]}})
    return branches


def envelope_lines(doc, request=None):
    """Return residual-checked quality curves and optionally a binary critical locus."""
    try:
        request = doc if request is None else request
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "Envelope",
                   "components": doc["components"], "thermo": doc.get("thermo", {"package": "PR"}),
                   "units": [], "streams": []})
        if fs.thermo.package not in ("PR", "SRK"):
            raise DiagramError("envelope_needs_eos")
        fractions = request.get("mole_fractions", {})
        ids = [c.id for c in fs.components]
        unknown = fractions.keys() - ids
        if unknown:
            raise DiagramError("unknown_component", components=sorted(unknown))
        if any(type(v) not in (float, int) or not math.isfinite(v) or v < 0 for v in fractions.values()):
            raise DiagramError("out_of_range", target="envelope", spec="mole_fractions", min=0, max=None)
        ids = [cid for cid in ids if fractions.get(cid, 0) > 0] if fractions else ids
        if len(ids) < 2:
            raise DiagramError("envelope_needs_mixture")
        qs = request.get("qualities", [0, 0.5, 1] if fractions else [])
        if not isinstance(qs, list) or len(qs) > 21 or any(type(q) not in (int, float) or not 0 <= q <= 1 for q in qs):
            raise DiagramError("out_of_range", target="envelope", spec="qualities", min=0, max=1)
        start = _number({"start_pressure": request.get("start_pressure", 1e5)}, "start_pressure")
        locus = request.get("critical_locus", False)
        count = request.get("locus_points", 41)
        if locus and (len(ids) != 2 or type(count) is not int or not 5 <= count <= 201):
            raise DiagramError("invalid_option", target="envelope", option="binary critical_locus or locus_points")
        if (qs and not fractions) or (not qs and not locus):
            raise DiagramError("missing_spec", target="envelope", spec="quality composition or critical_locus")
        th = _Thermo(_subset(fs, ids)).one_liquid()
        z = np.array([fractions[cid] for cid in ids]) / math.fsum(fractions.values()) if fractions else None
        lines = [_quality(th, z, float(q), start) for q in dict.fromkeys(qs)]
        branches = _locus(th, count) if locus else []
        issues = [asdict(issue) for issue in th.issues]
        if any(line["stop"]["reason"] != "near_critical" for line in lines):
            issues.append({"severity": "warning", "code": "envelope_incomplete", "message_key": "issues.envelope_incomplete"})
        if len(branches) > 1:
            issues.append({"severity": "warning", "code": "diagram_gaps", "message_key": "issues.diagram_gaps"})
        ok = bool(branches or any(line["points"] for line in lines))
        if not ok:
            issues.append({"severity": "error", "code": "diagram_no_equilibrium",
                           "message_key": "issues.diagram_no_equilibrium"})
        answer = {"ok": ok, "components": ids, "lines": lines, "critical_locus": branches, "issues": issues}
        json.dumps(answer, allow_nan=False)
        return answer
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except Exception as exc:
        code, params = "calculation_failed", {"target": "envelope", "detail": str(exc)}
    return {"ok": False, "issues": [{"severity": "error", "code": code,
                                     "message_key": f"issues.{code}", "params": params}]}
