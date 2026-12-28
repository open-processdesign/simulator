"""Property methods that cannot describe the mixture of a flowsheet, each with its reason (T1415, D935).

    eliminate(doc, {"methods"?: [ids], "behaviour"?: [rows of behaviour()], "budget"?: seconds per method}) -> {"ok", "issues",
        "conditions", "facts": [...], "open": [...], "methods": [{"method", "verdict", "reasons", "cautions"}], "conclusion"}

The verdict is `left_out` or `remains`; the order of the methods is that of `methods.json` and says nothing about their merit.
Without measurements nobody can say which of the remaining methods is right, so there is no score. A reason is
`{"code", "source", ...}` with `source` a key of `methods.json`, and one of these:

- `no_data`: a component lacks what the method needs (`component`, `needs`);
- `missing_pair`: an activity model has no parameters for a pair and would count it as ideal;
- a limit of the method that is `cannot` in `methods.json` and meets this mixture, such as `nonpolar_only` or `supercritical`;
- `one_liquid`, `no_azeotrope`: the method is unable to give what is known of a pair (a fact, below);
- `misses_second_liquid`, `false_second_liquid`, `misses_azeotrope`, `false_azeotrope`: with its parameters it gives the opposite;
- `azeotrope_elsewhere`: its azeotrope lies more than `FAR_X` or `FAR_T` outside the range of those that are known.

`cautions` are the limits that are only `approximate`, estimated or completed parameters, and pairs of an equation of state
without k_ij, and `second_liquid_likely` (below). They leave nothing out.

A `nonpolar_only` limit is a general rule. Where a method of any kind agrees with what is known of every pair of the polar components,
second liquid and azeotrope both, that counts more, and the limit becomes a caution.

A **fact** is what is known of a pair at its boiling point. It comes from the methods whose parameters for this pair were fitted to
measurements, and only if they agree:

1. `split`, a second liquid. That a pair splits is a fact only by measured solubility: in water at 25 °C, from the measured Henry's
   constant and the vapour pressure, below `SPARING`, and if the methods asked say so too. That it does not split is a fact if they
   all say so. Asked are NRTL and UNIQUAC with such parameters, and always modified UNIFAC (Dortmund) with published interactions;
   for a pair for which only equations of state have such parameters, PC-SAFT and CPA. If all of them see two liquids and no
   solubility is known, the second liquid is only likely (`likely_split`): parameters fitted to boiling data give a false one for
   tetrahydrofuran or tert-butanol and water. It leaves nothing out; a method with one liquid gets the caution `second_liquid_likely`.
2. `azeotrope`: asked are NRTL, UNIQUAC and Wilson with such parameters; for hydrocarbons and gases the equations of state too. An
   azeotrope is too close to call, and is neither, if it lies within `EDGE` of a pure component, or if the two boil within
   `ALIKE` of each other and the azeotrope within `SMALL` of one of them: there a small error makes or removes it. Where a second
   liquid is likely, an azeotrope of Wilson counts, but not that it has none.

Parameters fitted more than `vle_data.FAR` away from the boiling point do not count, nor do those of an activity model without a
stated range above the pressure up to which its vapour may be taken as an ideal gas. `open` lists the pairs without a fact and why.
Second liquids at other temperatures than the boiling point are shown by `behaviour`, but decide nothing here.
"""

from __future__ import annotations

import math
from typing import Any

from ..adapter import Issue, Severity
from ..adapters import group_models, saft, vle_data
from ..adapters.henry import henry
from ..data import saft as saft_data
from ..diagrams import DiagramError, _issue
from ..models import load
from . import catalogue
from .behaviour import behaviour
from .parameters import _Data, _needs, _pairs, requested
from .variant import AMBIENT, candidate, conditions, draft, gases, is_light_gas

EDGE = 0.05  # mole fraction
ALIKE, SMALL = 2.0, 0.5  # K
FAR_X, FAR_T = 0.1, 3.0  # mole fraction, K
SPARING = 0.01  # mole fraction in water at 25 °C
_MEASURED = ("database", "regression", "literature", "user")
_ACTIVITY = ("NRTL", "UNIQUAC", "WILSON")
_ASSOCIATION = ("PCSAFT", "CPA")
_EQUATIONS = ("PR", "SRK", "PCSAFT", "CPA", "LKP", "GERG2008")
_LOW_PRESSURE = next(limit["pressure_max"] for limit in catalogue()["methods"]["NRTL"]["limits"] if limit["code"] == "low_pressure")
_WATER = "7732-18-5"
_ACID_GROUPS = {42, 43}  # COOH and HCOOH of UNIFAC


def families(data: _Data) -> dict[str, set[str]]:
    """The families of every component, by id; the same classes as the suggestion of the site (`web/src/thermo/suggest.ts`)."""
    from chemicals import simple_formula_parser

    from ..adapters.salt_components import COMPONENTS as SALTS, GASES

    known = catalogue()["families"]
    out: dict[str, set[str]] = {}
    for c, formula in zip(data.fs.components, data.constants.formulas):
        if c.petroleum is not None:
            out[c.id] = {"petroleum", "hydrocarbon"}
            continue
        formula = c.formula or formula
        elements = simple_formula_parser(formula.rstrip("+-0123456789") if formula and formula[-1] in "+-" else formula) if formula else {}
        if not elements:
            out[c.id] = set()
        elif elements == {"H": 2, "O": 1}:
            out[c.id] = {"water"}
        elif is_light_gas(formula):
            out[c.id] = {"light_gas"}
        elif formula[-1] in "+-" or set(elements) & set(known["metal"]) or (c.cas in SALTS and SALTS[c.cas].formula not in GASES and "C" not in elements):
            out[c.id] = {"electrolyte"}
        elif set(elements) <= {"C", "H"}:
            out[c.id] = {"hydrocarbon"}
        else:
            out[c.id] = {"polar"}
            own = saft.pcsaft_component(c.cas)
            bonds = own is not None and own["donors"] > 0 and own["kappa"] * math.expm1(own["energy"] / 298.15) > 1
            if bonds or c.cas in saft_data.CPA:
                out[c.id].add("associating")
            if _ACID_GROUPS & set(group_models.groups(c.cas, False)):
                out[c.id].add("acid")
    return out


def _clear(row: dict[str, Any]) -> bool:
    """Whether the azeotropes of a row are more than a small error."""
    first, second = row["boiling"]
    return any(EDGE < a["x"] < 1 - EDGE and (abs(first - second) > ALIKE or min(abs(a["temperature"] - T) for T in row["boiling"]) > SMALL)
               for a in row["azeotropes"])


def _word(row: dict[str, Any]) -> str | None:
    """`two_liquids`, `azeotrope`, `close` (an azeotrope too close to call) or `none` at the boiling point."""
    if any(liquid["boiling"] for liquid in row["liquids"]):
        return "two_liquids"
    if row["status"] != "searched" or row["boiling"] is None:
        return None
    return ("azeotrope" if _clear(row) else "close") if row["azeotropes"] else "none"


def _measured(method: str, pair: dict[str, Any] | None, T: float, P: float) -> bool:
    if pair is None or pair["source"] not in _MEASURED:
        return False
    span = pair.get("temperature")
    if span is None:
        return method not in _ACTIVITY or P <= _LOW_PRESSURE
    return span[0] - vle_data.FAR <= T <= span[1] + vle_data.FAR


def solubility(data: _Data, i: str, j: str) -> dict[str, Any] | None:
    """Mole fraction of a component in water at 25 °C and its own vapour pressure, from a measured Henry's constant."""
    known = {c.id: (k, c.cas) for k, c in enumerate(data.fs.components)}
    for one, other in ((i, j), (j, i)):
        if known[other][1] == _WATER:
            k, cas = known[one]
            found = henry(cas, _WATER) if cas else None
            own = data.props.VaporPressures[k].T_dependent_property(AMBIENT)
            if found is None or found.source != "database" or not own or data.constants.Tcs[k] < AMBIENT:
                return None
            a, b, c, d = found.coefficients
            x = own / math.exp(a + b / AMBIENT + c * math.log(AMBIENT) + d * AMBIENT)
            return {"component": one, "x": x, "temperature": AMBIENT, "reference": found.reference}
    return None


def _fact(key: tuple[str, str, float], rows: dict[str, dict[str, Any]], pairs: dict[str, dict[str, Any]], simple: bool,
          dissolved: dict[str, Any] | None) -> dict[str, Any]:
    """What is known of one pair. `rows` and `pairs`: behaviour and parameters by method; `simple`: only hydrocarbons and gases;
    `dissolved`: the solubility in water."""
    i, j, P = key
    fact: dict[str, Any] = {"i": i, "j": j, "pressure": P, "split": None, "azeotrope": None, "methods": [], "why_open": None}
    words = {m: w for m, row in rows.items() if (w := _word(row)) is not None}
    if not words:
        states = {row["status"] for row in rows.values()}
        return {**fact, "why_open": next((s for s in ("unfinished", "gas") if s in states), "failed")}
    fitted = [m for m in words if _measured(m, pairs.get(m), min(rows[m]["boiling"] or [math.nan]), P)]
    voices = [m for m in fitted if m in _ACTIVITY]
    splitting = [m for m in voices if m != "WILSON"] or [m for m in fitted if m in _ASSOCIATION]
    if not voices and simple:
        voices = splitting = [m for m in fitted if m in _EQUATIONS]
    dortmund = pairs.get("UNIFAC_DORTMUND")
    if splitting and dortmund and dortmund["source"] == "published" and "UNIFAC_DORTMUND" in words:
        splitting = [*splitting, "UNIFAC_DORTMUND"]
    if not splitting and not voices and dissolved and dissolved["x"] < SPARING and words.get("UNIFAC_DORTMUND") == "two_liquids":
        return {**fact, "split": True, "methods": ["UNIFAC_DORTMUND"], "solubility": dissolved}
    if not splitting and not voices:
        return {**fact, "why_open": "no_measurements"}
    answers = {words[m] == "two_liquids" for m in splitting}
    if answers == {False}:
        fact["split"] = False
    elif answers == {True}:
        if dissolved and dissolved["x"] < SPARING:
            fact |= {"split": True, "solubility": dissolved}
        else:
            fact["likely_split"] = splitting
            if words.get("WILSON") == "none":  # it cannot give what the others found, so its silence is no answer
                voices = [m for m in voices if m != "WILSON"]
    if fact["split"] is True:
        fact["methods"] = splitting
    else:
        # A method that splits the pair and has no azeotrope there says nothing about the azeotrope of one liquid.
        heard = {words[m] for m in voices if words[m] != "two_liquids" or rows[m]["azeotropes"]}
        if heard and heard <= {"azeotrope", "two_liquids"}:
            fact["azeotrope"] = True
        elif heard == {"none"}:
            fact["azeotrope"] = False
        fact["methods"] = list(dict.fromkeys([*voices, *(splitting if fact["split"] is not None else [])]))
    if fact["split"] is None and fact["azeotrope"] is None:
        fact["methods"] = list(dict.fromkeys([*splitting, *voices]))
        return {**fact, "why_open": "likely_split"} if "likely_split" in fact else {**fact, "why_open": "measurements_disagree"}
    seen = [a for m in fact["methods"] if m in voices or fact["split"] for a in rows[m]["azeotropes"] if EDGE < a["x"] < 1 - EDGE]
    if seen:
        fact |= {name: [min(a[name] for a in seen), max(a[name] for a in seen)] for name in ("x", "temperature")}
    return fact


def _near(azeotrope: dict[str, Any], fact: dict[str, Any]) -> bool:
    return all(fact[name][0] - far <= azeotrope[name] <= fact[name][1] + far for name, far in (("x", FAR_X), ("temperature", FAR_T)))


def _against(row: dict[str, Any], fact: dict[str, Any], unable: dict[str, str]) -> list[dict[str, Any]]:
    """Reasons from the comparison of a method with a fact. `unable`: limits of the method, with their source."""
    word = _word(row)
    what = {k: fact[k] for k in ("i", "j", "pressure", "methods", "x", "temperature", "solubility") if k in fact}
    if word is None:
        return []
    if fact["split"] is True and word != "two_liquids":
        return [{"code": "one_liquid", "source": unable["one_liquid"], **what} if "one_liquid" in unable
                else {"code": "misses_second_liquid", "source": "opd_engine", **what}]
    if fact["split"] is False and word == "two_liquids":
        return [{"code": "false_second_liquid", "source": "opd_engine", **what}]
    if fact["azeotrope"] is True and word == "none":
        return [{"code": "no_azeotrope", "source": unable["no_azeotrope"], **what} if "no_azeotrope" in unable
                else {"code": "misses_azeotrope", "source": "opd_engine", **what}]
    if fact["azeotrope"] is False and word in ("azeotrope", "two_liquids"):
        return [{"code": "false_azeotrope", "source": "opd_engine", **what}]
    if "x" in fact and row["azeotropes"] and not any(_near(a, fact) for a in row["azeotropes"]):
        own = min(row["azeotropes"], key=lambda a: abs(a["x"] - fact["x"][0]))
        return [{"code": "azeotrope_elsewhere", "source": "opd_engine", **what, "own": {"x": own["x"], "temperature": own["temperature"]}}]
    return []


def _limits(method: str, data: _Data, of: dict[str, set[str]], doc: dict[str, Any], at: dict[str, Any], henry: set[str]) -> tuple[list, list]:
    """Limits of the method that this mixture meets: those that leave it out, and cautions."""
    out: dict[str, list[dict[str, Any]]] = {"cannot": [], "approximate": []}
    comps = data.fs.components
    row = catalogue()["methods"][method]
    for limit in row["limits"]:
        code, found = limit["code"], {"code": limit["code"], "source": limit["source"]}
        if code in ("one_liquid", "no_azeotrope", "listed_components"):
            continue  # needs a fact, or is a lack of data
        if code == "two_components":
            if len(comps) > 2:
                out["cannot"].append({**found, "count": len(comps)})
        elif code == "low_pressure" or code == "k_low_pressure":
            highest = max(at["pressures"])
            if highest > limit.get("pressure_max", math.inf):
                out["approximate"].append({**found, "pressure": highest, "limit": limit["pressure_max"]})
            elif code == "k_low_pressure":
                out["approximate"].append(found)
        elif code == "supercritical":
            left = [c for c in gases(doc, at) if c not in henry]
            if left:
                out["cannot"].append({**found, "components": left, "temperature": min(at["temperatures"], default=AMBIENT)})
        else:
            hit = [c.id for c in comps if of[c.id] & set(limit.get("families", ())) or c.cas in limit.get("components", ())]
            if code == "hydrocarbon_in_water" and not any(limit["with_family"] in names for names in of.values()):
                hit = []
            if hit:
                out[limit["effect"]].append({**found, "components": hit, **({"percent": limit["percent"]} if "percent" in limit else {})})
    band = row["range"]
    if band["source"] and method != "PITZER":
        low, high = min(at["temperatures"], default=None), max(at["temperatures"], default=None)
        if (band["temperature"] and low is not None and (low < band["temperature"][0] or high > band["temperature"][1])) or (
                band["pressure_max"] and max(at["pressures"]) > band["pressure_max"]):
            out["approximate"].append({"code": "outside_range", "source": band["source"], "temperature": band["temperature"], "pressure": band["pressure_max"]})
    if henry:
        out["approximate"].append({"code": "henry", "source": "opd_engine", "components": sorted(henry)})
    named = {c for row in out["cannot"] for c in row.get("components", ())}
    out["approximate"] = [r for r in out["approximate"] if r["code"] not in {x["code"] for x in out["cannot"]} or set(r.get("components", ())) - named]
    return out["cannot"], out["approximate"]


def _parameters(method: str, pairs: list[dict[str, Any]]) -> tuple[list, list]:
    """Reasons and cautions from the binary parameters."""
    row = catalogue()["methods"][method]
    by: dict[str, list[list[str]]] = {}
    for p in pairs:
        by.setdefault(p["source"], []).append([p["i"], p["j"]])
    cannot, caution = [], []
    if by.get("missing"):
        found = {"code": "missing_pair", "source": row["source"], "pairs": by["missing"]}
        (cannot if row["kind"] == "activity" else caution).append(found)
    caution += [{"code": f"{source}_pair", "source": row["source"], "pairs": by[source]} for source in ("estimated", "completed") if by.get(source)]
    return cannot, caution


def _checked(rows: Any) -> list[dict[str, Any]]:
    """`behaviour` rows that the site collected method by method and sends back."""
    if not isinstance(rows, list) or any(not isinstance(r, dict) or r.get("method") not in catalogue()["methods"] or not isinstance(r.get("pairs"), list) for r in rows):
        raise DiagramError("invalid_option", target="behaviour", option="behaviour")
    return rows


def eliminate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    nothing: dict[str, Any] = {"ok": False, "conditions": None, "facts": [], "open": [], "methods": [], "conclusion": None}
    wanted = requested(request)
    if isinstance(wanted, Issue):
        return {**nothing, "issues": [wanted]}
    try:
        data, at = _Data(load(draft(doc))), conditions(doc)
        of = families(data)
        if request.get("behaviour") is None:
            found = behaviour(doc, {k: v for k, v in request.items() if k in ("budget",)})
            if not found["ok"]:
                return {**nothing, "issues": found["issues"]}
            rows = found["methods"]
        else:
            rows = _checked(request["behaviour"])
        by_pair: dict[tuple[str, str, float], dict[str, dict[str, Any]]] = {}
        for m in rows:
            for row in m["pairs"]:
                by_pair.setdefault((row["i"], row["j"], float(row["pressure"])), {})[m["method"]] = row
        flowsheets = {method: load(draft(candidate(doc, method, at))) for method in catalogue()["methods"]}
        needs = {method: _needs(data, method) for method in flowsheets}
        pairs = {method: [] if needs[method] else _pairs(fs, method) for method, fs in flowsheets.items()}
        facts = []
        for key, seen in by_pair.items():
            both = {m: p for m, listed in pairs.items() for p in listed if (p["i"], p["j"]) == key[:2]}
            facts.append(_fact(key, seen, both, all(of[c] and of[c] <= {"hydrocarbon", "light_gas"} for c in key[:2]),
                               solubility(data, *key[:2])))
        answers = [_judge(method, doc, data, of, at, flowsheets[method], needs[method], pairs[method], facts, by_pair) for method in wanted]
    except DiagramError as exc:
        return {**nothing, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # an invalid document, or a component without data
        return {**nothing, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc)[:200])]}
    known = [f for f in facts if f["why_open"] is None]
    unclassed = [c for c, names in of.items() if not names]
    conclusion = ("none_remains" if all(a["verdict"] == "left_out" for a in answers)
                  else "nothing_known" if facts and not known else "remaining")
    return {"ok": True, "issues": [], "conditions": at, "facts": known, "open": [f for f in facts if f["why_open"] is not None],
            "unclassed": unclassed, "methods": answers, "conclusion": conclusion}


def _judge(method: str, doc: dict[str, Any], data: _Data, of: dict[str, set[str]], at: dict[str, Any], fs: Any, needs: list, pairs: list,
           facts: list[dict[str, Any]], by_pair: dict[tuple[str, str, float], dict[str, dict[str, Any]]]) -> dict[str, Any]:
    row = catalogue()["methods"][method]
    henry = set(fs.thermo.henry_components) if any(limit.get("unless") == "henry" for limit in row["limits"]) else set()
    reasons, cautions = _limits(method, data, of, doc, at, henry)
    if needs:
        reasons = [{"code": "no_data", "source": row["source"], "missing": needs}, *reasons]
    lacking, estimates = _parameters(method, pairs)
    reasons += lacking
    cautions += estimates
    unable = {limit["code"]: limit["source"] for limit in row["limits"] if limit["effect"] == "cannot"}
    agreed, silent = set(), []
    for fact in facts:
        if needs:
            continue
        if "no_azeotrope" in unable:  # Raoult's law needs no calculation
            seen: dict[str, Any] | None = {"status": "searched", "boiling": [0.0, 0.0], "liquids": [], "azeotropes": []}
        else:
            seen = by_pair[fact["i"], fact["j"], fact["pressure"]].get(method)
        if "likely_split" in fact and seen is not None and _word(seen) not in (None, "two_liquids"):
            cautions.append({"code": "second_liquid_likely", "source": "opd_engine", "i": fact["i"], "j": fact["j"], "pressure": fact["pressure"], "methods": fact["likely_split"]})
        if fact["why_open"] is not None:
            continue
        if seen is None or _word(seen) is None:
            silent.append([fact["i"], fact["j"]])
            continue
        against = _against(seen, fact, unable)
        reasons += against
        whole = fact["split"] or (fact["azeotrope"] is not None and (fact["split"] is False or ("likely_split" in fact and _word(seen) == "two_liquids")))
        if whole and not against:
            agreed.add((frozenset((fact["i"], fact["j"])), fact["pressure"]))
    if silent and not reasons:
        cautions.append({"code": "not_compared", "source": "opd_engine", "pairs": silent})
    for reason in [r for r in reasons if r["code"] == "nonpolar_only"]:
        ids = [c.id for c in data.fs.components]
        if len(ids) > 1 and all((frozenset((c, other)), P) in agreed for c in reason["components"] for other in ids if other != c for P in at["pressures"]):
            reasons.remove(reason)
            cautions = [reason, *(c for c in cautions if c["code"] != "nonpolar_only")]
    return {"method": method, "verdict": "left_out" if reasons else "remains", "reasons": reasons, "cautions": cautions}
