"""Look up EPA Hub and UK DESNZ emission factors by exact region and year.

Region is US, UK, or an eGRID subregion acronym. Activity, gas and boundary
are optional exact filters. EPA combustion uses its edition year and joules
of HHV fuel input. Grid results use joules of electricity and the data year.
US grid rates cover average generation. UK generation includes net imports,
with grid losses reported separately. There are no upstream factors.

Published mass units are scaled to kg and energy units to J (NIST SP 811,
Appendix B and footnotes: avoirdupois pound and International Table Btu).
The SI field is kg/J for the named gas, including CO2e for published UK
totals. Those totals use the assessment report cited in the source.

To calculate additional CO2e totals for EPA factors, omit the gas filter
and supply `gwp` with CO2, CH4 and N2O weights and `gwp_report` naming
the assessment report. Complete gas sets are weighted within each activity
and boundary. Published CO2e totals cannot be reweighted.
"""

import math

from .data.emission_factors import FACTORS, GASES

_MMBTU = 1e6 * 1055.05585262
_TO_SI = {
    "kg/mmBtu": 1 / _MMBTU,
    "g/mmBtu": 1e-3 / _MMBTU,
    "lb/MWh": 0.45359237 / 3.6e9,
    "kgCO2e/kWh": 1 / 3.6e6,
}
_FILTERS = (("region", str), ("year", int), ("activity", str), ("gas", str), ("boundary", str))


def _invalid(*options: str, choices: dict | None = None) -> dict:
    issues = [
        dict(severity="error", code="invalid_option", message_key="issues.invalid_option",
             target=None, params={"target": "emission_factors", "option": option})
        for option in options
    ]
    return dict(ok=False, factors=[], issues=issues, choices=choices or {})


def find_factors(request: dict) -> dict:
    """Return published records with `value_kg_per_j` and any requested CO2e totals."""
    if not isinstance(request, dict) or request.keys() - (dict(_FILTERS).keys() | {"gwp", "gwp_report"}):
        return _invalid("request")

    matches = FACTORS
    for field, kind in _FILTERS:
        if field not in request and field not in ("region", "year"):
            continue
        value = request.get(field)
        choices = {row[field] for row in matches}
        if type(value) is not kind or value not in choices:
            available = {field: sorted(choices)}
            if field == "region":
                years = sorted({row["year"] for row in matches})
                available["year"] = years
                year = request.get("year")
                if type(year) is int and year in years:
                    available["region"] = sorted({row["region"] for row in matches if row["year"] == year})
                if "year" not in request:
                    return _invalid("region", "year", choices=available)
            return _invalid(field, choices=available)
        matches = tuple(row for row in matches if row[field] == value)

    factors = [
        dict(row, source=dict(row["source"]), value_kg_per_j=row["value"] * _TO_SI[row["unit"]])
        for row in matches
    ]
    result = dict(ok=True, factors=factors, issues=[])
    if "gwp" not in request and "gwp_report" not in request:
        return result

    gwp, report = request.get("gwp"), request.get("gwp_report")
    if not isinstance(report, str) or not report.strip():
        return _invalid("gwp_report")
    if not isinstance(gwp, dict) or gwp.keys() != set(GASES) or any(
        type(value) not in (int, float) or not 0 <= value < math.inf
        for value in gwp.values()
    ):
        return _invalid("gwp")
    if "gas" in request or any(row["gas"] == "CO2e" for row in factors):
        return _invalid("gwp")

    totals = {}
    for row in factors:
        key = row["activity"], row["boundary"]
        try:
            weighted = row["value_kg_per_j"] * gwp[row["gas"]]
        except OverflowError:
            return _invalid("gwp")
        totals[key] = totals.get(key, 0.0) + weighted
    if not all(math.isfinite(value) for value in totals.values()):
        return _invalid("gwp")
    result["gwp_report"] = report
    result["co2e"] = [
        dict(region=request["region"], year=request["year"], activity=activity,
             boundary=boundary, gas="CO2e", value_kg_per_j=value)
        for (activity, boundary), value in totals.items()
    ]
    return result
