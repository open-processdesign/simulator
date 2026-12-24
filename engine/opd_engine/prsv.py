"""PRSV checks (T189), in K, Pa and m³/mol.

Stryjek and Vera, Can. J. Chem. Eng. 64 (1986) 323–333:
alpha = [1 + kappa(1 - sqrt(Tr))]^2 with kappa equal to the cubic
polynomial kappa0(omega) plus kappa1(1 + sqrt(Tr))(0.7 - Tr).
Use thermo's convention retaining kappa1 above Tr = 0.7 and quadratic
attraction mixing with symmetric k_ij for both PR and PRSV.

Put options beside "components" and optional "thermo", or under "prsv".
"compounds" maps every component ID to a spec with required "kappa1",
optional "temperatures" (list), "reference" (list of temperature/pressure
dicts), and "fit" (bool). Each reference also requests a saturation check.
"mixture" optionally supplies "mole_fractions" by ID and "temperatures".
"kijs" optionally overrides the PR engine matrix in component order.
Fits are local, unweighted least squares on log pressures, with linearized
standard error sqrt(SSE / ((n - 1) J^T J)). Only VLE is considered.
"""

from dataclasses import asdict
import json
import math

from scipy.optimize import least_squares
from thermo import CEOSGas, CEOSLiquid, FlashVL, PR, PRMIX, PRSV
from thermo.eos_mix import PRSVMIX

from .adapters.reference import _Thermo
from .diagrams import DiagramError, _in_range
from .models import load


def _value(value, target, spec, low=None, high=None):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (low is not None and value <= low)
            or (high is not None and value >= high)):
        raise DiagramError("out_of_range", target=target, spec=spec, min=low, max=high)
    return float(value)


def _saturation(eos, T, reference):
    P = eos.Psat(T, polish=True)
    state = eos.to_TP(T, P)
    residual = abs(math.log(state.phi_l) - math.log(state.phi_g))
    if residual > 1e-6 or not 0 < state.V_l < state.V_g:
        raise ValueError(f"Unverified saturation at {T:g} K")
    return {"pressure": P, "liquid_volume": state.V_l, "vapor_volume": state.V_g,
            "residual": residual, "relative_deviation": P / reference - 1 if reference is not None else None}


def _compound(spec, cid, data, correlation):
    Tc, Pc, omega = data
    if "kappa1" not in spec:
        raise DiagramError("missing_spec", target=cid, spec="kappa1")
    kappa = _value(spec["kappa1"], cid, "kappa1")
    temperatures = [_value(T, cid, "saturation temperature", 0, Tc)
                    for T in spec.get("temperatures", [])]
    entered = {}
    for row in spec.get("reference", []):
        T = _value(row["temperature"], cid, "reference temperature", 0, Tc)
        if T in entered:
            raise DiagramError("invalid_option", target=cid, option="duplicate reference temperature")
        entered[T] = _value(row["pressure"], cid, "reference pressure", 0, Pc)

    def model(k):
        return PRSV(Tc, Pc, omega, T=0.7 * Tc, P=Pc, kappa1=float(k))

    fit = None
    if type(spec.get("fit", False)) is not bool:
        raise DiagramError("invalid_option", target=cid, option="fit")
    if spec.get("fit"):
        if len(entered) < 2:
            raise DiagramError("missing_spec", target=cid, spec="two or more reference pressures")

        def residual(coefficients):
            eos = model(coefficients[0])
            return [math.log(eos.Psat(T, polish=True)) - math.log(P) for T, P in entered.items()]

        result = least_squares(residual, [kappa], gtol=1e-12)
        sensitivity = float((result.jac ** 2).sum())
        if not result.success or sensitivity <= 1e-16:
            raise DiagramError("calculation_failed", target=cid, detail="Unidentifiable or unconverged kappa1 fit")
        kappa = float(result.x[0])
        fit = {"standard_error": math.sqrt(float(result.fun @ result.fun) / ((len(entered) - 1) * sensitivity)),
               "observations": len(entered)}

    prsv_eos = model(kappa)
    pr = PR(Tc, Pc, omega, T=0.7 * Tc, P=Pc)
    rows = []
    for T in dict.fromkeys([*temperatures, *entered]):
        reference = entered.get(T)
        source = "entered"
        if reference is None:
            reference = correlation.T_dependent_property(T) if _in_range(correlation, T) else None
            source = "engine" if reference is not None and math.isfinite(reference) and reference > 0 else "missing"
        reference = None if source == "missing" else float(reference)
        rows.append({"temperature": T, "reference_pressure": reference, "reference_source": source,
                     "prsv": _saturation(prsv_eos, T, reference), "pr": _saturation(pr, T, reference)})
    return {"kappa1": kappa, "fit": fit, "saturation": rows}


def _mixture(spec, th, kijs, kappa):
    fractions = spec["mole_fractions"]
    unknown = fractions.keys() - th.ids
    if unknown:
        raise DiagramError("unknown_component", components=sorted(unknown))
    zs = [_value(fractions.get(cid, 0), cid, "mole fraction") for cid in th.ids]
    if min(zs) < 0 or sum(z > 0 for z in zs) < 2:
        raise DiagramError("invalid_option", target="mixture", option="mole_fractions")
    total = math.fsum(zs)
    active = [i for i, z in enumerate(zs) if z > 0]
    zs = [zs[i] / total for i in active]
    constants, props = th.constants.subset(active), th.props.subset(active)
    kwargs = dict(Tcs=constants.Tcs, Pcs=constants.Pcs, omegas=constants.omegas,
                  kijs=[[kijs[i][j] for j in active] for i in active])
    rows = [{"temperature": _value(T, "mixture", "temperature", 0)} for T in spec["temperatures"]]
    for name, eos in (("prsv", PRSVMIX), ("pr", PRMIX)):
        options = dict(kwargs, kappa1s=[kappa[i] for i in active]) if name == "prsv" else kwargs
        flash = FlashVL(constants, props, CEOSGas(eos, options, HeatCapacityGases=props.HeatCapacityGases),
                        CEOSLiquid(eos, options, HeatCapacityGases=props.HeatCapacityGases))
        for row in rows:
            row[name] = {}
            for label, vf in (("bubble", 0), ("dew", 1)):
                state = flash.flash(T=row["temperature"], VF=vf, zs=zs)
                liquid, gas = state.liquid0, state.gas
                residual = max(abs(math.log(a) - math.log(b))
                               for a, b in zip(liquid.fugacities(), gas.fugacities()))
                if residual > 1e-6 or liquid.V() >= gas.V():
                    raise ValueError(f"No verified {name} {label} equilibrium at {state.T:g} K")
                row[name][label] = {"pressure": float(state.P), "residual": residual}
    return rows


def prsv(doc):
    """Check PRSV and PR saturation and optionally fit kappa1."""
    try:
        request = doc.get("prsv", doc)
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "PRSV",
                   "components": doc["components"], "thermo": dict(doc.get("thermo", {}), package="PR"),
                   "units": [], "streams": []})
        th = _Thermo(fs)
        specs = request["compounds"]
        if set(specs) != set(th.ids) or not th.ids:
            raise DiagramError("invalid_option", target="prsv", option="compounds")
        c = th.constants
        compounds = {cid: _compound(specs[cid], cid, data, correlation)
                     for cid, data, correlation in zip(th.ids, zip(c.Tcs, c.Pcs, c.omegas), th.props.VaporPressures)}
        mixture = []
        if "mixture" in request:
            kijs = request.get("kijs", th.flasher.gas.eos_kwargs["kijs"])
            n = len(th.ids)
            if len(kijs) != n or any(len(row) != n for row in kijs):
                raise DiagramError("invalid_option", target="prsv", option="kijs")
            kijs = [[_value(k, "prsv", "kijs") for k in row] for row in kijs]
            if any(kijs[i][i] != 0 or any(kijs[i][j] != kijs[j][i] for j in range(i)) for i in range(n)):
                raise DiagramError("invalid_option", target="prsv", option="kijs")
            mixture = _mixture(request["mixture"], th, kijs, [compounds[cid]["kappa1"] for cid in th.ids])
        answer = {"ok": True, "compounds": compounds, "mixture": mixture,
                  "issues": [asdict(issue) for issue in th.issues]}
        json.dumps(answer, allow_nan=False)
        return answer
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except Exception as exc:
        code, params = "calculation_failed", {"target": "prsv", "detail": str(exc)}
    return {"ok": False, "issues": [{"severity": "error", "code": code,
                                     "message_key": f"issues.{code}", "params": params}]}
