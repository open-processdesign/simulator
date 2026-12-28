"""Controlled edits of ordinary OPD documents and exact topology comparison."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from copy import deepcopy
from typing import Any

from pydantic import ValidationError

from ..adapter import Severity
from ..models import Flowsheet, check_references, load
from ..unit_models import MODELS
from .equipment import SWAP

MAX_CANDIDATES = 32
MAX_MATCH_ATTEMPTS = 50_000
_INLINE = {"heater", "valve", "expander"}
_REFERENCED_SECTIONS = ("study", "assignment", "safety", "pid", "drawing", "subflowsheets", "economics")


class StructureComparisonLimit(RuntimeError):
    """The search budget ended before equivalence could be decided."""


def _graph(fs: Flowsheet) -> tuple:
    kinds = [unit.type for unit in fs.units]
    units = {unit.id: i for i, unit in enumerate(fs.units)}
    links = [defaultdict(list) for _ in kinds]
    exchanger_ports = {}

    def connect(source, outlet, dest, inlet):
        links[source][dest].append(("out", outlet, inlet))
        links[dest][source].append(("in", inlet, outlet))

    for unit in fs.units:
        if unit.type != "multistream_exchanger":
            continue
        for side in MODELS[unit.type].inlets:
            # Represent a paired passage once, so its inlet and outlet must
            # move together. Hot and cold passages have different colors.
            index = len(kinds)
            kinds.append("passage:" + side.split("_")[0])
            links.append(defaultdict(list))
            connect(units[unit.id], "passage", index, "owner")
            exchanger_ports[unit.id, side] = (index, "in")
            exchanger_ports[unit.id, f"{side}_out"] = (index, "out")

    def endpoint(port, direction):
        index = units[port.unit]
        kind = kinds[index]
        name = port.port
        if direction == "in" and kind == "mixer" and name.startswith("in"):
            name = "in"
        elif direction == "out" and kind == "splitter":
            name = "out"
        elif kind == "line_manifold":
            model = MODELS[kind]
            if name in (model.inlets if direction == "in" else model.outlets):
                name = direction
        return exchanger_ports.get((port.unit, port.port), (index, name))

    for stream in fs.streams:
        source, outlet = endpoint(stream.from_, "out")
        dest, inlet = endpoint(stream.to, "in")
        connect(source, outlet, dest, inlet)
    return kinds, [{v: tuple(sorted(edges)) for v, edges in row.items()} for row in links]


def _matches(left, right) -> bool:
    """Refine jointly, then match vertices with exact directed adjacency."""
    a, links_a = left
    b, links_b = right
    counts = Counter(a)
    while counts == Counter(b):
        colors = {}

        def refine(labels, links):
            refined = []
            for i, row in enumerate(links):
                signature = (labels[i], tuple(sorted((labels[j], edges) for j, edges in row.items())))
                refined.append(colors.setdefault(signature, len(colors)))
            return refined

        a, b = refine(a, links_a), refine(b, links_b)
        if len(colors) == len(counts):
            break
        counts = Counter(a)
    if Counter(a) != Counter(b):
        return False

    groups = defaultdict(list)
    for i, color in enumerate(b):
        groups[color].append(i)
    order = sorted(range(len(a)), key=lambda i: (len(groups[a[i]]), -len(links_a[i])))
    forward, reverse = {}, {}
    attempts = 0

    def possibilities(i):
        nonlocal attempts
        for j in groups[a[i]]:
            if j in reverse:
                continue
            attempts += 1
            if attempts > MAX_MATCH_ATTEMPTS:
                raise StructureComparisonLimit("structure_comparison_limit")
            row_a, row_b = links_a[i], links_b[j]
            if (row_a.get(i) == row_b.get(j)
                    and all(row_b.get(forward[k]) == edges for k, edges in row_a.items() if k in forward)
                    and all(row_a.get(reverse[k]) == edges for k, edges in row_b.items() if k in reverse)):
                yield j

    # Keep the search on an explicit stack so flowsheet size is independent
    # of Python's recursion limit.
    stack = []
    while len(forward) < len(order):
        depth = len(forward)
        i = order[depth]
        if depth == len(stack):
            stack.append(possibilities(i))
        j = next(stack[-1], None)
        if j is not None:
            forward[i], reverse[j] = j, i
        else:
            stack.pop()
            if not stack:
                return False
            del reverse[forward.pop(order[depth - 1])]
    return True


def same_structure(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """Compare OPD topologies. Both documents must have valid OPD references."""
    a, b = load(left), load(right)
    if any(issue.severity is Severity.ERROR for fs in (a, b) for issue in check_references(fs)):
        raise ValueError("invalid_document")
    return _matches(_graph(a), _graph(b))


def _new_id(prefix: str, used: set[str]) -> str:
    index = 1
    while f"{prefix}{index}" in used:
        index += 1
    return f"{prefix}{index}"


def _insert(doc, stream, arguments):
    if (set(arguments) != {"type", "specs"} or not isinstance(arguments["type"], str)
            or arguments["type"] not in _INLINE or not isinstance(arguments["specs"], dict)):
        return "invalid_arguments"
    if stream["from"]["unit"] == stream["to"]["unit"]:
        return "rule_not_applicable"
    used = {item["id"] for key in ("components", "units", "streams") for item in doc[key]}
    used.update(doc.get("layout") or {})
    uid = _new_id("ChangeUnit", used)
    sid = _new_id("ChangeStream", used)
    doc["units"].append({"id": uid, **arguments})
    doc["streams"].append({"id": sid, "from": {"unit": uid, "port": "out"}, "to": stream["to"]})
    stream["to"] = {"unit": uid, "port": "in"}
    return None


def _remove(doc, unit, arguments):
    if arguments:
        return "invalid_arguments"
    if unit["type"] not in _INLINE:
        return "rule_not_applicable"
    uid = unit["id"]
    incoming = [s for s in doc["streams"] if s["to"]["unit"] == uid]
    outgoing = [s for s in doc["streams"] if s["from"]["unit"] == uid]
    if len(incoming) != 1 or len(outgoing) != 1:
        return "rule_not_applicable"
    inlet, outlet = incoming[0], outgoing[0]
    if inlet is outlet or inlet["from"]["unit"] == outlet["to"]["unit"]:
        return "rule_not_applicable"
    if outlet.get("state") is not None:
        return "stream_has_state"
    inlet["to"] = outlet["to"]
    doc["streams"].remove(outlet)
    doc["units"].remove(unit)
    doc.get("layout", {}).pop(uid, None)
    return None


def _replace(doc, unit, arguments):
    if set(arguments) != {"specs"} or not isinstance(arguments["specs"], dict):
        return "invalid_arguments"
    replacement = SWAP.get(unit["type"])
    if replacement is None:
        return "rule_not_applicable"
    unit.update(type=replacement, specs=arguments["specs"], options={})
    unit.pop("label", None)
    doc.get("layout", {}).get(unit["id"], {}).pop("symbol", None)
    return None


def _reconnect(doc, stream, arguments):
    if set(arguments) != {"other"} or not isinstance(arguments["other"], str):
        return "invalid_arguments"
    other = next((s for s in doc["streams"] if s["id"] == arguments["other"]), None)
    if other is None:
        return "unknown_target"
    if other is stream or other["from"]["unit"] != stream["from"]["unit"]:
        return "rule_not_applicable"
    stream["to"], other["to"] = other["to"], stream["to"]
    return None


_RULES = {
    "insert": ("streams", _insert),
    "remove": ("units", _remove),
    "replace": ("units", _replace),
    "reconnect": ("streams", _reconnect),
}


def apply_change(
    document: dict[str, Any], rule: str, target: str, *,
    parent: str, arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a validated document with its change record, or an error code."""
    from ..adapters.reference import ReferenceAdapter

    if not isinstance(rule, str) or rule not in _RULES:
        return {"error": "unknown_rule"}
    if (not isinstance(parent, str) or not parent or not isinstance(target, str)
            or (arguments is not None and not isinstance(arguments, dict))):
        return {"error": "invalid_arguments"}
    if not isinstance(document, dict):
        return {"error": "invalid_document"}
    if any(document.get(key) for key in _REFERENCED_SECTIONS):
        return {"error": "document_has_references"}

    adapter = ReferenceAdapter()

    def errors(doc):
        return sorted({issue.code for issue in adapter.validate(doc) if issue.severity is Severity.ERROR})

    # Parse before editing and serialize into independent, on-disk OPD data.
    try:
        candidate = load(document).to_dict()
    except (ValidationError, TypeError):
        return {"error": "invalid_document"}
    if issues := errors(candidate):
        return {"error": "invalid_document", "issues": issues}

    collection, edit = _RULES[rule]
    item = next((item for item in candidate[collection] if item["id"] == target), None)
    if item is None:
        return {"error": "unknown_target"}
    args = arguments if arguments is not None else {}
    candidate.pop("results", None)
    if error := edit(candidate, item, deepcopy(args)):
        return {"error": error}
    if issues := errors(candidate):
        return {"error": "invalid_candidate", "issues": issues}
    return {"document": candidate, "change": {
        "parent": parent, "rule": rule, "target": target, "arguments": deepcopy(args),
    }}


def generate_changes(
    document: dict[str, Any], proposals: Sequence[dict[str, Any]], *,
    parent: str, limit: int = MAX_CANDIDATES,
) -> dict[str, Any]:
    """Keep distinct changed structures in proposal order and report skipped work."""
    if type(limit) is not int or not 1 <= limit <= MAX_CANDIDATES:
        return {"error": "invalid_limit"}
    candidates = []
    skipped = []
    seen = []
    for index, request in enumerate(proposals):
        if len(candidates) == limit:
            return {"candidates": candidates, "skipped": skipped, "limit_reached": True,
                    "unprocessed": len(proposals) - index}
        result = apply_change(document, request.get("rule"), request.get("target"),
                              parent=parent, arguments=request.get("arguments"))
        if "error" in result:
            skipped.append({"index": index, **result})
            continue
        if not seen:
            seen.append(_graph(load(document)))
        graph = _graph(load(result["document"]))
        try:
            duplicate = any(_matches(prior, graph) for prior in seen)
        except StructureComparisonLimit:
            skipped.append({"index": index, "error": "structure_comparison_limit"})
            continue
        if duplicate:
            skipped.append({"index": index, "error": "duplicate_structure"})
            continue
        seen.append(graph)
        candidates.append(result)
    return {"candidates": candidates, "skipped": skipped, "limit_reached": len(candidates) == limit,
            "unprocessed": 0}
