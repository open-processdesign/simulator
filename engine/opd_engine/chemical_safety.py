"""Record checks for SDS links, GHS classifications and compatibility (T261–T263).

Every request accepts a list of `records`. Dates are YYYY-MM-DD. CAS numbers
come from the flowsheet component's `cas` field. The checksum weights the
digits before the check digit from right to left starting at one, modulo ten
(CAS, https://www.cas.org/training/documentation/chemical-substances/checkdig,
accessed 2026-12-24). The checksum cannot verify a registry assignment.

SDS records require cas, supplier, product_name, language, jurisdiction,
revision_date, version and exactly one of url (HTTPS) or file_name (basename).
The request supplies as_of and a nonnegative integer max_age_days. A sheet is
old when its age in calendar days strictly exceeds that limit. Versions are
opaque strings. A duplicate revision has the same CAS, supplier, product,
language, jurisdiction, date and version, regardless of the link.

GHS rows require cas, jurisdiction, hazard_class, category, h_code, source
and date. Optional signal_word and pictogram use null when absent. Code
identifiers through H420, including listed combinations, come from UN GHS
Rev. 6 (2015), Annex 3, section 1, with amendments for Rev. 8 (2019) and Rev. 9 (2021):
https://unece.org/DAM/trans/danger/publi/ghs/ghs_rev06/English/06e_annex3.pdf
https://unece.org/DAM/trans/doc/2019/dgac10/ST-SG-AC10-46a3e.pdf
https://unece.org/sites/default/files/2021-03/ST-SG-AC10-48a3e_1.pdf
UN references are international. Pictogram identifiers and H-code suffixes
are from EU Regulation (EC) No 1272/2008 (2008), Annexes V and VI:
https://publications.europa.eu/resource/cellar/6bf54b59-7673-461b-b8e1-f24c545cbd3c.0006.01/DOC_1
References accessed 2026-12-24. Only identifiers are used. No substance
classifications are bundled. Disagreements compare the sets of entered label
elements per named hazard class and per pair of jurisdictions with records
for the component. Missing classes are flagged as differences in coverage.
For comparison, combined H codes are equivalent to their individual codes.
Code validation does not establish applicability in any jurisdiction.

Compatibility takes optional scope = {"kind": "document"} (default),
{"kind": "stream", "id": ...} or {"kind": "unit", "id": ...}. Component
membership uses positive mole fractions from converged results when
available, otherwise entered stream state. A unit uses the union of its
connected streams. Streams with unknown composition are listed separately.
Records require kind ("component" or "group"), pair (two IDs), result
("incompatible", "caution" or "no reaction expected"), hazard_text, evidence
{source, date}, and optional review {name, date, status}. Status is reviewed
or unreviewed. Reviewed records require a name and date. Optional `groups`
maps component IDs to lists of user-defined reactive group names. Matrix
cells refer to distinct component IDs. Both orientations use the same
evidence, including any matching group records. Conflicts retain all records
and have no resolved result. Unreviewed evidence cannot resolve a result.
These are record checks. No documents are fetched or chemical predictions made.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from itertools import combinations, product
import re
from typing import Any
from urllib.parse import urlsplit

from .adapter import Issue, Severity
from .hazop import _array, _date, _record, _text

_CAS = re.compile(r"[0-9]{2,7}-[0-9]{2}-[0-9]")
_H_CODES = set("""
    H200 H201 H202 H203 H204 H205 H206 H207 H208 H209 H210 H211
    H220 H221 H222 H223 H224 H225 H226 H227 H228 H229 H230 H231 H232
    H240 H241 H242 H250 H251 H252 H260 H261 H270 H271 H272 H280 H281 H282 H283 H284
    H300 H301 H302 H303 H304 H305 H310 H311 H312 H313 H314 H315 H316 H317 H318 H319 H320
    H330 H331 H332 H333 H334 H335 H336 H340 H341 H350 H350i H351
    H360 H360F H360D H360FD H360Fd H360Df H361 H361f H361d H361fd H362 H370 H371 H372 H373
    H400 H401 H402 H410 H411 H412 H413 H420
""".split())
_H_CODES.update(
    "+".join(parts)
    for routes in (("H300", "H310", "H330"), ("H301", "H311", "H331"),
                   ("H302", "H312", "H332"), ("H303", "H313", "H333"))
    for size in (2, 3) for parts in combinations(routes, size)
)
_H_CODES.add("H315+H320")
_PICTOGRAMS = {f"GHS{number:02}" for number in range(1, 10)}


def _failure(target: str, error: ValueError) -> dict[str, Any]:
    return {"ok": False, "issues": [asdict(Issue(
        Severity.ERROR, "invalid_option", "issues.invalid_option",
        params={"target": target, "option": str(error)},
    ))]}


def _fields(row: dict, path: str, fields: tuple[str, ...]) -> dict:
    return {field: _text(row.get(field), f"{path}.{field}").strip() for field in fields}


def _cas(value: Any, path: str) -> str:
    value = _text(value, path)
    if not _CAS.fullmatch(value):
        raise ValueError(path)
    digits = value.replace("-", "")
    checksum = sum(index * int(digit) for index, digit in enumerate(digits[-2::-1], 1))
    if checksum % 10 != int(digits[-1]):
        raise ValueError(path)
    return value


def _components(doc: dict) -> dict:
    components = {}
    for index, item in enumerate(_array(doc.get("components", []), "components")):
        path = f"components[{index}]"
        item = _record(item, path)
        component = _text(item.get("id"), f"{path}.id")
        if component in components:
            raise ValueError(f"{path}.id (duplicate)")
        cas = item.get("cas")
        components[component] = None if cas is None else _cas(cas, f"{path}.cas")
    return components


def _rows(request: dict):
    for index, item in enumerate(_array(request.get("records", []), "records")):
        path = f"records[{index}]"
        yield _record(item, path), path


def _location(row: dict, path: str) -> dict:
    url, name = row.get("url"), row.get("file_name")
    if (url is None) == (name is None):
        raise ValueError(f"{path}.url or file_name")
    if name is not None:
        name = _text(name, f"{path}.file_name")
        if name in (".", "..") or re.search(r'[\\/:*?"<>|\x00-\x1f]', name):
            raise ValueError(f"{path}.file_name")
        return {"file_name": name}
    url = _text(url, f"{path}.url")
    try:
        parts = urlsplit(url)
        port = parts.port
        authority = re.fullmatch(r"(?:[\w.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?", parts.netloc)
        valid = (parts.scheme == "https" and authority and port != 0
                 and not re.search(r'[\\\s\x00-\x1f\x7f<>"{}`|^]|%(?![0-9a-fA-F]{2})', url))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError(f"{path}.url")
    return {"url": url}


def sds_links(doc: dict, request: dict) -> dict:
    """Match versioned SDS records and report missing or old sheets."""
    try:
        components = _components(_record(doc, "doc"))
        request = _record(request, "request")
        as_of = _date(request.get("as_of"), "as_of")
        limit = request.get("max_age_days")
        if type(limit) is not int or limit < 0:
            raise ValueError("max_age_days")
        seen = set()
        sheets = defaultdict(list)
        for row, path in _rows(request):
            cas = _cas(row.get("cas"), f"{path}.cas")
            fields = _fields(row, path, ("supplier", "product_name", "language", "jurisdiction", "version"))
            revision = _date(row.get("revision_date"), f"{path}.revision_date")
            if revision > as_of:
                raise ValueError(f"{path}.revision_date")
            key = (cas, *fields.values(), revision)
            if key in seen:
                raise ValueError(f"{path} (duplicate revision)")
            seen.add(key)
            age = (as_of - revision).days
            sheets[cas].append({"cas": cas, **fields, **_location(row, path),
                                "revision_date": revision.isoformat(), "age_days": age, "old": age > limit})
    except ValueError as error:
        return _failure("SDS", error)

    for matches in sheets.values():
        matches.sort(key=lambda sheet: sheet["revision_date"], reverse=True)
    entries = []
    for component, cas in components.items():
        matches = sheets.get(cas, [])
        entries.append({"component": component, "cas": cas, "sheets": matches,
                        "newest_revision": matches[0]["revision_date"] if matches else None,
                        "old_sheets": [sheet for sheet in matches if sheet["old"]]})
    return {"ok": True, "issues": [], "components": entries,
            "missing_components": [entry["component"] for entry in entries if not entry["sheets"]]}


def ghs(doc: dict, request: dict) -> dict:
    """Display user classifications by CAS and jurisdiction and list differences."""
    try:
        components = _components(_record(doc, "doc"))
        request = _record(request, "request")
        by_cas = defaultdict(lambda: defaultdict(list))
        jurisdictions = set()
        for row, path in _rows(request):
            cas = _cas(row.get("cas"), f"{path}.cas")
            fields = _fields(row, path, ("jurisdiction", "hazard_class", "category", "source", "h_code"))
            code = "+".join(sorted(part.strip() for part in fields["h_code"].split("+")))
            if code not in _H_CODES:
                raise ValueError(f"{path}.h_code")
            pictogram = row.get("pictogram")
            if pictogram is not None and (not isinstance(pictogram, str) or pictogram not in _PICTOGRAMS):
                raise ValueError(f"{path}.pictogram")
            signal = row.get("signal_word")
            if signal is not None:
                signal = _text(signal, f"{path}.signal_word").strip().lower()
                if signal not in ("danger", "warning"):
                    raise ValueError(f"{path}.signal_word")
            day = _date(row.get("date"), f"{path}.date")
            jurisdiction = fields["jurisdiction"]
            jurisdictions.add(jurisdiction)
            by_cas[cas][jurisdiction].append({
                "cas": cas, **fields, "h_code": code, "pictogram": pictogram,
                "signal_word": signal, "date": day.isoformat(),
            })
    except ValueError as error:
        return _failure("GHS", error)

    entries, differences = [], []
    columns = sorted(jurisdictions)
    for component, cas in components.items():
        records = by_cas.get(cas, {})
        entries.append({"component": component, "cas": cas,
                        "by_jurisdiction": {name: records.get(name, []) for name in columns},
                        "missing_jurisdictions": [name for name in columns if name not in records]})
        classes = {}
        for name, rows in records.items():
            labels = defaultdict(set)
            for row in rows:
                labels[row["hazard_class"]].update(
                    (row["category"], code, row["signal_word"], row["pictogram"])
                    for code in row["h_code"].split("+")
                )
            classes[name] = labels
        for left, right in combinations(sorted(classes), 2):
            for hazard in sorted(classes[left].keys() | classes[right].keys()):
                a, b = classes[left].get(hazard), classes[right].get(hazard)
                if a != b:
                    differences.append({"component": component, "hazard_class": hazard,
                                        "jurisdictions": [left, right],
                                        "kind": "coverage" if a is None or b is None else "classification"})
    return {"ok": True, "issues": [], "jurisdictions": columns, "components": entries,
            "missing_components": [entry["component"] for entry in entries if not any(entry["by_jurisdiction"].values())],
            "disagreements": differences}


def _scope_components(doc: dict, components: dict, scope: dict) -> tuple[list[str], list[str]]:
    kind = scope.get("kind")
    if kind == "document":
        return list(components), []
    if kind not in ("stream", "unit"):
        raise ValueError("scope.kind")
    name = _text(scope.get("id"), "scope.id")
    if kind == "unit":
        units = _array(doc.get("units", []), "units")
        if not any(_record(unit, "units").get("id") == name for unit in units):
            raise ValueError("scope.id")

    results = doc.get("results")
    results = {} if results is None else _record(results, "results")
    solved = _record(results.get("streams", {}), "results.streams") if results.get("converged") is True else {}
    selected, missing = set(), []
    found = False
    for stream in _array(doc.get("streams", []), "streams"):
        stream = _record(stream, "streams")
        stream_id = _text(stream.get("id"), "streams.id")
        connected = (stream_id == name if kind == "stream" else any(
            _record(stream.get(end, {}), f"streams.{end}").get("unit") == name for end in ("from", "to")
        ))
        if not connected:
            continue
        found = True
        state = _record(stream.get("state", {}), f"streams.{stream_id}.state")
        result = _record(solved.get(stream_id, {}), f"results.streams.{stream_id}")
        path = f"streams.{stream_id}.mole_fractions"
        fractions = _record(result.get("mole_fractions", state.get("mole_fractions", {})), path)
        present = set()
        for component, fraction in fractions.items():
            if component not in components or type(fraction) not in (int, float) or not 0 <= fraction <= 1:
                raise ValueError(path)
            if fraction > 0:
                present.add(component)
        selected.update(present)
        if not present:
            missing.append(stream_id)
    if kind == "stream" and not found:
        raise ValueError("scope.id")
    return [component for component in components if component in selected], missing


def _evidence(request: dict, components: dict) -> tuple[dict, dict]:
    groups = {}
    for component, names in _record(request.get("groups", {}), "groups").items():
        if component not in components:
            raise ValueError("groups")
        groups[component] = {_text(name, "groups").strip() for name in _array(names, "groups")}
    group_ids = set().union(*groups.values())
    records = defaultdict(list)
    for row, path in _rows(request):
        kind = row.get("kind")
        if kind not in ("component", "group"):
            raise ValueError(f"{path}.kind")
        pair_path = f"{path}.pair"
        pair = sorted(_text(item, pair_path) for item in _array(row.get("pair"), pair_path))
        valid_ids = components if kind == "component" else group_ids
        if len(pair) != 2 or any(item not in valid_ids for item in pair):
            raise ValueError(pair_path)
        if kind == "component" and pair[0] == pair[1]:
            raise ValueError(pair_path)
        outcome = row.get("result")
        if outcome not in ("incompatible", "caution", "no reaction expected"):
            raise ValueError(f"{path}.result")
        evidence = _record(row.get("evidence"), f"{path}.evidence")
        source = _text(evidence.get("source"), f"{path}.evidence.source")
        day = _date(evidence.get("date"), f"{path}.evidence.date")
        review = _record(row.get("review", {}), f"{path}.review")
        status = review.get("status", "unreviewed")
        if status not in ("reviewed", "unreviewed"):
            raise ValueError(f"{path}.review.status")
        reviewer, review_day = review.get("name"), review.get("date")
        if reviewer is not None or status == "reviewed":
            reviewer = _text(reviewer, f"{path}.review.name")
        if review_day is not None or status == "reviewed":
            review_day = _date(review_day, f"{path}.review.date")
            if review_day < day:
                raise ValueError(f"{path}.review.date")
        records[kind, tuple(pair)].append({
            "kind": kind, "pair": pair, "result": outcome,
            "hazard_text": _text(row.get("hazard_text"), f"{path}.hazard_text"),
            "evidence": {"source": source, "date": day.isoformat()},
            "review": {"status": status, "name": reviewer, "date": review_day.isoformat() if review_day else None},
        })
    return groups, records


def compatibility(doc: dict, request: dict) -> dict:
    """Build a symmetric component matrix from entered evidence."""
    try:
        doc = _record(doc, "doc")
        request = _record(request, "request")
        components = _components(doc)
        scope = _record(request.get("scope", {"kind": "document"}), "scope")
        selected, missing = _scope_components(doc, components, scope)
        groups, records = _evidence(request, components)
    except ValueError as error:
        return _failure("compatibility", error)

    matrix = {component: {component: None} for component in selected}
    findings = []
    for left, right in combinations(selected, 2):
        rows = list(records.get(("component", tuple(sorted((left, right)))), []))
        group_pairs = {tuple(sorted(pair)) for pair in product(groups.get(left, ()), groups.get(right, ()))}
        for pair in sorted(group_pairs):
            rows.extend(records.get(("group", pair), []))
        outcomes = sorted({row["result"] for row in rows})
        unreviewed = sum(row["review"]["status"] == "unreviewed" for row in rows)
        result = None
        if len(outcomes) > 1:
            status = "conflicting"
            findings.append({"pair": [left, right], "results": outcomes})
        elif not rows:
            status = "not assessed"
        elif unreviewed == len(rows):
            status = "unreviewed"
        else:
            status = "reviewed"
            result = outcomes[0]
        matrix[left][right] = matrix[right][left] = {
            "status": status, "result": result, "records": rows, "unreviewed_count": unreviewed,
        }
    return {"ok": True, "issues": [], "components": selected, "matrix": matrix,
            "missing_composition": missing, "findings": findings}
