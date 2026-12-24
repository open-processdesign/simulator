"""Water-only electrolyte NRTL for completely dissociated salts.

Chen, Britt, Boston & Evans (1982), AIChE J. 28, 588–596, and Chen &
Evans (1986), AIChE J. 32, 444–454. Symmetric local cells (1986 Eqs.
7–10, 20, 33), specialized to zero salt–salt interaction energies.
Use absolute-charge-weighted amounts as in the single-salt equations
5.6–5.7 of https://repository.tudelft.nl/file/File_67636c28-f744-45a7-b045-7aee2ad6738a
and its PDH Eqs. 5.8–5.10 with closest approach 14.9. In the water cell
average pair Boltzmann weights and energy numerators by the product of
the positive and negative charge fractions, preserving local neutrality.
Ion cells exclude like charges and average over counterion charge
fractions. Subtract the first-order dilute local energy at the same
ion ratios (Eq. 5.7 for one salt). Differentiate the full extensive
energy including the mixing weights. Mixed salts are uncalibrated.

Request: substances [{formula, molality}], temperature in K, and tau
{salt formula: [water_to_pair, pair_to_water]}; alpha is 0.2. Every
present cation–anion pair needs tau at the requested temperature.
Defaults at 298.15 K only: Chen & Evans (1986), Table 1, p. 448, for
NaCl and KCl; own fits to Hamer & Wu (1972) for 15 more uni-univalent
electrolytes. A warning follows beyond the molality of the fit.
Water density and permittivity enter through the Pitzer adapter's
Debye–Hückel slope. Born transfer vanishes with water alone.
No chemical equilibrium or solids. Ionic coefficients use infinite
dilution in water: gamma_m = x_water * gamma_x, since x_i =
MW_WATER * x_water * m_i. Means are stoichiometric geometric means.
"""

from dataclasses import asdict
from math import exp, isfinite, log1p, sqrt

from .adapter import Severity
from .adapters.pitzer import MW_WATER, T0, WATER, charge, debye_huckel_slope
from .autodiff import Dual, log, sqrt as dual_sqrt
from .electrolytes import SUBSTANCES, _HIGH, _LOW, _amounts, _formula, _issue

#: tau at 298.15 K and the largest molality they were fitted to. NaCl and KCl: Chen & Evans. The other salts: `calc/electrolyte_fit.py` with the
#: osmotic and activity coefficients of Hamer & Wu (`data/hamer_wu.py`), from 0.1 mol/kg; rms error in ln gamma 0.002 to 0.06.
_DEFAULT = {
    "NaCl": (9.0234, -4.5916, 6.0), "KCl": (8.1354, -4.1341, 4.0),
    "HCl": (10.2584, -5.2645, 6.0), "HBr": (10.9214, -5.5587, 6.0), "HNO3": (8.4319, -4.4550, 6.0),
    "LiCl": (10.2208, -5.2134, 6.0), "LiBr": (10.6269, -5.4014, 6.0), "LiNO3": (9.0396, -4.7231, 6.0),
    "NaBr": (9.3102, -4.7604, 6.0), "NaI": (9.5765, -4.9213, 6.0), "NaNO3": (7.3052, -3.6233, 6.0), "NaOH": (9.5420, -4.8380, 6.0),
    "KF": (9.1574, -4.6444, 6.0), "KBr": (8.1136, -4.1507, 5.0), "KI": (7.7678, -4.0552, 4.0), "KNO3": (7.6551, -3.4707, 3.0), "KOH": (10.0450, -5.1184, 6.0),
}
_ALPHA = 0.2
_CLOSEST = 14.9


def ionic_strength(ions):
    return sum(m * charge(i)**2 for i, m in ions.items()) / 2


def _failure(code, **params):
    return {"ok": False, "issues": [asdict(_issue(code, Severity.ERROR, **params))]}


def _excess(water, ions, pairs, slope):
    total = water + sum(ions.values())
    ix = sum(n * charge(i)**2 for i, n in ions.items()) / (2 * total)
    pdh = -4 * slope * total * ix / _CLOSEST * log(1 + _CLOSEST * dual_sqrt(ix))
    positive = {i: n * charge(i) for i, n in ions.items() if charge(i) > 0}
    negative = {i: -n * charge(i) for i, n in ions.items() if charge(i) < 0}
    c_total, a_total = sum(positive.values()), sum(negative.values())
    neighbors = water_energy = ion_energy = 0.0
    for (c, a), (forward, reverse) in pairs.items():
        c_share, a_share = positive[c] / c_total, negative[a] / a_total
        weighted = c_share * a_share * (c_total + a_total) * exp(-_ALPHA * reverse)
        neighbors += weighted
        water_energy += weighted * reverse
        g_water = exp(-_ALPHA * forward)
        # Cell energies minus the linear dilution reference, factored.
        ion_energy -= positive[c] * a_share * forward * a_total / (water * g_water + a_total)
        ion_energy -= negative[a] * c_share * forward * c_total / (water * g_water + c_total)
    return pdh + ion_energy - water_energy * neighbors / (water + neighbors)


def electrolyte_nrtl(request: dict) -> dict:
    """Calculate salt mean coefficients, water activity and osmotic coefficient."""
    target = "electrolyte_nrtl"
    option = "temperature"
    try:
        temperature = float(request.get("temperature", T0))
        if not _LOW <= temperature <= _HIGH:
            return _failure("out_of_range", target=target, spec=option, min=_LOW, max=_HIGH)
        option = "substances"
        rows = request["substances"]
        if not isinstance(rows, list):
            raise ValueError
        salts, amounts = {}, []
        for row in rows:
            formula = row["formula"]
            stoich = SUBSTANCES.get(formula)
            if stoich is None or len(stoich) != 2:
                return _failure("unknown_substance", formula=str(formula))
            molality = float(row["molality"])
            if not isfinite(molality) or molality < 0:
                raise ValueError
            salts[formula] = stoich
            amounts.append((stoich, molality))
        ions = {i: n for i, n in _amounts(amounts).items() if n > 0}
        total = sum(ions.values())
        option = "tau"
        supplied = request.get("tau", {})
        if not isinstance(supplied, dict):
            raise ValueError
        pairs, limits = {}, []
        for c in (i for i in ions if charge(i) > 0):
            for a in (i for i in ions if charge(i) < 0):
                formula = _formula(c, a)
                option = f"tau.{formula}"
                default = _DEFAULT.get(formula) if temperature == T0 else None
                raw = supplied.get(formula, default and default[:2])
                if formula not in supplied and default:
                    limits.append(default[2])
                if not isinstance(raw, (list, tuple)):
                    raise ValueError
                forward, reverse = map(float, raw)
                if not all(map(isfinite, (forward, reverse))):
                    raise ValueError
                pairs[c, a] = forward, reverse
        option = "composition"
        ln_xw = -log1p(total * MW_WATER)
        ln_aw, ln_gamma = ln_xw, {}
        if total:
            dual_ions = {i: Dual(n, {k: 1.0}) for k, (i, n) in enumerate(ions.items(), 1)}
            energy = _excess(Dual(WATER, {0: 1.0}), dual_ions, pairs,
                             debye_huckel_slope(temperature) / sqrt(MW_WATER))
            if not all(map(isfinite, energy.grad.values())):
                raise ValueError
            ln_gamma = {i: energy.grad[k] for k, i in enumerate(ions, 1)}
            ln_aw += energy.grad[0]
        means = {}
        for formula, stoich in salts.items():
            if total and not stoich.keys() <= ions.keys():
                continue
            ln_mean = sum(v * ln_gamma.get(i, 0.0) for i, v in stoich.items()) / sum(stoich.values())
            means[formula] = {"mole_fraction": exp(ln_mean), "molality": exp(ln_mean + ln_xw)}
        phi = -ln_aw / (MW_WATER * total) if total else 1.0
        if not all(map(isfinite, (total, ln_aw, phi))):
            raise ValueError
        issues = []
        if limits and ionic_strength(ions) > min(limits):
            issues.append(asdict(_issue("nrtl_range", Severity.WARNING, value=min(limits))))
        return {"ok": True, "issues": issues, "ion_molalities": ions, "mean_activity_coefficients": means,
                "osmotic_coefficient": phi, "water_activity": exp(ln_aw), "log_water_activity": ln_aw}
    except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError):
        return _failure("invalid_option", target=target, option=option)
