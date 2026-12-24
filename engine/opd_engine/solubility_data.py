"""Binary solid solubility, IUPAC-NIST Solubility Database volume 59.

Scope narrowed to the common 298–313 K comparison interval for the three
regressions. Ethanol points are from Sunier (1930), J Phys Chem 34, 2582.
No polymorph correction, pressure correction or solvent mixtures.
"""
from math import exp, isfinite

_BASE = "https://srdata.nist.gov/solubility/sol_detail.aspx?sysID=59_"
# Solvent CAS, evaluation, inverse-temperature slope (K), intercept.
_FITS = {"110-54-3": (92, -3849.6, 10.789), "110-82-7": (104, -3916.1, 11.2291),
         "71-43-2": (119, -2301.9, 6.5066)}
_ETHANOL = ((288.9, .0292), (299., .0422), (308.4, .0595), (316.3, .0829), (320.2, .1))


def solubility_data(solute="91-20-3", solvent=None, temperature=None):
    """Return source-tagged saturated solute mole fractions, temperatures in K."""
    if temperature is not None and (isinstance(temperature, bool) or not isfinite(temperature)):
        raise ValueError("Expected a finite temperature in K")
    rows = []
    for cas in [*_FITS, "64-17-5"]:
        if solute != "91-20-3" or solvent is not None and solvent != cas:
            continue
        if cas in _FITS:
            source, slope, intercept = _FITS[cas]
            kind = "regression"
            limits = [298., 313.]
            if temperature is not None and not limits[0] <= temperature <= limits[1]:
                continue
            temps = [298., 303., 308., 313.] if temperature is None else [temperature]
            points = [(t, exp(intercept + slope/t)) for t in temps]
        else:
            source, kind = 199, "measured"
            limits = [_ETHANOL[0][0], _ETHANOL[-1][0]]
            points = [(t, x) for t, x in _ETHANOL if temperature is None or temperature == t]
        if points:
            rows.append({"solute": solute, "solvent": cas, "kind": kind, "range_K": limits,
                         "source": _BASE + str(source), "licence": "IUPAC-NIST numerical facts only, no open licence asserted",
                         "points": [{"temperature_K": t, "mole_fraction": x} for t,x in points]})
    return rows
