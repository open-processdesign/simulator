"""Characterize petroleum cuts from a volume-based TBP or ASTM D86 curve.

Daubert conversion: M. R. Riazi (2005), §3.2.2.2 and Table 3.7.
Physical properties: Whitson, SPE 12233 (1983), Table 1 and Eq. 14
(Riazi–Daubert coefficients), https://doi.org/10.2118/12233-PA.
"""

from __future__ import annotations

import argparse
import json
import math
from bisect import bisect_right
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

from .adapter import Issue, Severity
from .models import PetroleumProperties


_ANCHORS = (0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0)
# Interval coefficient, exponent and largest measured interval (K), from the light end. The last coefficient is that of the API method,
# 0.11798 for °F (0.11798 · 1.8^0.6606 = 0.1740 K), as in Fahim et al. (2010), Table 3.3, and the slides of J. Jechura, Colorado School
# of Mines. It was 0.1403 here, which does not belong to the same equation (T581, D700).
_DAUBERT_INTERVALS = ((5.8589, 0.6024, 55), (4.1481, 0.7164, 140), (2.6956, 0.8008, 140),
                      (2.2744, 0.8200, 85), (2.6339, 0.7550, 55), (0.1740, 1.6606, None))
_PSI_PA = 6894.757293168
_FT3_LBMOL_TO_M3_MOL = 0.028316846592 / 453.59237


class AssayError(ValueError):
    """An assay that cannot be characterized; `code` names the message shown in the app."""

    def __init__(self, code: str, message: str, **params: Any) -> None:
        super().__init__(message)
        self.code, self.params = code, params


class Assay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basis: Literal["TBP", "ASTM_D86"]
    curve: list[tuple[FiniteFloat, FiniteFloat]] = Field(min_length=2)
    cut_boundaries: list[FiniteFloat] = Field(min_length=2)
    specific_gravity: FiniteFloat | list[FiniteFloat]


def _validate_curve(points: list[tuple[float, float]]) -> None:
    if not 0 <= points[0][0] < points[-1][0] <= 1:
        raise AssayError("assay_curve", "curve fractions must be within 0–1")
    if any(t <= 0 for _, t in points):
        raise AssayError("assay_curve", "curve temperatures must be positive kelvin values")
    if any(x1 <= x0 or t1 < t0 for (x0, t0), (x1, t1) in zip(points, points[1:])):
        raise AssayError("assay_curve", "curve fractions must increase and temperatures must not decrease")


def _interpolate(points: list[tuple[float, float]], x: float) -> float:
    index = min(bisect_right(points, (x, float("inf"))) - 1, len(points) - 2)
    x0, t0 = points[index]
    x1, t1 = points[index + 1]
    return t0 + (x - x0) * (t1 - t0) / (x1 - x0)


def _tbp_from_astm(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    indexes = [i for i, x in enumerate(_ANCHORS) if points[0][0] <= x <= points[-1][0]]
    if 3 not in indexes or len(indexes) < 2:
        raise AssayError("assay_d86_points", "ASTM D86 conversion requires the 50% point and another covered standard cut point")
    samples = {i: _interpolate(points, _ANCHORS[i]) for i in indexes}
    t50 = samples[3]
    if not 255.4 < t50 <= 588.15:
        raise AssayError("assay_d86_range", "ASTM D86 T50 is outside the Daubert correlation range")
    tbp = {3: 255.4 + 0.8851 * (t50 - 255.4)**1.0258}
    delta = {}
    for i in indexes[:-1]:
        a, exponent, maximum = _DAUBERT_INTERVALS[i]
        measured = samples[i + 1] - samples[i]
        if maximum is not None and measured > maximum:
            raise AssayError("assay_d86_range", f"ASTM D86 spread exceeds the correlation range at {_ANCHORS[i]:.0%}")
        delta[i] = a * measured**exponent
    for i in range(2, indexes[0] - 1, -1):
        tbp[i] = tbp[i + 1] - delta[i]
    for i in range(4, indexes[-1] + 1):
        tbp[i] = tbp[i - 1] + delta[i - 1]
    return [(_ANCHORS[i], tbp[i]) for i in indexes]


def _cut_properties(boiling_kelvin: float, gravity: float) -> dict[str, float]:
    from chemicals.acentric import LK_omega

    if not 310 <= boiling_kelvin <= 730:
        raise AssayError("assay_boiling_range", "cut average boiling point is outside the 310–730 K property correlation range")
    rankine = boiling_kelvin * 1.8
    try:
        molecular_weight_g = 4.56730e-5 * rankine**2.1962 * gravity**-1.0164
        critical_kelvin = 24.2787 * rankine**0.58848 * gravity**0.3596 / 1.8
        critical_pascal = 3.12281e9 * rankine**-2.3125 * gravity**2.3201 * _PSI_PA
        critical_volume = 7.04340e-7 * rankine**2.3829 * gravity**-1.683 * _FT3_LBMOL_TO_M3_MOL
    except OverflowError as exc:
        raise AssayError("assay_gravity", "specific gravity is outside the usable property correlation range") from exc
    if not all(math.isfinite(value) and value > 0
               for value in (molecular_weight_g, critical_kelvin, critical_pascal, critical_volume)):
        raise AssayError("assay_gravity", "specific gravity is outside the usable property correlation range")
    if critical_kelvin <= boiling_kelvin or critical_pascal <= 101325:
        raise AssayError("assay_gravity", "estimated critical properties are inconsistent with a normal boiling point")
    return {"molar_mass_kg_mol": molecular_weight_g / 1000, "critical_temperature_K": critical_kelvin,
            "critical_pressure_Pa": critical_pascal, "critical_volume_m3_mol": critical_volume,
            "acentric_factor": LK_omega(boiling_kelvin, critical_kelvin, critical_pascal)}


def characterize(assay: Assay) -> dict:
    """Return cut fractions and estimated physical constants on documented bases."""
    _validate_curve(assay.curve)
    tbp = _tbp_from_astm(assay.curve) if assay.basis == "ASTM_D86" else assay.curve
    boundaries = assay.cut_boundaries
    count = len(boundaries) - 1
    gravity = assay.specific_gravity
    gravities = gravity if isinstance(gravity, list) else [gravity] * count
    if len(gravities) != count or any(sg <= 0 for sg in gravities):
        raise AssayError("assay_gravity", "supply a positive bulk specific gravity or one positive value per cut")
    if boundaries[0] < tbp[0][0] or boundaries[-1] > tbp[-1][0]:
        raise AssayError("assay_cuts", "cut boundaries must be within the covered TBP fraction range")

    cuts = []
    mole_weights = []
    for index, (low, high, sg) in enumerate(zip(boundaries, boundaries[1:], gravities), start=1):
        if high <= low:
            raise AssayError("assay_cuts", "cut boundaries must strictly increase")
        local_curve = [(low, _interpolate(tbp, low)), *((x, t) for x, t in tbp if low < x < high),
                       (high, _interpolate(tbp, high))]
        width = high - low
        mean = sum((x1 - x0) * (t0 + t1) / 2 for (x0, t0), (x1, t1) in zip(local_curve, local_curve[1:])) / width
        try:
            props = _cut_properties(mean, sg)
        except AssayError as exc:
            exc.params.update(cut=index, temperature=round(mean, 1))
            raise
        mole_weights.append(width * sg / props["molar_mass_kg_mol"])
        cuts.append({"id": f"cut-{index}", "from_fraction": low, "to_fraction": high, "volume_fraction": width,
                     "mean_boiling_point_K": mean, "specific_gravity_60F": sg, **props})
    total = sum(mole_weights)
    for cut, weight in zip(cuts, mole_weights):
        cut["mole_fraction_within_cuts"] = weight / total
    fields = PetroleumProperties.model_fields
    components = [{"id": cut["id"], "name": f"Petroleum cut {i}",
                   "petroleum": {field: cut[field] for field in fields}}
                  for i, cut in enumerate(cuts, start=1)]
    return {"basis": assay.basis, "gravity_basis": "per_cut" if isinstance(gravity, list) else "bulk_constant",
            "covered_volume_fraction": boundaries[-1] - boundaries[0], "tbp_curve": tbp, "cuts": cuts,
            "components": components, "mole_fractions": {cut["id"]: cut["mole_fraction_within_cuts"] for cut in cuts}}


def calculate(request: dict[str, Any]) -> dict[str, Any]:
    """Characterize for the app: `cut_count` cuts of equal volume over the covered range.

    Returns components and mole fractions for the document, the curves and cuts as columns, and
    averages of the covered part.
    """
    try:
        fields = dict(request)
        count = fields.pop("cut_count", None)
        if count is not None:
            if not isinstance(count, int) or not 1 <= count <= 20:
                raise AssayError("assay_cuts", "the number of cuts must be 1–20")
            fields["cut_boundaries"] = [0.0, 1.0]
        assay = Assay.model_validate(fields)
        if count is not None:
            _validate_curve(assay.curve)
            tbp = _tbp_from_astm(assay.curve) if assay.basis == "ASTM_D86" else assay.curve
            low, high = tbp[0][0], tbp[-1][0]
            assay.cut_boundaries = [low, *(low + (high - low) * k / count for k in range(1, count)), high]
        result = characterize(assay)
    except AssayError as exc:
        return {"ok": False, "issues": [Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", params=exc.params)]}
    except ValidationError:
        return {"ok": False, "issues": [Issue(Severity.ERROR, "assay_curve", "issues.assay_curve")]}
    cuts = result["cuts"]

    def column(unit: str, values: Any) -> dict[str, Any]:
        return {"unit": unit, "values": list(values)}

    volume = result["covered_volume_fraction"]
    return {
        "ok": True, "issues": [],
        "components": result["components"], "mole_fractions": result["mole_fractions"],
        "values": {
            "covered_volume": {"value": volume, "unit": "1"},
            "boiling_point": {"value": sum(c["volume_fraction"] * c["mean_boiling_point_K"] for c in cuts) / volume,
                              "unit": "K"},
            "molar_mass": {"value": sum(c["mole_fraction_within_cuts"] * c["molar_mass_kg_mol"] for c in cuts),
                           "unit": "kg/mol"},
        },
        "curves": [{"kind": "curve", "columns": {
            "volume_fraction": column("1", (x for x, _ in result["tbp_curve"])),
            "temperature": column("K", (t for _, t in result["tbp_curve"]))}}],
        "columns": {
            "from_volume": column("1", (c["from_fraction"] for c in cuts)),
            "to_volume": column("1", (c["to_fraction"] for c in cuts)),
            "boiling_point": column("K", (c["mean_boiling_point_K"] for c in cuts)),
            "molar_mass": column("kg/mol", (c["molar_mass_kg_mol"] for c in cuts)),
            "critical_temperature": column("K", (c["critical_temperature_K"] for c in cuts)),
            "critical_pressure": column("Pa", (c["critical_pressure_Pa"] for c in cuts)),
            "acentric_factor": column("1", (c["acentric_factor"] for c in cuts)),
            "mole_fraction": column("1", (c["mole_fraction_within_cuts"] for c in cuts)),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("assay", type=Path, help="JSON input with basis, curve, cut boundaries and specific gravity")
    request = parser.parse_args()
    try:
        model = Assay.model_validate_json(request.assay.read_text(encoding="utf-8"))
        print(json.dumps(characterize(model), indent=2, allow_nan=False))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
