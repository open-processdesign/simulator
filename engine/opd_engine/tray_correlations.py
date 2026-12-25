"""Published tray equations and typical tray dimensions (T305).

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
Flooding, entrainment and weeping (T389 to T391, D413):
- Kister and Haas (1990): Souders-Brown coefficient on the net area at entrainment flooding, m/s,
  0.0277 (d_h² σ/ρ_L)^0.125 (ρ_G/ρ_L)^0.1 (S/h_ct)^0.5 with d_h, S and h_ct in mm, σ in mN/m;
- Stupin and Kister (2002): the system limit, which no tray or packing can pass, whatever its make;
- Ogboja and Kuye (1990): the entrainment chart of Fair, moles entrained per mole of gross downflow;
- Souza et al. (2025): the same equation with constants fitted again to points of the chart, 30 to 90 %
  of flooding only; the authors find a mean error of up to 36 % for the constants of 1990 and below 3 % for theirs;
- Bennett, as in the book of Benitez: entrainment in kg per kg of vapour, from the froth height;
- Froude number of the holes, and the stability factor of Summers et al. (2010), which also holds
  for fixed and moving valves.
Typical dimensions are from Shukla and Hicks (1984), US EPA, p. 2-8.
"""

from copy import deepcopy
from math import exp, isfinite, log, sqrt, tanh

_G = 9.80665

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
_UJILE = {
    "publisher": "Chemical and Process Engineering Research (IISTE)", "year": 2014, "licence": None,
    "title": "Evaluating Sieve Tray Flooding in a Distillation Column Using Kister and Haas; and Fair's Correlations",
    "url": "https://iiste.org/Journals/index.php/CPER/article/view/14726",
    "attribution": "Awajiogak A. Ujile and John T. Iminabo",
}
_STUPIN = {
    "publisher": "Distillation and Absorption 2002", "year": 2002, "licence": None,
    "title": "System Limit: The Ultimate Capacity of Fractionators",
    "url": "https://skoge.folk.ntnu.no/prost/proceedings/distillation02/dokument/22-7.pdf",
    "attribution": "W. J. Stupin and H. Z. Kister",
}
_UERJ = {
    "publisher": "Universidade do Estado do Rio de Janeiro", "year": 2022, "licence": None,
    "title": "Doctoral thesis on the optimal design of distillation trays",
    "url": "https://www.bdtd.uerj.br:8443/bitstream/1/22087/6/Tese%20-%20Aline%20Rayboltt%20da%20Cruz%20Souza%20-%202022%20-%20Completa.pdf",
    "attribution": "Aline Rayboltt da Cruz Souza",
}
_SOUZA = {
    "publisher": "Industrial & Engineering Chemistry Research (copy of the University of Oklahoma)", "year": 2025, "licence": None,
    "title": "Improved Correlations for Threshold Flooding and Entrainment in Sieve Trays in Distillation/Absorption Columns",
    "url": "https://www.ou.edu/class/che-design/pub-papers/Improved%20Correlations%20for%20Threshold%20Flooding%20and%20Entrainment%20in%20Sieve%20Trays%20in%20Distillation-Absorption%20Columns(Souza%20et%20al)-25.pdf",
    "attribution": "A. R. C. Souza, M. J. Bagajewicz and A. L. H. Costa",
}
_BENITEZ = {
    "publisher": "FOSSEE, IIT Bombay", "year": None, "licence": None,
    "title": "Textbook companion to J. Benitez, Principles and Modern Applications of Mass Transfer Operations",
    "url": "https://github.com/FOSSEE/all-scilab-tbc-books-ipynb",
    "attribution": "FOSSEE",
}
_SUMMERS = {
    "publisher": "Distillation and Absorption 2010", "year": 2010, "licence": None,
    "title": "Tray stability at low vapor load",
    "url": "https://skoge.folk.ntnu.no/prost/proceedings/distillation10/DA2010%20Conference%20Proceedings/7.%20Equipment%20Design%20&%20Operation/OR47%20Summers%20Tray%20Stability%20at%20Low%20Vapor%20Load.pdf",
    "attribution": "D. R. Summers, L. Spiegel and E. Kolesnikov",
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
    "noll_2023_backup": (
        "downcomer_backup", "m", "Noll et al. (2023), eq. A8, citing Kister et al. (2019)",
        _NOLL, "Appendix B.3, eq. A8",
        ("feeding_tray_drop_head", "receiving_clear_head", "crest_head", "apron_loss_head", "gradient_head"),
    ),
    "kister_haas_1990": (
        "flooding_coefficient", "m/s", "Kister and Haas, Chem. Eng. Prog. 86(9) (1990), 63",
        _UJILE, "eq. 5, results for the top tray",
        ("hole_diameter", "surface_tension", "liquid_density", "gas_density", "tray_spacing", "clear_liquid_height"),
    ),
    "stupin_kister_2002": (
        "system_limit_coefficient", "m/s", "Stupin and Kister, Distillation and Absorption 2002, paper 22-7",
        _STUPIN, "eq. 18, SI form", ("surface_tension", "liquid_density", "gas_density", "liquid_load"),
    ),
    "ogboja_kuye_1990": (
        "fractional_entrainment", "1", "Ogboja and Kuye (1990), fit of the chart of Fair (1961)",
        _UERJ, "entrainment constraint of the sieve tray model", ("flow_parameter", "flooding_fraction"),
    ),
    "souza_2025": (
        "fractional_entrainment", "1", "Souza et al. (2025), new fit of the chart of Fair (1961)",
        _SOUZA, "eq. 14, table 27", ("flow_parameter", "flooding_fraction"),
    ),
    "bennett_entrainment": (
        "entrainment", "1", "Bennett entrainment equation, as Benitez uses it",
        _BENITEZ, "chapter 4, example 4.8",
        ("clear_liquid_height", "hole_diameter", "hole_velocity", "hole_area_fraction", "liquid_density", "gas_density", "tray_spacing"),
    ),
    "hole_froude": (
        "froude_number", "1", "Weeping limit of sieve trays, Fr = [ρ_G v_h²/(ρ_L g h_L)]^0.5",
        _BENITEZ, "chapter 4, weeping", ("hole_velocity", "clear_liquid_height", "liquid_density", "gas_density"),
    ),
    "summers_2010": (
        "stability_factor", "1", "Summers, Spiegel and Kolesnikov, Distillation and Absorption 2010, paper OR47",
        _SUMMERS, "eq. 4, figs. 2 to 6", ("dry_drop_head", "clear_liquid_height"),
    ),
}
_TYPES = {"stupin_kister_2002": "any", "summers_2010": "sieve_or_valve"}
# Constants θ1 to θ8 of the entrainment chart: Ogboja and Kuye; Souza et al. up to and above a flow parameter of 0.15, and below half of flooding.
_CHART = (-7.9196, 1.0891, 0.0705, 2.1916, 0.046, -0.605, 1.2669, -0.9563)
_CHART_LOW = (-7.395, 0.324, -0.222, 2.516, 0.146, -0.430, 0.234, -0.153)
_CHART_HIGH = (-7.743, 0.270, -0.170, 3.001, 0.927, -3.806, 4.706, -2.217)
_CHART_SLOW = (-7.903, 1.135, 0.073, 2.066, -0.647, 4.309, -10.301, 8.308)
_CHART_RANGE = (0.3, 0.9)  # share of flooding covered by the chart
_DIVIDE_BY_CLEAR = {"kister_haas_1990", "bennett_entrainment", "hole_froude", "summers_2010"}
_POSITIVE = {"weir_length", "liquid_density", "gas_density", "hole_diameter", "hole_area_fraction", "froth_liquid_fraction",
             "tray_spacing", "flow_parameter", "flooding_fraction"}
_RECORDS = [_RECORD] + [
    {"id": key, "tray_type": _TYPES.get(key, "sieve"), "quantity": quantity, "unit": unit,
     "original": original, "source": {**source, "locator": locator}, "inputs": list(inputs),
     "validity_basis": "Calibration range unverified for empirical inputs."}
    for key, (quantity, unit, original, source, locator, inputs) in _EXTRA.items()
]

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
            number == 0 and (field in _POSITIVE or field == "clear_liquid_height" and key in _DIVIDE_BY_CLEAR)
        ):
            return _invalid(field)
        values[field] = number
    issues = []
    try:
        if key != "bennett_1983":
            if values.get("gas_density", 0) >= values.get("liquid_density", float("inf")):
                return _invalid("gas_density")
            if values.get("flooding_fraction", 0) > 1 or key == "souza_2025" and not _CHART_RANGE[0] <= values["flooding_fraction"] <= _CHART_RANGE[1]:
                return _invalid("flooding_fraction")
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
    if key == "kister_haas_1990":
        return (0.0277 * ((x["hole_diameter"] * 1e3) ** 2 * x["surface_tension"] * 1e3 / x["liquid_density"]) ** 0.125
                * (x["gas_density"] / x["liquid_density"]) ** 0.1 * sqrt(x["tray_spacing"] / x["clear_liquid_height"]))
    if key == "stupin_kister_2002":
        difference = x["liquid_density"] - x["gas_density"]
        gas_share = 1 - 1 / (1 + 1.4 * sqrt(difference / x["gas_density"]))
        dry = 0.445 * gas_share * (x["surface_tension"] * 1e3 / difference) ** 0.25
        return max(min(dry - 1.4 * x["liquid_load"], 0.8 * dry), 0.0)
    if key in ("ogboja_kuye_1990", "souza_2025"):
        f, line = x["flooding_fraction"], log(x["flow_parameter"])
        c = _CHART
        if key == "souza_2025":
            c = _CHART_SLOW if f < 0.5 else _CHART_LOW if x["flow_parameter"] <= 0.15 else _CHART_HIGH
        return exp(c[0] + c[1] * f - (c[2] + c[3] * f) * line + (c[4] + c[5] * f + c[6] * f**2 + c[7] * f**3) * line**2)
    if key == "bennett_entrainment":
        fraction, clear = x["hole_area_fraction"], x["clear_liquid_height"]
        if fraction > 1:
            raise ValueError
        load = x["hole_velocity"] * fraction * sqrt(x["gas_density"] / (x["liquid_density"] - x["gas_density"]))
        liquid, ratio = exp(-12.55 * load**0.91), clear / x["hole_diameter"]
        froth = clear / liquid + 7.79 * (1 + 6.9 * ratio**-1.85) * load**2 / (liquid * _G * fraction)
        power = 0.5 * (1 - tanh(1.3 * log(ratio) - 0.15))
        return 0.00335 * (froth / x["tray_spacing"]) ** 1.1 * sqrt(x["liquid_density"] / x["gas_density"]) * (clear / froth) ** power
    if key == "hole_froude":
        return x["hole_velocity"] * sqrt(x["gas_density"] / (x["liquid_density"] * _G * x["clear_liquid_height"]))
    if key == "summers_2010":
        return sqrt(x["dry_drop_head"] / x["clear_liquid_height"])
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
