"""Douglas's levels 2–4 for a single continuous vapor/liquid reactor.

See Douglas (1988), *Conceptual Design of Chemical Processes*, §§5.1, 6.1
and 7.1, and D986. This is a structural screen with sharp liquid cuts.
"""

from collections import Counter
from math import fsum, isclose
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

from ..adapter import Severity
from ..models import Component, StreamState, Thermo

Positive = Annotated[FiniteFloat, Field(gt=0)]
OpenFraction = Annotated[FiniteFloat, Field(gt=0, lt=1)]
Role = Literal["reactant", "product", "byproduct", "impurity"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _Role(_Input):
    role: Role
    light: bool
    valuable: bool


class _Reaction(_Input):
    key: str
    conversion: OpenFraction
    stoichiometry: dict[str, FiniteFloat]
    reversible: bool = False


class _Request(_Input):
    components: list[Component] = Field(min_length=4, max_length=12)
    roles: dict[str, _Role]
    thermo: Thermo
    gas_feed: StreamState
    liquid_feed: StreamState
    reactions: list[_Reaction] = Field(min_length=1, max_length=2)
    reactor_temperature: Positive
    reactor_pressure: Positive
    separator_temperature: Positive
    separator_pressure: Positive
    purge_fraction: OpenFraction
    compressor_efficiency: Annotated[FiniteFloat, Field(gt=0, le=1)]
    pump_efficiency: Annotated[FiniteFloat, Field(gt=0, le=1)]
    phase_split: Literal["flash", "sharp"] = "flash"


def _error(code, reason):
    return {"ok": False, "issues": [{"severity": "error", "code": code, "reason": reason}],
            "candidates": []}


def _feed(state, allowed, components):
    z = state.mole_fractions or {}
    quantities = ((state.temperature, "K"), (state.pressure, "Pa"), (state.molar_flow, "mol/s"))
    return (all(q is not None and q.unit == unit and 0 < q.value < float("inf") for q, unit in quantities)
            and not state.solids and state.vapor_fraction is None
            and set(z).issubset(components) and all(c in allowed or x == 0 for c, x in z.items())
            and isclose(fsum(z.values()), 1, rel_tol=0, abs_tol=1e-9))


def _chemistry(req, light, liquid):
    """Check the chemistry and exits before constructing a recycle."""
    from chemicals.elements import nested_formula_parser
    from chemicals.identifiers import search_chemical

    roles = req.roles
    primary = req.reactions[0]
    product = next(c for c in roles if roles[c].role == "product")
    gas_keys = [c for c in light if roles[c].role == "reactant"]
    liquid_keys = [c for c in liquid if roles[c].role == "reactant"]
    if len(gas_keys) != 1 or liquid_keys != [primary.key] or primary.reversible:
        return "Supply one light reactant and one condensable conversion key in an irreversible primary reaction."
    gas = gas_keys[0]
    if not roles[gas].valuable or not roles[primary.key].valuable:
        return "Both reactants must be designated valuable for recovery."
    if any(roles[c].valuable for c in light if c != gas):
        return "Valuable light co-products or impurities require a separate recovery system."
    if not any(roles[c].role in ("impurity", "byproduct") for c in light):
        return "The gas recycle and purge screen needs a light impurity or by-product."
    if product not in liquid:
        return "The primary product must be condensable."
    if any(roles[c].role == "impurity" for c in liquid):
        return "Condensable feed impurities require a separate routing decision."

    if not _feed(req.gas_feed, light, roles) or not _feed(req.liquid_feed, {primary.key}, roles):
        return "Supply a light gas feed and a pure liquid conversion-key feed with explicit SI states."
    nu = primary.stoichiometry
    if ({c for c, v in nu.items() if v < 0} != {gas, primary.key}
            or nu.get(product, 0) <= 0
            or any(c not in roles or roles[c].role not in ("product", "byproduct")
                   for c, v in nu.items() if v > 0)):
        return "The primary reaction must consume the two reactants and produce the primary product and optional by-products."
    produced = {c for c, v in nu.items() if v > 0}
    if len(req.reactions) == 2:
        secondary = req.reactions[1]
        side = secondary.stoichiometry
        if (secondary.key != product or {c for c, v in side.items() if v < 0} != {product}
                or any(c != gas and (c not in roles or roles[c].role != "byproduct")
                       for c, v in side.items() if v > 0)
                or not any(c in liquid and roles[c].role == "byproduct" and side.get(c, 0) > 0
                           for c in liquid)):
            return "The secondary reaction must convert primary product to a condensable by-product, with optional light production."
        produced.update(c for c, v in side.items() if v > 0)
    if any(c not in produced for c in roles if roles[c].role == "byproduct"):
        return "Every declared by-product must be formed in one of the reactions."
    if not any(c in produced or req.gas_feed.mole_fractions.get(c, 0) > 0 for c in light if c != gas):
        return "The light bleed must have a positive impurity or by-product load."

    gas_in = req.gas_feed.molar_flow.value * req.gas_feed.mole_fractions.get(gas, 0)
    gas_demand = req.liquid_feed.molar_flow.value * nu[gas] / nu[primary.key]
    if gas_in <= gas_demand:
        return "Fresh light reactant must exceed the stoichiometric demand of the fresh conversion-key feed."

    try:
        atoms = {c.id: nested_formula_parser(search_chemical(c.cas).formula) for c in req.components}
    except (ValueError, TypeError):
        return "All components need recognized CAS identifiers and molecular formulas."
    for reaction in req.reactions:
        if any(c not in atoms or v == 0 for c, v in reaction.stoichiometry.items()):
            return "Use declared component IDs and nonzero stoichiometric coefficients."
        net = Counter()
        for component, coefficient in reaction.stoichiometry.items():
            for element, count in atoms[component].items():
                net[element] += coefficient * count
        if any(abs(value) > 1e-9 * max(map(abs, reaction.stoichiometry.values())) for value in net.values()):
            return "Every reaction must conserve each element."
    return None


def _q(value, unit):
    return {"value": value, "unit": unit}


def _document(req, light, liquid, cut):
    units, streams = [], []

    def unit(uid, kind, specs=None, options=None, label=None):
        units.append({"id": uid, "type": kind, "label": label or uid,
                      "specs": specs or {}, "options": options or {}})

    def connect(source, dest, inlet="in", state=None):
        uid, outlet = source
        stream = {"id": f"{uid}-{outlet}", "from": {"unit": uid, "port": outlet},
                  "to": {"unit": dest, "port": inlet}}
        if state is not None:
            stream["state"] = state.model_dump(exclude_none=True)
        streams.append(stream)

    def product(source, uid, label=None):
        unit(uid, "product", label=label)
        connect(source, uid)

    def restore(source, uid, pressure, gas, state=None):
        if pressure == req.reactor_pressure:
            return source, state
        kind = "compressor" if gas else "pump"
        efficiency = req.compressor_efficiency if gas else req.pump_efficiency
        unit(uid, kind, {"pressure": _q(req.reactor_pressure, "Pa"), "efficiency": _q(efficiency, "1")})
        connect(source, uid, state=state)
        return (uid, "out"), None

    def sharp(uid, source, top):
        unit(uid, "component_splitter", options={"recoveries": dict.fromkeys(top, 1.0)})
        connect(source, uid)
        return (uid, "top"), (uid, "bottom")

    unit("Mixer", "mixer")
    for idx, (uid, state, gas) in enumerate(
        (("GasFeed", req.gas_feed, True), ("LiquidFeed", req.liquid_feed, False)), start=1
    ):
        unit(uid, "feed")
        source, feed_state = restore((uid, "out"), uid + "Pressure", state.pressure.value, gas, state)
        connect(source, "Mixer", f"in{idx}", feed_state)

    unit("Preheater", "heater", {"temperature": _q(req.reactor_temperature, "K")})
    connect(("Mixer", "out"), "Preheater")
    unit("Reactor", "conversion_reactor", {"temperature": _q(req.reactor_temperature, "K")},
         {"reactions": [r.model_dump(exclude={"reversible"}) for r in req.reactions]})
    connect(("Preheater", "out"), "Reactor")
    unit("Cooler", "heater", {"temperature": _q(req.separator_temperature, "K"),
                             "pressure": _q(req.separator_pressure, "Pa")})
    connect(("Reactor", "out"), "Cooler")
    cooled = ("Cooler", "out")
    if req.phase_split == "flash":
        unit("PhaseSplit", "flash", {"temperature": _q(req.separator_temperature, "K"),
                                    "pressure_drop": _q(0, "Pa")})
        connect(cooled, "PhaseSplit")
        gas, bottoms = ("PhaseSplit", "vapor"), ("PhaseSplit", "liquid")
        light_ends, bottoms = sharp("Stabilizer", bottoms, light)
        product(light_ends, "LightEnds")
    else:
        gas, bottoms = sharp("PhaseSplit", cooled, light)

    unit("Bleed", "splitter", {"split_out1": _q(req.purge_fraction, "1")})
    connect(gas, "Bleed")
    product(("Bleed", "out1"), "Purge")
    recycle, _ = restore(("Bleed", "out2"), "GasReturn", req.separator_pressure, True)
    connect(recycle, "Mixer", "in3")

    left, right = sharp("LiquidCut1", bottoms, liquid[:cut])
    outlets = [(liquid[:cut], left), (liquid[cut:], right)]
    for index, (group, source) in enumerate(outlets):
        if len(group) == 2:
            top, bottom = sharp("LiquidCut2", source, group[:1])
            outlets[index:index + 1] = [(group[:1], top), (group[1:], bottom)]
            break
    for (component,), source in outlets:
        role = req.roles[component].role
        if role == "reactant":
            recycle, _ = restore(source, "LiquidReturn", req.separator_pressure, False)
            connect(recycle, "Mixer", "in4")
        else:
            uid = "PrimaryProduct" if role == "product" else "Byproduct"
            product(source, uid, component)

    return {"format": "opd-flowsheet", "version": "0.1", "name": "Reaction recycle screen",
            "components": [c.model_dump(exclude_none=True) for c in req.components],
            "thermo": req.thermo.model_dump(exclude_none=True),
            "units": units, "streams": streams}


def generate_recycle_candidates(request: dict[str, Any]) -> dict[str, Any]:
    """Return structurally valid OPD candidates or a specific refusal."""
    from ..adapters.reference import ReferenceAdapter

    try:
        req = _Request.model_validate(request)
    except ValidationError as exc:
        issue = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(map(str, issue["loc"])) or "request"
        return _error("invalid_recycle_request", f"{field}: {issue['msg']}")

    ordered = [c.id for c in req.components]
    if (len(set(ordered)) != len(ordered) or set(ordered) != set(req.roles)
            or any(c.cas is None for c in req.components)
            or len({c.cas for c in req.components}) != len(ordered)):
        return _error("invalid_recycle_components", "Use unique CAS components and one role per component.")
    light = [c for c in ordered if req.roles[c].light]
    liquid = [c for c in ordered if not req.roles[c].light]
    kinds = Counter(r.role for r in req.roles.values())
    if (ordered != light + liquid or len(light) < 2 or not 2 <= len(liquid) <= 3
            or kinds["product"] != 1 or kinds["reactant"] != 2
            or sum(req.roles[c].role == "byproduct" for c in liquid) > 1):
        return _error("unsupported_recycle_structure", "Supply boiling-ordered light and condensable groups with one product, two reactants and at most one condensable by-product.")
    if (req.thermo.package not in ("PR", "SRK")
            or req.separator_temperature >= req.reactor_temperature
            or req.separator_pressure > req.reactor_pressure
            or any(s.pressure is not None and s.pressure.value > req.reactor_pressure
                   for s in (req.gas_feed, req.liquid_feed))):
        return _error("unsupported_recycle_conditions", "Use PR or SRK, a colder separator and feed and separator pressures at or below reactor pressure.")
    if reason := _chemistry(req, light, liquid):
        return _error("unsupported_recycle_chemistry", reason)

    adapter = ReferenceAdapter()
    candidates = []
    for cut in range(1, len(liquid)):
        candidate_id = "direct" if cut == 1 else "indirect"
        document = _document(req, light, liquid, cut)
        errors = sorted({i.code for i in adapter.validate(document) if i.severity is Severity.ERROR})
        if errors:
            return _error("invalid_recycle_document", ", ".join(errors))
        byproducts = [c for c in liquid if req.roles[c].role == "byproduct"]
        candidates.append({
            "id": candidate_id,
            "validation": "not validated",
            "document": document,
            "decisions": {
                "gas_recycle": light.copy(),
                "purge_fraction": req.purge_fraction,
                "liquid_recycle": [req.reactions[0].key],
                "recycle_count": 2,
                "removed_condensable_byproducts": byproducts,
                "excess_reactant": next(c for c in light if req.roles[c].role == "reactant"),
                "phase_split": req.phase_split,
                "first_liquid_cut": [liquid[:cut], liquid[cut:]],
            },
            "reasons": [
                "Recycle unreacted light reactant and bleed light impurities and by-products (Douglas §5.1).",
                "Return the valuable unconverted liquid reactant in its own phase group (Douglas §6.1).",
                "Remove condensable by-product. Reversible by-product return needs a net equilibrium model (Douglas §5.1)."
                if byproducts else "Send the condensable primary product to its own outlet (Douglas §5.1).",
                "Fresh light reactant supplies a stoichiometric excess. Its recycle ratio follows from the specified feeds and bleed (Douglas §6.2).",
                "Cool and flash the reactor effluent before the liquid cuts (Douglas §7.1)."
                if req.phase_split == "flash" else "Use the perfect phase split approximation for the material screen (Douglas §7.1).",
                "Split the condensables into contiguous boiling-order groups using sharp material cuts (Douglas §7.3).",
            ],
        })
    return {"ok": True, "issues": [], "candidates": candidates}
