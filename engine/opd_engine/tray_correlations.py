"""Published sieve-tray equations and typical tray dimensions (T305).

Bennett, Agrawal and Cook (1983) gives the clear liquid height in m, in the SI form printed by Almoslh et al. (2021), eqs. 5–7. Q_L/W is
liquid volume flow per weir length (m²/s), u_b is gas velocity over the bubbling
area (m/s), and rho_L and rho_G are liquid and gas densities (kg/m³). h_W is
outlet weir height (m), alpha is effective liquid fraction and C is the
empirical crest coefficient with units consistent with eq. 5. The original calibration envelope was not verified.

Garcia-Fair uses hole velocity (m/s), gas density (kg/m³), hole area fraction,
tray thickness and hole diameter (m). Its dry orifice loss is in Pa.
The capillary head relation is returned in Pa using surface tension (N/m)
and hole diameter (m), for a circular sieve opening.
Effective froth height divides clear liquid height (m) by mean liquid fraction
in the liquid-continuous region. Downcomer backup adds equivalent clear-liquid
heads (m) for the feeding tray drop, receiving pool, crest, apron and gradient.
Lockett-Banik weeping returns volume flow per hole area (m/s). The published
fit uses hole velocity in ft/s, clear height in inches, and US gal/min/ft²
for the resulting flux. The API uses m/s, m, kg/m³, and Pa. At the patch
point use the upper-Froude branch. Beyond 11 bar or below 3 mm holes the
value comes with a warning.
Typical dimensions are from Shukla and Hicks (1984), US EPA, p. 2-8.
"""

from copy import deepcopy
from math import exp, isfinite, sqrt

_RECORD = {
    "id": "bennett_1983",
    "tray_type": "sieve",
    "quantity": "clear_liquid_height",
    "unit": "m",
    "source": {
        "publisher": "MDPI",
        "title": "Experimental Study of the Influence of Gas Flow Rate on Hydrodynamic Characteristics of Sieve Trays and Their Effect on CO2 Absorption",
        "year": 2021,
        "url": "https://www.mdpi.com/2076-3417/11/22/10708",
        "licence": "CC BY 4.0",
        "attribution": "Adel Almoslh, Falah Alobaid, Christian Heinze and Bernd Epple",
        "locator": "Abstract, §2.1, §3.2.2 eqs. 5–7",
    },
    "original": "Bennett, Agrawal and Cook, AIChE Journal 29 (1983), 434–442, "
                "https://doi.org/10.1002/aic.690290313",
    "validity_basis": "The calibration range of the original paper was not verified.",
    "geometry": {
        "column_diameter": 0.152,
        "tray_diameter": 0.150,
        "hole_area_fraction": 0.071,
        "hole_diameter": 0.002,
        "hole_pitch": 0.006,
        "weir_height": 0.015,
        "tray_spacing": 0.240,
    },
}
_WATERLOO = {
    "publisher": "University of Waterloo",
    "title": "360° Interactive 3D VR Distillation Laboratory",
    "year": None, "licence": None,
    "url": "https://chemengvirtual.uwaterloo.ca/distillation-lab/components/distillation-column.html",
    "attribution": "University of Waterloo",
}
_NOLL = {
    "publisher": "MDPI", "year": 2023, "licence": "CC BY 4.0",
    "title": "Extension of the Equilibrium Stage Model to Include Rigorous Liquid Holdup Calculations for Reactive Distillation",
    "url": "https://www.mdpi.com/2227-9717/11/4/1131",
    "attribution": "Lionel Noll, Louis van der Ham, Stijn Oudenhoven, Antoon ten Kate, Gerrald Bargeman and Sascha Kersten",
}
_EXTRA = {
    "garcia_fair_2002": (
        "dry_pressure_drop", "Pa", "Garcia and Fair (2002), Distillation Sieve Trays without Downcomers, eq. 6, https://doi.org/10.1021/ie010326w",
        _WATERLOO, "§2.3, dry tray orifice equations",
        ("gas_density", "hole_velocity", "hole_area_fraction", "tray_thickness", "hole_diameter"),
    ),
    "capillary_head": (
        "surface_tension_pressure_drop", "Pa", "Circular orifice capillary pressure balance",
        _WATERLOO, "§2.3, surface tension head", ("surface_tension", "hole_diameter"),
    ),
    "bennett_1997_froth": (
        "effective_froth_height", "m", "Bennett, Watson and Wiescinski, AIChE J. 43 (1997), 1611–1626",
        _WATERLOO, "§2.3, liquid-continuous froth relation", ("clear_liquid_height", "froth_liquid_fraction"),
    ),
    "lockett_banik_1986": (
        "weeping_flux", "m/s",
        "Lockett and Banik, Weeping from Sieve Trays (1986), 25, 561–569; correction by Colwell and O'Bara (1989)",
        _NOLL, "Appendix B.2, eqs. A5–A7; US units per Perry's Chemical Engineers' Handbook, distillation tray section",
        ("hole_velocity", "clear_liquid_height", "gas_density", "liquid_density", "pressure", "hole_diameter"),
    ),
    "noll_2023_backup": (
        "downcomer_backup", "m", "Noll et al. (2023), eq. A8, citing Kister et al. (2019)",
        _NOLL, "Appendix B.3, eq. A8",
        ("feeding_tray_drop_head", "receiving_clear_head", "crest_head", "apron_loss_head", "gradient_head"),
    ),
}
_RECORDS = [_RECORD] + [
    {"id": key, "tray_type": "sieve", "quantity": quantity, "unit": unit,
     "original": original, "source": {**source, "locator": locator}, "inputs": list(inputs),
     "validity_basis": "Calibration range unverified for empirical inputs."}
    for key, (quantity, unit, original, source, locator, inputs) in _EXTRA.items()
]
_WEEP = next(row for row in _RECORDS if row["id"] == "lockett_banik_1986")
_WEEP["validity"] = {"pressure": [0, 1100000], "hole_diameter": [0.003, None]}

_GEOMETRY_SOURCE = {
    "publisher": "US EPA",
    "title": "Process Design Manual for Stripping of Organics",
    "year": 1984,
    "url": "https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=91004QKX.TXT",
    "licence": "Public-domain numerical facts (US EPA report)",
    "attribution": "Harish M. Shukla and R. Edwin Hicks",
    "locator": "p. 2-8",
}
_TYPICAL_GEOMETRY = (
    {"tray_type": "sieve", "quantity": "hole_diameter", "unit": "m",
     "range": [0.003175, 0.0127], "source": _GEOMETRY_SOURCE},
    {"tray_type": "bubble_cap", "quantity": "cap_diameter", "unit": "m",
     "range": [0.1016, 0.1778], "source": _GEOMETRY_SOURCE},
)


def _invalid(target, available=()):
    return {"ok": False, "issues": [{
        "severity": "error", "code": "invalid_option", "message_key": "issues.invalid_option", "target": None,
        "params": {"target": target, "option": target, "available": list(available)},
    }]}


def list_tray_correlations(request: dict) -> dict:
    """List by optional exact id, tray_type and quantity filters."""
    if not isinstance(request, dict):
        return _invalid("request")
    records = list(_RECORDS)
    for key, value in request.items():
        choices = sorted({row[key] for row in records}) if key in ("id", "tray_type", "quantity") else []
        if value not in choices:
            return _invalid(key if isinstance(key, str) else "filter", choices)
        records = [row for row in records if row[key] == value]
    return {"ok": True, "records": deepcopy(records), "issues": []}


def list_tray_geometry(request: dict) -> dict:
    """List typical stripping-tower dimensions by tray_type or quantity."""
    if not isinstance(request, dict):
        return _invalid("request")
    records = list(_TYPICAL_GEOMETRY)
    for key, value in request.items():
        choices = sorted({row[key] for row in records}) if key in ("tray_type", "quantity") else []
        if value not in choices:
            return _invalid(key if isinstance(key, str) else "filter", choices)
        records = [row for row in records if row[key] == value]
    return {"ok": True, "records": deepcopy(records), "issues": []}


def evaluate_tray_correlation(request: dict) -> dict:
    """Evaluate a catalogued equation using SI inputs."""
    if not isinstance(request, dict):
        return _invalid("request")
    selection = list_tray_correlations({"id": request.get("id")})
    if not selection["ok"]:
        return selection
    record = selection["records"][0]
    key = record["id"]
    fields = record.get("inputs", ("liquid_flow", "weir_length", "weir_height", "bubbling_velocity",
                                   "liquid_density", "gas_density"))
    values = {}
    for field in fields:
        value = request.get(field)
        try:
            number = float(value) if type(value) in (int, float) else -1.0
        except OverflowError:
            return _invalid(field)
        if not isfinite(number) or number < 0 or (
            number == 0 and field in ("weir_length", "liquid_density", "gas_density",
                                      "hole_diameter", "hole_area_fraction", "froth_liquid_fraction")
        ):
            return _invalid(field)
        values[field] = number
    issues = []
    for field, (low, high) in record.get("validity", {}).items():
        if values[field] < low or (high is not None and values[field] >= high):
            issues.append({"severity": "warning", "code": "out_of_range", "message_key": "issues.out_of_range", "target": None,
                           "params": {"target": key, "spec": field, "min": low, "max": high}})
    try:
        if key != "bennett_1983":
            value = _evaluate_extra(key, values)
            if not isfinite(value):
                return _invalid(record["quantity"])
            return {"ok": True, "record": record, "value": value, "issues": issues}
        if values["gas_density"] >= values["liquid_density"]:
            return _invalid("gas_density")
        load = values["liquid_flow"] / values["weir_length"]
        gas = values["gas_density"]
        velocity = values["bubbling_velocity"] * sqrt(gas / (values["liquid_density"] - gas))
        alpha = exp(-12.55 * velocity ** 0.91)
        weir_height = values["weir_height"]
        coefficient = 0.5 + 0.438 * exp(-137.8 * weir_height)
        height = alpha * (weir_height + coefficient * (load / alpha) ** 0.67)
    except (OverflowError, ZeroDivisionError, ValueError):
        return _invalid("clear_liquid_height")
    if not isfinite(height) or height < 0:
        return _invalid("clear_liquid_height")
    return {"ok": True, "record": record, "value": height, "issues": issues}


def _evaluate_extra(key, x):
    if key == "garcia_fair_2002":
        fraction = x["hole_area_fraction"]
        if fraction > 1:
            raise ValueError
        coefficient = 0.74 * fraction + exp(0.29 * x["tray_thickness"] / x["hole_diameter"] - 0.56)
        return 0.5 * x["gas_density"] * (x["hole_velocity"] / coefficient) ** 2
    if key == "capillary_head":
        return 4 * x["surface_tension"] / x["hole_diameter"]
    if key == "bennett_1997_froth":
        if x["froth_liquid_fraction"] > 1:
            raise ValueError
        return x["clear_liquid_height"] / x["froth_liquid_fraction"]
    if key == "lockett_banik_1986":
        gas = x["gas_density"]
        if not 0 < gas < x["liquid_density"]:
            raise ValueError
        velocity = x["hole_velocity"] / 0.3048
        height = x["clear_liquid_height"] / 0.0254
        froude = 0.373 * velocity ** 2 / height * gas / (x["liquid_density"] - gas)
        flux = 29.45 / sqrt(froude) - 44.18 if froude < 0.2 else 1.841 / froude ** 1.533
        return flux * 0.003785411784 / (60 * 0.3048 ** 2)
    return sum(x.values())


def compare_tray_correlations(request: dict) -> dict:
    """Compare the published fit with a baseline clear height supplied in m."""
    result = evaluate_tray_correlation(request)
    if not result["ok"]:
        return result
    baseline = request.get("baseline")
    try:
        if type(baseline) in (int, float) and isfinite(baseline) and baseline > 0:
            return {**result, "baseline": baseline, "difference": result["value"] - baseline}
    except OverflowError:
        pass
    return _invalid("baseline")
