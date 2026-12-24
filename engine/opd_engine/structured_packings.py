"""Published geometry of corrugated structured packings (T393).

Sources: Olujić and Seibert (2014), Yildirim et al. (2015), Wang et al. (2011), Alix et al. (2011).
Only what an open source prints is listed; a missing dimension is null. For sheets folded at a
right angle the side is base/√2, the height base/2, and 4 side/(base · height) gives the specific
area, which the tests use to check the records that hold all of them.
"""

from __future__ import annotations

from copy import deepcopy
from math import radians
from typing import Any

_OLUJIC = {
    "publisher": "Chemical and Biochemical Engineering Quarterly", "year": 2014, "licence": None,
    "title": "Predicting the Liquid Phase Mass Transfer Resistance of Structured Packings",
    "url": "https://hrcak.srce.hr/file/195538", "attribution": "Ž. Olujić and A. F. Seibert", "locator": "table 2",
}
_AIDIC = {
    "publisher": "Chemical Engineering Transactions (AIDIC)", "year": 2015, "licence": None, "title": "Application of the Wallis Plot for the Determination of the Loading Limits of Structured Packings and Sandwich Packings",
    "url": "https://www.aidic.it/cet/15/45/195.pdf", "attribution": "Ö. Yildirim, S. Flechsig, U. Brinkmann and E. Y. Kenig", "locator": "table 1 (angle there from the vertical)",
}
_SINTEF = {
    "publisher": "SINTEF, 6th Trondheim CCS Conference", "year": 2011, "licence": None, "title": "Packing Characterization: Mass Transfer Properties",
    "url": "https://www.sintef.no/globalassets/project/tccs6/presentations/a1/03_1120_packing-charaterization-mass-transfer-properties.pdf",
    "attribution": "C. Wang, G. Rochelle, F. Seibert and M. Perry", "locator": "slide 5",
}
_CORE = {
    "publisher": "Chemical Engineering Research and Design 89 (accepted text in CORE)", "year": 2011, "licence": None, "title": "Mass transfer and hydrodynamic characteristics of new carbon carbon packing: Application to CO2 postcombustion capture",
    "url": "https://core.ac.uk/download/12043483.pdf", "attribution": "P. Alix, L. Raynal, F. Abbé, M. Meyer, M. Prevost and D. Rouzineau", "locator": "table 4",
}


def _row(name: str, area: float, angle: float, source: dict[str, Any], voidage: float | None = None, base: float | None = None,
         height: float | None = None, side: float | None = None, element: float | None = None) -> dict[str, Any]:
    """`angle` in degrees to the horizontal; lengths in m, area in m²/m³."""
    return {"name": name, "specific_area": area, "corrugation_angle": radians(angle), "voidage": voidage, "corrugation_base": base,
            "corrugation_height": height, "corrugation_side": side, "element_height": element, "source": source}


_ROWS = [
    _row("Montz-Pak B1-250", 250, 45, _OLUJIC, 0.988, 0.0226, 0.0113, 0.016, 0.2),
    _row("Montz-Pak B1-500", 500, 45, _OLUJIC, 0.975, 0.0113, 0.0057, 0.008, 0.2),
    _row("Montz-Pak B1-750", 750, 45, _AIDIC),
    _row("Mellapak 125.X", 125, 60, _AIDIC),
    _row("Mellapak 250.X", 250, 60, _AIDIC),
    _row("Mellapak 250.Y", 250, 45, _CORE, 0.98),
    _row("Mellapak 500.Y", 500, 45, _CORE, 0.975),
    _row("MellapakPlus 252.Y", 250, 45, _CORE, 0.98),
    _row("Mellapak 2X", 205, 60, _SINTEF, 0.99, side=0.02),
    _row("FP 1.6 Y HC", 295, 45, _SINTEF, 0.95, side=0.017),
]


def structured_packings(request: dict[str, Any]) -> dict[str, Any]:
    """All records, or the one with the exact `name`."""
    names = [row["name"] for row in _ROWS]
    unknown = "request" if not isinstance(request, dict) else next((k for k in request if k != "name"), None)
    if unknown is None and request.get("name", names[0]) not in names:
        unknown = "name"
    if unknown is not None:
        return {"ok": False, "issues": [{"severity": "error", "code": "invalid_option", "message_key": "issues.invalid_option", "target": None,
                                         "params": {"target": unknown, "option": unknown, "available": names if unknown == "name" else ["name"]}}]}
    return {"ok": True, "records": deepcopy([row for row in _ROWS if request.get("name") in (None, row["name"])]), "issues": []}
