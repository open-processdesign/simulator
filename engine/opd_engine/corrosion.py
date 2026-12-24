"""General corrosion of three steels in sulphuric acid: laboratory table of Alleima (T266, T1032).

Records of single services, not material approvals. No interpolation, extrapolation, substitution of grades,
design life or corrosion allowance; the classes say nothing about pitting, crevice or stress corrosion.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .diagrams import _issue

SOURCE = {"publisher": "Alleima", "title": "Corrosion tables: sulphuric acid", "url":
          "https://www.alleima.com/en/technical-center/corrosion-tables/sulphuric-acid/",
          "licence": "Numerical observations only; no open licence is stated"}
# Mass fraction of acid, °C; class of each grade at these points.
_POINTS = ((.05, 20), (.05, 60), (.05, 85), (.10, 20), (.10, 50), (.10, 60), (.10, 80))
_CLASSES = {"Alleima 2RK65": (0, 0, 1, 0, 0, 0, 1),
            "Sanicro 28": (0, 0, 0, 0, 0, 0, 0),
            "SAF 2304": (0, 0, 0, 0, 0, 0, 2)}
#: Limits of the corrosion rate in mm per year; None: no upper limit.
_BANDS = ((0.0, 0.1), (0.1, 1.0), (1.0, None))
#: Rounding allowed when a service is compared with a measured point.
_TOLERANCE = {"mass_fraction": 1e-6, "temperature": 0.01}


def corrosion(request: dict[str, Any]) -> dict[str, Any]:
    """Records by `grade`, `mass_fraction` (H2SO4 in water, near air saturation) and `temperature` (K); empty: all."""
    unknown = next((k for k in request if k not in ("grade", *_TOLERANCE)), None) if isinstance(request, dict) else "request"
    if unknown is None and request.get("grade", "Sanicro 28") not in _CLASSES:
        unknown = "grade"
    if unknown is None:
        unknown = next((k for k in _TOLERANCE if k in request and (isinstance(request[k], bool) or not isinstance(request[k], (int, float)))), None)
    if unknown is not None:
        issue = _issue(Severity.ERROR, "invalid_option", target="corrosion", option=str(unknown))
        return {"ok": False, "records": [], "issues": [asdict(issue)]}
    records = []
    for grade, classes in _CLASSES.items():
        for (fraction, celsius), code in zip(_POINTS, classes, strict=True):
            point = {"grade": grade, "mass_fraction": fraction, "temperature": celsius + 273.15}
            if request.get("grade", grade) != grade or any(abs(request[k] - point[k]) > tol for k, tol in _TOLERANCE.items() if k in request):
                continue
            records.append({**point, "solute": "H2SO4", "solvent": "H2O", "aeration": "near_air_saturation",
                            "class": code, "rate_mm_per_year": list(_BANDS[code]), "source": SOURCE})
    return {"ok": True, "records": records, "issues": []}
