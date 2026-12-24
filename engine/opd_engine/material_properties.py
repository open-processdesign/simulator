"""Look up properties and corrosion data from NBS, NIST and NASA reports (T306, T266).

`material_properties` accepts optional exact `material` and `property` filters,
plus optional `temperature` in K. Values and ranges use SI. Interpolation is
linear between tabulated points. A single reported point applies only at its
temperature. These typical and specimen-specific values are unsuitable as
design-code allowable stresses. Sources and test conditions accompany each row.

`corrosion_rates` accepts optional `material`, `medium` and `temperature`
filters. NBS immersion-test rates are total measured mass loss per area per
second over the reported exposure. The temperature range describes observed
variation during the experiment. Rates are test-specific and give no estimate
of local pit depth or service life.
"""

from copy import deepcopy

from .data.materials import CORROSION, PROPERTIES


def _invalid(target: str, value: object, available: list[str]) -> dict:
    return {"ok": False, "records": [], "issues": [{
        "severity": "error", "code": "invalid_option", "message_key": "issues.invalid_option",
        "target": None, "params": {"target": target, "option": value if isinstance(value, str) else type(value).__name__,
                                   "available": available},
    }]}


def _temperature_warning(material: str, low: float, high: float) -> dict:
    return {"severity": "warning", "code": "out_of_range", "message_key": "issues.out_of_range",
            "target": None, "params": {"target": material, "spec": "temperature", "min": low, "max": high}}


def material_properties(request: dict) -> dict:
    """Return matching property records and, if requested, their values."""
    if not isinstance(request, dict):
        return _invalid("request", request, ["dict"])

    rows = list(PROPERTIES)
    for index, field in enumerate(("material", "property")):
        if field in request:
            value = request[field]
            matched = [row for row in rows if isinstance(value, str) and row[index] == value]
            if not matched:
                return _invalid(field, value, sorted({row[index] for row in rows}))
            rows = matched

    temperature = request.get("temperature")
    evaluate = "temperature" in request
    if evaluate and (type(temperature) not in (int, float) or not 0 < temperature < float("inf")):
        return _invalid("temperature", temperature, ["positive number in K"])

    records, issues = [], []
    for material, prop, unit, conditions, source, points in rows:
        low, high = points[0][0], points[-1][0]
        record = {"material": material, "property": prop, "unit": unit, "conditions": conditions,
                  "source": deepcopy(source), "temperature_range": [low, high],
                  "points": [list(point) for point in points]}
        if evaluate:
            record["value"] = None
            if low <= temperature <= high:
                for index, (t, value) in enumerate(points):
                    if temperature <= t:
                        if temperature < t:
                            t0, v0 = points[index - 1]
                            value = v0 + (value - v0) * (temperature - t0) / (t - t0)
                        record["value"] = value
                        break
            else:
                issues.append(_temperature_warning(material, low, high))
        records.append(record)
    return {"ok": True, "records": records, "issues": issues}


def corrosion_rates(request: dict) -> dict:
    """Match service records without interpolating or extrapolating rates."""
    if not isinstance(request, dict):
        return _invalid("request", request, ["dict"])

    rows = list(CORROSION)
    for field in ("material", "medium"):
        if field in request:
            value = request[field]
            matched = [row for row in rows if isinstance(value, str) and row[field] == value]
            if not matched:
                return _invalid(field, value, sorted({row[field] for row in rows}))
            rows = matched

    rows = deepcopy(rows)
    issues = []
    if "temperature" in request:
        temperature = request["temperature"]
        if type(temperature) not in (int, float) or not 0 < temperature < float("inf"):
            return _invalid("temperature", temperature, ["positive number in K"])
        for row in rows:
            low, high = row["temperature_range"]
            if not low <= temperature <= high:
                row["rate"] = None
                issues.append(_temperature_warning(row["material"], low, high))
    return {"ok": True, "records": rows, "issues": issues}
