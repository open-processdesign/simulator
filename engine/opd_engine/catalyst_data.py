"""Filter the open catalyst catalogue and map reported properties to reactor keys.

Corti et al. (2026), Table 1 and §2.1, reports bulk density in kg catalyst/m³
of bed, equivalent diameter in m after conversion, and fractional bed voidage.
The packed bed uses these directly with its spherical-particle approximation.
The trickle-bed mapping supplies only catalyst_density. The reported conditions
describe the gas-phase experiment and do not establish trickle-bed applicability.
The hydrogen feed ratio is molar H2/CCl4 for hydrodechlorination or H2/CO2
for methanation. Particle size intervals remain metadata. No kinetic data are inferred.
"""

from copy import deepcopy
from math import isfinite

from .data.catalysts import CATALYSTS


def _invalid(target, available=()):
    return {"ok": False, "issues": [{
        "severity": "error", "code": "invalid_option", "message_key": "issues.invalid_option", "target": None,
        "params": {"target": target, "option": target, "available": list(available)},
    }]}


def catalyst_data(request: dict) -> dict:
    """Search by exact id, reaction or form and optionally check conditions."""
    if not isinstance(request, dict):
        return _invalid("request")
    records = list(CATALYSTS)
    for key in ("id", "reaction", "form"):
        if key in request:
            choices = sorted({record[key] for record in records})
            if request[key] not in choices:
                return _invalid(key, choices)
            records = [record for record in records if record[key] == request[key]]
    conditions = request.get("conditions", {})
    if not isinstance(conditions, dict):
        return _invalid("conditions")
    records = deepcopy(records)
    warnings = []
    for record in records:
        validity = record["conditions"]["validity"]
        for key, value in conditions.items():
            if key not in validity:
                return _invalid("conditions", sorted(validity))
            try:
                valid = type(value) in (int, float) and isfinite(value)
            except OverflowError:
                valid = False
            if not valid:
                return _invalid(key)
            low, high = validity[key]
            if not low <= value <= high:
                warnings.append({"severity": "warning", "code": "out_of_range", "message_key": "issues.out_of_range", "target": None,
                                 "params": {"target": record["id"], "spec": key,
                                            "min": low, "max": high}})
        record["within_reported_range"] = not any(
            issue["params"]["target"] == record["id"] for issue in warnings)
        if record["within_reported_range"]:
            density = record["bulk_density"]
            packed = {"catalyst_density": density, "voidage": record["voidage"],
                      "particle_diameter": record["particle_diameter"]}
            record["reactor_inputs"] = {
                "packed_bed": {key: value for key, value in packed.items() if value is not None},
                "trickle_bed": {"catalyst_density": density} if density is not None else {},
            }
    return {"ok": True, "records": records, "issues": warnings}
