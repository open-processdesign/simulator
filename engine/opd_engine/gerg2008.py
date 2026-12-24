"""GERG-2008 homogeneous-fluid properties (Kunz and Wagner, 2012,
J. Chem. Eng. Data 57, 3032–3091, https://doi.org/10.1021/je300655b).

Coefficients and ideal-gas reference convention follow NIST AGA8's
GERG2008.cpp, under the NIST software notice (US public domain with
permission abroad): https://github.com/usnistgov/AGA8/blob/master/LICENSE.
The notice is retained alongside the coefficients.

Pass temperature in K, pressure in Pa or molar density in mol/m³, and
composition as mole fractions keyed by component id or CAS. Outputs are SI.
The normal range is 90–450 K and 0–35 MPa. The extended range is 60–700 K
and 0–70 MPa. Both entry points require positive pressure or density.
The density inversion brackets mechanically stable outer roots and compares
their Gibbs energies at fixed composition. Phase labels describe the density
branch. Pure-fluid coexistence can be flagged. Mixture phase stability and
phase splits require a separate flash and are not calculated here.
"""

import math

from .gerg2008_data import CRITICAL, DEPARTURE, DEPARTURE_PAIRS, IDEAL, PURE, REDUCING

_R = 8.314472
_IDEAL_R_RATIO = 8.31451 / _R
_T_REF = 298.15
_D_REF = 101325 / (_R * _T_REF)
_COMPONENTS = (
    ("methane", "74-82-8"), ("nitrogen", "7727-37-9"), ("carbon-dioxide", "124-38-9"),
    ("ethane", "74-84-0"), ("propane", "74-98-6"), ("isobutane", "75-28-5"),
    ("n-butane", "106-97-8"), ("isopentane", "78-78-4"), ("n-pentane", "109-66-0"),
    ("n-hexane", "110-54-3"), ("n-heptane", "142-82-5"), ("n-octane", "111-65-9"),
    ("n-nonane", "111-84-2"), ("n-decane", "124-18-5"), ("hydrogen", "1333-74-0"),
    ("oxygen", "7782-44-7"), ("carbon-monoxide", "630-08-0"), ("water", "7732-18-5"),
    ("hydrogen-sulfide", "7783-06-4"), ("helium", "7440-59-7"), ("argon", "7440-37-1"),
)
_INDEX = {key: i for i, aliases in enumerate(_COMPONENTS, 1) for key in aliases}
_INDEX.update({key[2:]: _INDEX[key] for key, _ in _COMPONENTS if key.startswith("n-")})
_CRITICAL = tuple((mass / 1000, density * 1000, temp) for mass, density, temp in CRITICAL)


def _issue(code, severity="error", **params):
    return {"code": code, "message_key": f"issues.{code}", "severity": severity,
            "target": {"kind": "thermo", "id": "gerg2008"},
            "params": {"target": "GERG-2008", **params}}


def _range(spec, minimum, maximum, severity="error"):
    return _issue("out_of_range", severity, spec=spec, min=minimum, max=maximum)


def _number(value):
    if type(value) in (float, int) and math.isfinite(value):
        return float(value)
    raise ValueError


def _composition(values):
    if not isinstance(values, dict) or not values:
        return None, _issue("invalid_option", option="composition")
    fractions = {}
    for key, value in values.items():
        index = _INDEX.get(key.lower().strip().replace("_", "-").replace(" ", "-")) if isinstance(key, str) else None
        if index is None:
            return None, _issue("invalid_option", option=key if isinstance(key, str) else "component")
        try:
            fraction = _number(value)
        except (ValueError, OverflowError):
            return None, _issue("invalid_option", option="mole fraction")
        if not 0 <= fraction <= 1:
            return None, _range("mole fraction", 0, 1)
        fractions[index] = fractions.get(index, 0.0) + fraction
    total = math.fsum(fractions.values())
    if abs(total - 1) > 1e-10:
        return None, _range("sum of mole fractions", 1, 1)
    return [(i, x / total) for i, x in sorted(fractions.items()) if x > 0], None


def _mixture(composition, temperature):
    mass = reducing_volume = reducing_temperature = 0.0
    pure, departure = [], []
    for offset, (i, x) in enumerate(composition):
        mi, di, ti = _CRITICAL[i - 1]
        mass += x * mi
        reducing_volume += x*x / di
        reducing_temperature += x*x * ti
        for j, y in composition[offset + 1:]:
            _, dj, tj = _CRITICAL[j - 1]
            bv, gv, bt, gt = REDUCING[i, j]
            weight = 2*x*y*(x + y)
            vij = ((di**(-1/3) + dj**(-1/3))/2)**3
            reducing_volume += weight * bv * gv * vij / (bv*bv*x + y)
            reducing_temperature += weight * bt * gt * math.sqrt(ti*tj) / (bt*bt*x + y)
            if (i, j) in DEPARTURE_PAIRS:
                model, factor = DEPARTURE_PAIRS[i, j]
                departure.extend((x*y*factor*n, d, t, eta, epsilon, beta, gamma)
                                 for n, d, t, eta, epsilon, beta, gamma in DEPARTURE[model])
        pure.extend((x*n, d, t, c) for n, d, t, c in PURE[i - 1])
    tau = reducing_temperature / temperature
    terms = [(n*tau**t, d, t, c, 0.0, 0.0) for n, d, t, c in pure]
    terms.extend((n*tau**t * math.exp(-eta*epsilon**2 + beta*gamma),
                  d, t, 0, -eta, 2*eta*epsilon-beta)
                 for n, d, t, eta, epsilon, beta, gamma in departure)
    return mass, reducing_volume, terms


def _residual(delta, terms, caloric=False):
    a = ad = add = addd = at = att = adt = 0.0
    for amplitude, d, t, c, quadratic, linear in terms:
        damp = delta**c if c else 0.0
        square, first = quadratic*delta**2, linear*delta
        term = amplitude * delta**d * math.exp(-damp + square + first)
        q = d - c*damp + 2*square + first
        r = -c*c*damp + 4*square + first
        a += term
        ad += term*q
        add += term*(q*(q-1) + r)
        if caloric:
            s = -c**3*damp + 8*square + first
            addd += term*(q*(q-1)*(q-2) + 3*(q-1)*r + s)
            at += term*t
            att += term*t*(t-1)
            adt += term*q*t
    return a, ad, add, addd, at, att, adt


def _ideal(temperature, density, composition):
    a = at = att = 0.0
    for i, x in composition:
        (n1, n2, n3, *coefficients), theta = IDEAL[i - 1]
        n1 = _IDEAL_R_RATIO * n1
        n2 = _IDEAL_R_RATIO * (n2 + _T_REF) - _T_REF
        n3 = _IDEAL_R_RATIO * (n3 - 1)
        ai = math.log(density) + math.log(x) - math.log(_D_REF) + n1 + n2/temperature - n3*math.log(temperature)
        ati = n3 + n2/temperature
        atti = -n3
        for j, (coefficient, characteristic) in enumerate(zip(coefficients, theta)):
            if characteristic == 0:
                continue
            n = _IDEAL_R_RATIO * coefficient
            z = characteristic / temperature
            if j % 2 == 0:
                sinh = math.sinh(z)
                ai += n * math.log(sinh)
                ati += n * z / math.tanh(z)
                atti -= n * (z / sinh)**2
            else:
                ai -= n * math.log(math.cosh(z))
                ati -= n * z * math.tanh(z)
                atti -= n * (z / math.cosh(z))**2
        a += x*ai
        at += x*ati
        att += x*atti
    return a, at, att


def _bisect(function, lo, hi):
    increasing = function(lo) <= 0
    for _ in range(100):
        mid = lo + (hi - lo)/2
        value = function(mid)
        if value == 0 or mid in (lo, hi):
            return mid
        if (value < 0) == increasing:
            lo = mid
        else:
            hi = mid
    return lo + (hi - lo)/2


def _density(temperature, pressure, volume, terms):
    target = pressure * volume / (_R * temperature)

    def isotherm(delta):
        a, ad, add, *_ = _residual(delta, terms)
        return delta*(1 + ad), 1 + 2*ad + add, a

    def slope(delta):
        return isotherm(delta)[1]

    def residual(delta):
        return isotherm(delta)[0] - target

    # Inspect the outer branches separately to avoid roots on loops deep
    # inside the two-phase region. Include the dilute ideal-gas scale.
    upper = 8.0
    grid = sorted({0.0, min(target, upper), *(upper*i/512 for i in range(1, 513))})
    negative = [i for i, delta in enumerate(grid) if slope(delta) <= 0]
    if negative:
        first, last = negative[0], negative[-1]
        branches = [(0.0, _bisect(slope, grid[first-1], grid[first]), "vapor")]
        if last < len(grid)-1:
            branches.append((_bisect(slope, grid[last], grid[last+1]), upper, "liquid"))
    else:
        branches = [(0.0, upper, "single_fluid")]
    roots = []
    for lo, hi, phase in branches:
        if residual(lo) <= 0 <= residual(hi):
            # Narrow the dilute bracket before bisection so its accuracy is relative.
            if lo == 0 and hi > 2*target and residual(2*target) >= 0:
                hi = 2*target
            delta = _bisect(residual, lo, hi)
            p, derivative, a = isotherm(delta)
            if delta > 0 and derivative > 0 and math.isclose(p, target, rel_tol=1e-8):
                if phase == "single_fluid" and delta < 1:
                    phase = "vapor_like"
                roots.append((math.log(delta) + a + target/delta, delta/volume, phase))
    roots.sort()
    if not roots:
        return None, "unresolved"
    if len(roots) == 2 and abs(roots[0][0] - roots[1][0]) <= 1e-8:
        return None, "coexistence_possible"
    return roots[0][1], roots[0][2]


def _properties(temperature, density, composition, mass, volume, terms):
    rt = _R * temperature
    a0, a0t, a0tt = _ideal(temperature, density, composition)
    a, ad, add, addd, at, att, adt = _residual(density*volume, terms, caloric=True)
    z = 1 + ad
    pressure = density*rt*z
    dp_drho = rt*(1 + 2*ad + add)
    dp_dt = density*_R*(z - adt)
    cv = -_R*(a0tt + att)
    if dp_drho <= 0 or cv <= 0:
        raise ValueError
    cp = cv + temperature*(dp_dt/density)**2 / dp_drho
    helmholtz = rt*(a0 + a)
    internal = rt*(a0t + at)
    sound_squared = cp/cv * dp_drho/mass
    return {
        "pressure": pressure, "z": z, "molar_density": density, "molar_mass": mass,
        "helmholtz_energy": helmholtz, "gibbs_energy": helmholtz + rt*z,
        "internal_energy": internal, "enthalpy": internal + rt*z,
        "entropy": _R*(a0t + at - a0 - a), "cv": cv, "cp": cp,
        "speed_of_sound": math.sqrt(sound_squared),
        "joule_thomson": (temperature/density * dp_dt/dp_drho - 1) / (cp*density),
        "dp_drho": dp_drho, "d2p_drho2": rt*(2*ad + 4*add + addd)/density,
        "dp_dt": dp_dt, "isentropic_exponent": sound_squared*mass*density/pressure,
    }


def properties(request: dict) -> dict:
    """Evaluate a homogeneous fluid from pressure or molar density.

    Provide exactly one of `pressure` and `molar_density`. A density
    specified directly describes an imposed homogeneous state.
    """
    if not isinstance(request, dict):
        return {"ok": False, "issues": [_issue("invalid_option", option="request")]}
    composition, issue = _composition(request.get("composition"))
    if issue:
        return {"ok": False, "issues": [issue]}
    specs = [key for key in ("pressure", "molar_density") if key in request]
    if len(specs) != 1:
        return {"ok": False, "issues": [_issue("invalid_option", option="pressure or molar_density")]}
    spec = specs[0]
    try:
        temperature = _number(request.get("temperature"))
        value = _number(request[spec])
    except (ValueError, OverflowError):
        return {"ok": False, "issues": [_issue("invalid_option", option=f"temperature or {spec}")]}
    if not 60 <= temperature <= 700:
        return {"ok": False, "issues": [_range("temperature", 60, 700)]}
    if value <= 0:
        return {"ok": False, "issues": [_range(spec, 0, 70e6 if spec == "pressure" else None)]}
    if spec == "pressure" and value > 70e6:
        return {"ok": False, "issues": [_range("pressure", 0, 70e6)]}
    phase = "imposed_homogeneous"
    phase_scope = {"two_phase_calculated": False,
                   "mixture_phase_stability_checked": False}
    try:
        mass, volume, terms = _mixture(composition, temperature)
        density = value
        if spec == "pressure":
            density, phase = _density(temperature, value, volume, terms)
        if density is None or density*volume > 8:
            raise ValueError
        result = _properties(temperature, density, composition, mass, volume, terms)
        if not all(math.isfinite(number) for number in result.values()):
            raise ValueError
    except (ValueError, OverflowError, ZeroDivisionError):
        return {"ok": False, "phase": phase, **phase_scope,
                "issues": [_issue("equilibrium_not_converged")]}
    pressure = value if spec == "pressure" else result["pressure"]
    if not 0 < pressure <= 70e6:
        return {"ok": False, "issues": [_range("pressure", 0, 70e6)]}
    issues = []
    if not 90 <= temperature <= 450:
        issues.append(_range("temperature", 90, 450, "warning"))
    if pressure > 35e6:
        issues.append(_range("pressure", 0, 35e6, "warning"))
    return {"ok": True, "issues": issues, "phase": phase, **phase_scope, **result}
