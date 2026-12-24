"""Stream exergy of a solved OPD document (T251), in molar SI units.

Physical exergy is (H - H0) - T0*(S - S0), with the same composition flashed
at T0, P0 using the document's property package. Use reported H and S where
available so a saturated stream keeps its solved phase split.

Chemical exergy uses mu_i = Gf_i + R*T0*ln(f_i/1 bar) with the component
fugacity from the same dead-state flash (Smith, Van Ness & Abbott,
Introduction to Chemical Engineering Thermodynamics, ch. 14). The IDEAL
package gives f_i = x_i*Psat_i in a liquid and f_i = y_i*P0 in a gas.
IAPWS97 uses Psat at T0 for liquid water, neglecting the liquid pressure
correction, and approximates vapour fugacity by its pressure.

Balance one mole of each CHON component against CO2, H2O, N2 and O2. The
reported chemical_components values are per mole of that component and
subtract the signed reference gas potentials at their partial pressures.
The mixture value is their mole-fraction-weighted sum. The engine's
corrected Gfgs at 298.15 K and 1 bar are held fixed within 10 K of 298.15 K.

Request keys: T0 (298.15 K), P0 (101325 Pa), relative_humidity (fraction,
0.5), dry_air_mole_fractions (complete dry composition of N2, O2, CO2 and
optional Ar). The rounded dry composition is from NASA's Earth Fact Sheet
(https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html). The humidity
default uses the upper end of the US EPA's preferred 30-50% indoor range
(https://www.epa.gov/mold/brief-guide-mold-moisture-and-your-home). Water
partial pressure is RH times IAPWS-IF97 saturation pressure (chemicals).

Kinetic and potential energy are omitted. Unknown elements (except the
reference Ar), missing formation data, unavailable fugacities and required
absent reference gases leave chemical and total values null. Empty streams
have zero rates and undefined molar values.

The steady-flow exergy balance (Moran et al., Fundamentals of Engineering
Thermodynamics, ch. 7) uses stream exergy in minus out plus signed shaft work
and sum(Q*(1 - T0/T)) to calculate destruction. Heat and work are positive
into the process. Each duty crosses the boundary at its utility: use the
logarithmic mean of its supply and return temperatures (constant heat
capacity for sensible heat, saturation temperature for isothermal heat).
Internal exchanger duties cancel. Negative destruction is reported as
calculated, including when supplied states or temperatures are inconsistent.

Additional request keys for exergy_balance: approach, utilities and
assignments as in utilities.py; heat_temperatures maps unit IDs to K, or to
maps of duty result names to K (e.g. separate condenser and reboiler values).
outlets maps product unit IDs to "product" (default) or "loss". Exported
shaft work counts as product, and exported heat exergy as loss. Efficiency
is products / exergy_in for positive exergy_in. The residual is exergy_in
minus products, losses and destruction. It uses independently summed plant
boundary terms and unit destructions. Missing terms propagate as null.

With missing chemical data, physical exergy suffices for destruction only
if a nonreacting unit preserves the molar rate of each stream composition.
Component balances alone would miss changes in the exergy of mixing. Plant
totals use full boundary rates where available, or a physical basis when
boundary chemical data are missing and every unit passes that same check.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from chemicals.iapws import Psat_IAPWS
from thermo import ChemicalConstantsPackage

from .adapter import Issue, Severity, Target
from .adapters import formation
from .adapters.balance import _HEAT, _REACTORS
from .adapters.equilibrium import P_REF, R_GAS
from .adapters.reference import _ZERO_FLOW, _PureResult, _State, _stream_phases, _Thermo
from .diagrams import DiagramError
from .models import FRACTION_TOLERANCE, check_references, load
from .runtime import _issue_dict
from .safety import _flash
from .utilities import _NEGLIGIBLE, _calculate as _utilities, _q

_DRY_AIR = {"N2": 0.7808, "O2": 0.2095, "CO2": 0.0004, "Ar": 0.0093}
_CAS = {"N2": "7727-37-9", "O2": "7782-44-7", "CO2": "124-38-9",
        "H2O": "7732-18-5", "Ar": "7440-37-1"}
_SPECIES = {cas: gas for gas, cas in _CAS.items()}
_SHAFT_UNITS = {"pump", "compressor", "polytropic_compressor", "multistage_compressor", "expander"}
_DISTILLATION = {"shortcut_column", "distillation_column"}


def _number(value: Any, spec: str, low: float | None = None, high: float | None = None,
            *, target: str = "exergy", positive: bool = False) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or (low is not None and value < low) or (high is not None and value > high)
            or (positive and value <= 0)):
        raise DiagramError("out_of_range", target=target, spec=spec, min=low, max=high)
    return float(value)


def _fractions(values: dict[str, Any], keys: Iterable[str], target: str) -> dict[str, float]:
    xs = {key: _number(values.get(key, 0), key, 0, 1, target=target) for key in keys}
    total = math.fsum(xs.values())
    if abs(total - 1) > FRACTION_TOLERANCE:
        raise DiagramError("fractions_not_normalized", target=target, sum=total)
    return {key: x / total for key, x in xs.items()}


def _environment(request: dict[str, Any]) -> dict[str, Any]:
    ref = formation.T_REF
    T0 = _number(request.get("T0", ref), "T0", ref - 10, ref + 10)
    P0 = _number(request.get("P0", 101325), "P0", 0, positive=True)
    rh = _number(request.get("relative_humidity", 0.5), "relative_humidity", 0, 1)
    dry = request.get("dry_air_mole_fractions", _DRY_AIR)
    if (not isinstance(dry, dict) or dry.keys() - _DRY_AIR.keys()
            or not {"N2", "O2", "CO2"} <= dry.keys()):
        raise DiagramError("invalid_option", target="exergy", option="dry_air_mole_fractions")
    dry = _fractions(dry, dry, "dry_air_mole_fractions")
    for gas in ("N2", "O2", "CO2"):
        _number(dry[gas], gas, 0, 1, target="dry_air_mole_fractions", positive=True)
    water = rh * Psat_IAPWS(T0)
    if water >= P0:
        raise DiagramError("out_of_range", target="exergy", spec="P0", min=water, max=None)
    partial = {gas: y * (P0 - water) for gas, y in dry.items()}
    partial["H2O"] = water
    return {"T0": T0, "P0": P0, "relative_humidity": rh,
            "dry_air_mole_fractions": dry, "partial_pressures": partial}


def _chemical_offsets(th: _Thermo, env: dict[str, Any]) -> dict[str, float]:
    """Component standard Gibbs energies minus their signed environmental potentials."""
    RT = R_GAS * env["T0"]
    log_p_ref = math.log(P_REF)
    pressure_terms = {gas: RT * (math.log(p) - log_p_ref)
                      for gas, p in env["partial_pressures"].items() if p > 0}
    cas_refs = [_CAS["CO2"], _CAS["H2O"]]
    refs, _ = ChemicalConstantsPackage.from_IDs(cas_refs)
    formation.correct(refs, cas_refs)
    g_ref = dict(zip(("CO2", "H2O"), refs.Gfgs))
    g_ref.update(N2=0.0, O2=0.0)  # standard elemental reference states
    mu_ref = {gas: g + pressure_terms[gas]
              for gas, g in g_ref.items() if gas in pressure_terms and g is not None}
    offsets: dict[str, float] = {}
    for cid, cas, atoms, g in zip(th.ids, th.cas, th.constants.atomss, th.constants.Gfgs):
        gas = _SPECIES.get(cas)
        if gas:
            if gas in pressure_terms:
                offsets[cid] = -pressure_terms[gas]
        elif atoms and not atoms.keys() - {"C", "H", "O", "N"} and g is not None and math.isfinite(g):
            c, h, o, n = (atoms.get(atom, 0) for atom in "CHON")
            products = {"CO2": c, "H2O": h / 2, "O2": o / 2 - c - h / 4, "N2": n / 2}
            if all(ref in mu_ref for ref, coeff in products.items() if coeff):
                value = g - math.fsum(coeff * mu_ref[ref] for ref, coeff in products.items() if coeff)
                if math.isfinite(value):
                    offsets[cid] = value
    return offsets


def _chemical_components(th: _Thermo, dead: Any, xs: dict[str, float],
                         offsets: dict[str, float]) -> dict[str, Any]:
    active: dict[str, Any] = {c: None for c, x in xs.items() if x > 0}
    if th.package == "IAPWS97":
        fugacity = Psat_IAPWS(dead.T) if dead.liquid0 is not None else dead.P
        fugacities = {th.ids[0]: fugacity}
    else:
        fugacities = {}
        # _PureResult delegates phases to the underlying one-component flash.
        ids = active if isinstance(dead, _PureResult) else th.ids
        for phase in dead.phases:
            try:
                fs = phase.fugacities()
            except Exception:  # another equilibrium phase may provide the fugacity
                continue
            for cid, x, f in zip(ids, phase.zs, fs):
                if cid in offsets and x > 0 and f is not None and f > 0 and math.isfinite(f):
                    fugacities.setdefault(cid, f)
            if (active.keys() & offsets.keys()) <= fugacities.keys():
                break
    RT = R_GAS * dead.T
    for cid in active.keys() & offsets.keys() & fugacities.keys():
        value = offsets[cid] + RT * (math.log(fugacities[cid]) - math.log(P_REF))
        if math.isfinite(value):
            active[cid] = _q(value, "J/mol")
    return active


def _quantity(state: dict[str, Any], key: str, unit: str, sid: str, **bounds: Any) -> float:
    q = state.get(key)
    if not isinstance(q, dict) or "value" not in q:
        raise DiagramError("missing_spec", target=sid, spec=key)
    if q.get("unit") != unit:
        raise DiagramError("non_si_unit", target=sid, spec=key, unit=str(q.get("unit")), expected=unit)
    return _number(q["value"], key, target=sid, **bounds)


def _physical(th: _Thermo, state: dict[str, Any], zs: list[float], dead: Any, sid: str) -> float:
    T = _quantity(state, "temperature", "K", sid, low=0, positive=True)
    P = _quantity(state, "pressure", "Pa", sid, low=0, positive=True)
    H = _quantity(state, "molar_enthalpy", "J/mol", sid) if "molar_enthalpy" in state else None
    S = _quantity(state, "molar_entropy", "J/(mol*K)", sid) if "molar_entropy" in state else None
    at_dead_conditions = T == dead.T and P == dead.P
    if S is None and H is not None and at_dead_conditions and H == dead.H():
        S = dead.S()
    elif S is None and H is not None:
        vf = _quantity(state, "vapor_fraction", "1", sid, low=0, high=1) if "vapor_fraction" in state else None
        current = _stream_phases(th, _State(T, P, state["molar_flow"]["value"], zs, H, vf))
        if current is None:
            raise DiagramError("diagram_no_equilibrium")
        S = current.S()
    elif H is None:
        current = dead if at_dead_conditions else _flash(th, zs, T=T, P=P)
        H = current.H()
        if S is None:
            S = current.S()
    return _number((H - dead.H()) - dead.T * (S - dead.S()), "physical", target=sid)


def exergy(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return the environment and per-stream exergy rates (W) and molar values (J/mol)."""
    stream_id = None
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="exergy", option="request")
        if not isinstance(doc, dict):
            raise DiagramError("invalid_document", where="exergy", detail="Expected a document object")
        results = doc.get("results")
        if (not isinstance(results, dict) or results.get("converged") is not True
                or not isinstance(results.get("streams"), dict) or not results["streams"]):
            raise DiagramError("utilities_need_results")
        env = _environment(request)
        fs = load({"name": doc.get("name", "Exergy"), "components": doc.get("components"),
                   "thermo": doc.get("thermo"), "units": [], "streams": []})
        th = _Thermo(fs)
        offsets = _chemical_offsets(th, env)
        names = {c.id: c.name for c in fs.components}
        streams: dict[str, Any] = {}
        issues = list(th.issues)
        for sid, state in results["streams"].items():
            if not isinstance(sid, str) or not isinstance(state, dict):
                raise DiagramError("invalid_document", where="results.streams", detail="Expected stream results")
            stream_id = sid
            flow = _quantity(state, "molar_flow", "mol/s", sid, low=0)
            composition = state.get("mole_fractions")
            missing = []
            components = {}
            physical = chemical = None
            empty = flow <= _ZERO_FLOW and composition is None
            if not empty:
                if not isinstance(composition, dict):
                    raise DiagramError("missing_spec", target=sid, spec="mole_fractions")
                unknown = composition.keys() - names.keys()
                if unknown:
                    raise DiagramError("unknown_component", target=sid, components=sorted(map(str, unknown)))
                xs = _fractions(composition, th.ids, sid)
                zs = list(xs.values())
                dead = _flash(th, zs, T=env["T0"], P=env["P0"])
                physical = _physical(th, state, zs, dead, sid)
                components = _chemical_components(th, dead, xs, offsets)
                missing = [names[c] for c, value in components.items() if value is None]
                if missing:
                    code = "unknown_component_data"
                    issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("stream", sid),
                                        {"detail": ", ".join(missing)}))
                else:
                    chemical = math.fsum(xs[c] * value["value"] for c, value in components.items())
            total = physical + chemical if chemical is not None else None
            parts = {"physical": physical, "chemical": chemical, "total": total}
            streams[sid] = {"chemical_components": components, "missing_components": missing}
            for part, value in parts.items():
                rate = 0.0 if empty else None
                if value is not None:
                    _number(value, part, target=sid)
                    rate = _number(value * flow, part, target=sid)
                streams[sid][part] = {"molar": _q(value, "J/mol") if value is not None else None,
                                      "flow": _q(rate, "W") if rate is not None else None}
        return {"ok": True, "environment": env, "streams": streams, "issues": [_issue_dict(i) for i in issues]}
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except Exception as exc:  # bad property data or failed thermodynamic property evaluation
        code, params = "calculation_failed", {"target": stream_id or "exergy", "detail": str(exc)}
    target = Target("stream", stream_id) if stream_id is not None else None
    issue = Issue(Severity.ERROR, code, f"issues.{code}", target, params)
    return {"ok": False, "environment": None, "streams": {}, "issues": [_issue_dict(issue)]}


def _sum_rates(values: Iterable[float | None]) -> float | None:
    rates = list(values)
    return None if None in rates else _number(math.fsum(rates), "exergy rate")


def _rate(value: float | None) -> dict[str, Any] | None:
    return None if value is None else _q(value, "W")


def _preserves_composition(inlets: list[str], outlets: list[str], states: dict[str, Any]) -> bool:
    # Group both sides by composition so mixing and separation cannot hide behind
    # a component balance, and independent sides of an exchanger can both cancel.
    groups: list[tuple[dict[str, float], list[float], list[float]]] = []
    for side, sids in enumerate((inlets, outlets), start=1):
        for sid in sids:
            state = states[sid]
            flow = state["molar_flow"]["value"]
            if not flow or (flow <= _ZERO_FLOW and state.get("mole_fractions") is None):
                continue
            xs = state["mole_fractions"]
            for group in groups:
                ys = group[0]
                if all(abs(xs.get(c, 0) - ys.get(c, 0)) <= 1e-12 for c in xs.keys() | ys.keys()):
                    break
            else:
                group = (xs, [], [])
                groups.append(group)
            group[side].append(flow)
    return all(math.isclose(math.fsum(a), math.fsum(b), rel_tol=1e-9) for _, a, b in groups)


def _transfers(
    doc: dict[str, Any], process: dict[str, Any], request: dict[str, Any], T0: float,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, float], list[dict[str, Any]]]:
    overrides = request.get("heat_temperatures", {})
    if not isinstance(overrides, dict) or overrides.keys() - process.keys():
        raise DiagramError("invalid_option", target="exergy", option="heat_temperatures")
    temperatures = {}
    for uid, entry in overrides.items():
        specs = entry if isinstance(entry, dict) else dict.fromkeys(_HEAT, entry)
        if specs.keys() - _HEAT.keys():
            raise DiagramError("invalid_option", target=uid, option="heat_temperatures")
        temperatures.update({(uid, name): _number(T, "heat_temperatures", 0, target=uid, positive=True)
                             for name, T in specs.items()})

    fields = ("approach", "utilities", "assignments")
    options = {key: request[key] for key in fields if key in request}
    for field in ("utilities", "assignments"):
        entries = options.get(field, {})
        if not isinstance(entries, dict) or any(not isinstance(key, str) for key in entries):
            raise DiagramError("invalid_option", target="exergy", option=field)
    if any(not isinstance(value, str) for value in options.get("assignments", {}).values()):
        raise DiagramError("invalid_option", target="exergy", option="assignments")

    results = doc["results"].get("units", {})
    if not isinstance(results, dict):
        raise DiagramError("invalid_document", where="results.units", detail="Expected unit results")
    selection, duties, work = {}, {}, {}
    for uid, u in process.items():
        reported = results.get(uid, {})
        if not isinstance(reported, dict):
            raise DiagramError("invalid_document", where="results.units", detail=f"Expected results for {uid}")
        names = _HEAT.keys() if u.type != "heat_exchanger" else ()
        loads = {name: _quantity(reported, name, "W", uid) for name in (*names, "power") if name in reported}
        required = ()
        if u.type in _DISTILLATION:
            required = ("condenser_duty", "reboiler_duty")
        elif u.type in _SHAFT_UNITS:
            required = ("power",)
        elif u.type in ("heater", "flash"):
            required = ("duty",)
        for name in required:
            if name not in loads:
                raise DiagramError("missing_spec", target=uid, spec=name)
        work[uid] = loads.get("power", 0.0) * (-1 if u.type == "expander" else 1)
        # The adiabatic flash solver can report a small numerical duty residual.
        spec = u.specs.get("duty")
        if (u.type in ("flash", "three_phase_flash") and spec is not None and spec.value == 0
                and abs(loads.get("duty", 0)) <= _NEGLIGIBLE):
            loads.pop("duty", None)
        if loads.get("intercooling_duty", 0) < 0:
            raise DiagramError("out_of_range", target=uid, spec="intercooling_duty", min=0, max=None)
        if loads.get("intercooling_duty") and "intercool_temperature" in u.specs:
            _number(u.specs["intercool_temperature"].value, "intercool_temperature", 0, target=uid, positive=True)
        duties[uid] = {name: value * _HEAT[name] for name, value in loads.items() if name in _HEAT and value}
        # Selection depends on temperature and price per joule. Bypass the utility
        # cost cutoff for small loads while keeping their actual rates in the balance.
        selection[uid] = {name: _q(math.copysign(2 * _NEGLIGIBLE, value), "W")
                          for name, value in loads.items() if value}

    utility_doc = {**doc, "results": {**doc["results"], "units": selection or {u["id"]: {} for u in doc["units"]}}}
    supply = _utilities(utility_doc, options)
    choices = {(row["unit"], row["result"]): row["utility"] for row in supply["loads"]}
    overridden = {f"{uid}/{name}" for uid, name in temperatures}
    issues = [_issue_dict(i) for i in supply["issues"] if i.params.get("load") not in overridden]
    heat: dict[str, list[dict[str, Any]]] = {}
    for uid, unit_duties in duties.items():
        heat[uid] = []
        for name, duty in unit_duties.items():
            T = temperatures.get((uid, name))
            utility = choices.get((uid, name)) if T is None else None
            if utility is not None:
                entry = supply["catalogue"][utility]
                low, high = sorted(entry[key]["value"] for key in ("supply_temperature", "return_temperature"))
                T = low if low == high else (high - low) / math.log1p((high - low) / low)
            rate = None if T is None else _number(duty * (1 - T0 / T), "heat", target=uid)
            heat[uid].append({"result": name, "utility": utility, "duty": _q(duty, "W"),
                              "temperature": None if T is None else _q(T, "K"), "exergy": _rate(rate)})
    return heat, work, issues


def exergy_balance(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return the signed steady-flow exergy balance of each process unit and the plant."""
    stream_exergy = exergy(doc, request)
    issues = stream_exergy["issues"]
    empty = {"ok": False, "complete": False, "environment": None, "units": {}, "outlets": {}, "totals": {}}
    if not stream_exergy["ok"]:
        return {**empty, "issues": issues}
    try:
        fs = load({key: value for key, value in doc.items() if key != "results"})
        references = check_references(fs)
        if references:
            return {**empty, "issues": issues + [_issue_dict(i) for i in references]}
        kinds = {u.id: u.type for u in fs.units}
        process = {u.id: u for u in fs.units if u.type not in ("feed", "product")}
        fates = request.get("outlets", {})
        if not isinstance(fates, dict) or any(kinds.get(u) != "product" or fate not in ("product", "loss")
                                             for u, fate in fates.items()):
            raise DiagramError("invalid_option", target="exergy", option="outlets")
        streams = stream_exergy["streams"]
        states = doc["results"]["streams"]
        incoming: dict[str, list[str]] = {uid: [] for uid in kinds}
        outgoing: dict[str, list[str]] = {uid: [] for uid in kinds}
        feeds, outlets = [], {}
        for s in fs.streams:
            start, end = s.from_.unit, s.to.unit
            if s.id not in streams:
                raise DiagramError("missing_spec", target=s.id, spec="stream results")
            if states[s.id].get("temperature") is not None:
                _quantity(states[s.id], "temperature", "K", s.id, low=0, positive=True)
            if kinds[start] == "product" or kinds[end] == "feed":
                raise DiagramError("invalid_document", where="streams", detail=f"Invalid boundary on {s.id}")
            incoming[end].append(s.id)
            outgoing[start].append(s.id)
            if kinds[start] == "feed":
                feeds.append(s.id)
            if kinds[end] == "product":
                outlets[s.id] = {"unit": end, "fate": fates.get(end, "product")}

        def rate(sid: str, basis: str) -> float | None:
            if states[sid]["molar_flow"]["value"] == 0:
                return 0.0
            value = streams[sid][basis]["flow"]
            return None if value is None else value["value"]

        environment = stream_exergy["environment"]
        heat, work, utility_issues = _transfers(doc, process, request, environment["T0"])
        issues += utility_issues
        units, destruction, heat_rates = {}, [], []
        preserves = True
        for uid, unit in process.items():
            ins, outs = incoming[uid], outgoing[uid]
            unchanged = unit.type not in _REACTORS and _preserves_composition(ins, outs, states)
            preserves = preserves and unchanged
            basis = "total"
            if any(rate(sid, basis) is None for sid in ins + outs) and unchanged:
                basis = "physical"
            stream_in = _sum_rates(rate(sid, basis) for sid in ins)
            stream_out = _sum_rates(rate(sid, basis) for sid in outs)
            transfers = [None if row["exergy"] is None else row["exergy"]["value"] for row in heat[uid]]
            heat_rates.extend(transfers)
            heat_in = _sum_rates(transfers)
            destroyed = _sum_rates((stream_in, None if stream_out is None else -stream_out, work[uid], heat_in))
            destruction.append(destroyed)
            units[uid] = {"basis": basis, "complete": destroyed is not None, "stream_in": _rate(stream_in),
                          "stream_out": _rate(stream_out), "work": _rate(work[uid]), "heat": _rate(heat_in),
                          "heat_transfers": heat[uid], "destruction": _rate(destroyed)}

        basis = "physical" if preserves and any(rate(s, "total") is None for s in [*feeds, *outlets]) else "total"
        for sid, outlet in outlets.items():
            outlet["exergy"] = _rate(rate(sid, basis))
        heat_input = _sum_rates(None if x is None else max(0.0, x) for x in heat_rates)
        heat_loss = _sum_rates(None if x is None else max(0.0, -x) for x in heat_rates)
        exergy_in = _sum_rates([*(rate(s, basis) for s in feeds), heat_input, *(max(0.0, w) for w in work.values())])
        products = _sum_rates([*(rate(s, basis) for s, o in outlets.items() if o["fate"] == "product"),
                               *(max(0.0, -w) for w in work.values())])
        losses = _sum_rates([*(rate(s, basis) for s, o in outlets.items() if o["fate"] == "loss"), heat_loss])
        destroyed = _sum_rates(destruction)
        residual = _sum_rates((exergy_in, *(-v if v is not None else None for v in (products, losses, destroyed))))
        efficiency = (_number(products / exergy_in, "efficiency")
                      if exergy_in is not None and exergy_in > 0 and products is not None else None)
        return {"ok": True, "complete": residual is not None, "environment": environment, "units": units,
                "outlets": outlets, "issues": issues,
                "totals": {"basis": basis, "exergy_in": _rate(exergy_in), "products": _rate(products),
                           "losses": _rate(losses), "destruction": _rate(destroyed), "residual": _rate(residual),
                           "efficiency": None if efficiency is None else _q(efficiency, "1"),
                           "efficiency_definition": "products / exergy_in"}}
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "invalid_document", {"where": "exergy balance", "detail": str(exc)}
    except Exception as exc:
        code, params = "calculation_failed", {"target": "exergy balance", "detail": str(exc)}
    issue = Issue(Severity.ERROR, code, f"issues.{code}", None, params)
    return {**empty, "issues": issues + [_issue_dict(issue)]}
