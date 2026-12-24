"""Exact service lookups, not material approvals. Alleima sulphuric acid table.

No interpolation, extrapolation, grade substitutions, design-life projections
or allowance sizing. General corrosion does not characterize local attack.
"""
import math

SOURCE = "https://www.alleima.com/en/technical-center/corrosion-tables/sulphuric-acid/"
# Mass fraction, deg C, grade-specific general corrosion class.
_POINTS = ((.05, 20), (.05, 60), (.05, 85), (.10, 20), (.10, 50), (.10, 60), (.10, 80))
_CLASSES = {"Alleima 2RK65": (0, 0, 1, 0, 0, 0, 1),
            "Sanicro 28": (0, 0, 0, 0, 0, 0, 0),
            "SAF 2304": (0, 0, 0, 0, 0, 0, 2)}
_BANDS = ("lt_0.1", "0.1_to_1", "gt_1")


def corrosion(**query):
    """Empty query lists records. Require all service fields for a match."""
    records = []
    for grade, classes in _CLASSES.items():
        for (fraction, c), code in zip(_POINTS, classes, strict=True):
            point = {"grade": grade, "solute": "H2SO4", "solvent": "H2O",
                     "aeration": "near_air_saturation", "mass_fraction": fraction,
                     "temperature_K": c + 273.15}
            if query and (query.keys() != point.keys() or any(
                    not (isinstance(query[k], (int, float)) and math.isclose(query[k], value, rel_tol=0, abs_tol=1e-12))
                    if isinstance(value, float) else query[k] != value for k, value in point.items())):
                continue
            records.append({**point, "class": code, "general_corrosion_mm_per_year": _BANDS[code]})
    return {"source": SOURCE, "licence": "Alleima, numerical observations only, no open licence stated",
            "basis": "laboratory_table", "scope": "general_corrosion_only", "records": records,
            "status": "catalog" if not query else "matched" if records else "no_data"}
