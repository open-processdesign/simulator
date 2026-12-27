"""Which data and binary parameters each property method would have for the components of a flowsheet (T1413).

    parameters(doc, {"methods"?: [ids]}) -> {"ok", "issues", "methods": [
        {"method", "components": [{"component", "needs": [...]}], "pairs": [{"i", "j", "source", "reference"?, "temperature"?}]}]}

Nothing is solved. `components` lists only those without which the method cannot be used, with what is missing. Every pair of
components has one line whose `source` is that of its weakest parameter:

- `user`, `literature`, `regression`, `database`, `estimated`, `missing`: as in `reference.binary_parameter_table`, which the
  solver reads too. `missing` means that the solver counts with a neutral value;
- `published`: an interaction that is part of the method, from its published table (UNIFAC, PSRK, GERG-2008, Pitzer);
- `completed`: UNIFAC takes the interactions of this mixture from UNIFAC 2.0, because the published ones have a gap or miss
  the measurements. `groups` names them;
- `not_used`: the method has no binary parameters.

`temperature` is the range of the measurements behind a fit, where it is known.

`with_method` is the flowsheet as another method sees it. A k_ij that the user entered belongs to the equation that it was
fitted with, so it goes along only between Peng–Robinson, PRSV and tc-PR, which share their k_ij in the tables too (D933).
"""

from __future__ import annotations

import itertools
import re
from typing import Any

from ..adapter import Issue, Severity
from ..adapters import classic_activity, correlations, gerg_mixture, group_models, k_models, psrk, reference, saft
from ..adapters.salt_components import COMPONENTS as SALTS
from ..diagrams import _issue
from ..models import Flowsheet, load
from . import catalogue

_SHARED_KIJ = frozenset({"PR", "PRSV", "TCPR"})
_WEAKEST = ("missing", "estimated", "database", "regression", "literature", "user")
_SPAN = re.compile(r"([\d.]+)(?:–([\d.]+))? K")
_WATER = "7732-18-5"


def with_method(doc: dict[str, Any], method: str) -> dict[str, Any]:
    """The same flowsheet with another property method and without results. Methods of single units stay."""
    thermo = doc.get("thermo") or {}
    own = thermo.get("package")
    if own == method:
        return {**doc, "results": None}
    changed = {k: v for k, v in thermo.items() if k != "enthalpy"}  # chosen for the other method
    if not {own, method} <= _SHARED_KIJ:
        changed["binary_parameters"] = [p for p in thermo.get("binary_parameters") or [] if str(p.get("name", "")).lower() != "kij"]
    return {**doc, "results": None, "thermo": {**changed, "package": method}}


def draft(doc: dict[str, Any]) -> dict[str, Any]:
    """Components and method only, so that an unfinished flowsheet can be read."""
    return {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft", "components": doc.get("components", []),
            "thermo": doc.get("thermo") or {"package": "PR"}, "units": [], "streams": []}


def _has(correlation: Any, T: float = 298.15) -> bool:
    return bool(correlation.all_methods) and correlation.T_dependent_property(T) is not None


class _Data:
    """What is known about each component, looked up once for all methods."""

    def __init__(self, fs: Flowsheet) -> None:
        self.fs = fs
        self.constants, self.props = correlations.property_data(fs.components)

    def lacks(self, need: str, k: int) -> bool:
        cas, constants, props = self.fs.components[k].cas, self.constants, self.props
        if need == "critical_constants":
            return None in (constants.Tcs[k], constants.Pcs[k], constants.omegas[k])
        if need == "vapour_pressure":
            return not props.VaporPressures[k].all_methods
        if need == "liquid_volume":
            return not _has(props.VolumeLiquids[k])
        if need == "heat_of_vaporisation":
            return not _has(props.EnthalpyVaporizations[k])
        if need == "unifac_groups":
            return not group_models.groups(cas, False)
        if need == "dortmund_groups":
            return not group_models.groups(cas, True)
        if need == "psrk_groups":
            return not psrk.groups(cas)
        if need == "uniquac_size":
            return cas is None or reference._uniquac_size(cas) is None
        if need == "pcsaft":
            return saft.pcsaft_component(cas) is None
        if need == "gerg_components":
            return cas not in gerg_mixture.COMPONENTS
        if need == "electrolyte_components":
            return cas not in SALTS or _WATER not in {c.cas for c in self.fs.components} or len(self.fs.components) < 2
        if need == "water_only":
            return cas != _WATER
        assert need == "k_values", need
        return self.fs.components[k].id not in {row.component for row in self.fs.thermo.k_values}


def _needs(data: _Data, method: str) -> list[dict[str, Any]]:
    out = []
    solubility = method in classic_activity.SOLUBILITY or method == "GRAYSON"
    for k, c in enumerate(data.fs.components):
        needs = [n for n in catalogue()["methods"][method]["needs"] if not (solubility and n in ("liquid_volume", "heat_of_vaporisation"))]
        found = [n for n in needs if data.lacks(n, k)]
        if solubility and _no_solubility(data, method, k):
            found.append("solubility_parameter")
        if found:
            out.append({"component": c.id, "needs": found})
    return out


def _no_solubility(data: _Data, method: str, k: int) -> bool:
    """The liquid volume and the heat of vaporisation at 25 °C give the solubility parameter; for gases there is none."""
    class One:
        names, CASs, Tcs = ([x[k]] for x in (data.constants.names, data.constants.CASs, data.constants.Tcs))
        VolumeLiquids, EnthalpyVaporizations = [data.props.VolumeLiquids[k]], [data.props.EnthalpyVaporizations[k]]

    try:
        k_models.solubility(One, One) if method == "GRAYSON" else classic_activity.regular_model(["x"], One, method)
    except (ValueError, TypeError):
        return True
    return False


def _pairs(fs: Flowsheet, method: str) -> list[dict[str, Any]]:
    ids = [c.id for c in fs.components]
    effect = catalogue()["methods"][method]["pairs"]["missing"]
    if effect == "not_used":
        return [{"i": i, "j": j, "source": "not_used"} for i, j in itertools.combinations(ids, 2)]
    if effect == "part_of_method":
        return _built_in(fs, method)
    found: dict[frozenset[str], dict[str, Any]] = {}
    for row in reference.binary_parameter_table(fs):
        key = frozenset((row["i"], row["j"]))
        known = found.get(key)
        if known is None or _WEAKEST.index(row["source"]) < _WEAKEST.index(known["source"]):
            found[key] = {"source": row["source"], **({"reference": row["reference"]} if row.get("reference") else {})}
    out = []
    for i, j in itertools.combinations(ids, 2):
        entry = found.get(frozenset((i, j)), {"source": "not_used"})  # two gases that follow Henry's law
        span = _SPAN.search(entry.get("reference") or "") if entry["source"] == "database" else None
        out.append({"i": i, "j": j, **entry, **({"temperature": [float(span[1]), float(span[2] or span[1])]} if span else {})})
    return out


def _built_in(fs: Flowsheet, method: str) -> list[dict[str, Any]]:
    """Interactions of groups, or of the fixed list of components of GERG-2008 and Pitzer."""
    comps = fs.components
    out = [{"i": a.id, "j": b.id, "source": "published"} for a, b in itertools.combinations(comps, 2)]
    if method == "PSRK":
        for row, (a, b) in zip(out, itertools.combinations(comps, 2)):
            unknown = psrk.gaps([psrk.groups(a.cas), psrk.groups(b.cas)])
            if unknown:
                row |= {"source": "missing", "groups": [list(p) for p in unknown]}
    elif method in ("UNIFAC", "UNIFAC_DORTMUND"):
        dortmund = method == "UNIFAC_DORTMUND"
        assigned = [group_models.groups(c.cas, dortmund) for c in comps]
        gaps = group_models.gaps(assigned, dortmund) or group_models.contradicted(assigned, dortmund)
        if gaps:  # one gap sends the whole mixture to the completed table
            for row, (a, b) in zip(out, itertools.combinations(assigned, 2)):
                own = group_models.gaps([a, b], dortmund) or group_models.contradicted([a, b], dortmund)
                row |= {"source": "completed", "reference": "UNIFAC 2.0", **({"groups": [list(p) for p in own]} if own else {})}
    return out


def requested(request: dict[str, Any]) -> list[str] | Issue:
    """The methods of a request, all of them if it names none."""
    known = catalogue()["methods"]
    wanted = request.get("methods")
    if wanted is None:
        return list(known)
    if not isinstance(wanted, list) or not wanted or any(not isinstance(m, str) or m not in known for m in wanted):
        return _issue(Severity.ERROR, "invalid_option", target="methods", option="methods")
    return list(dict.fromkeys(wanted))


def parameters(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    wanted = requested(request)
    if isinstance(wanted, Issue):
        return {"ok": False, "issues": [wanted], "methods": []}
    try:
        base = load(draft(doc))
        data = _Data(base)
        rows = []
        for method in wanted:
            needs = _needs(data, method)
            fs = load(draft(with_method(doc, method)))
            rows.append({"method": method, "components": needs, "pairs": [] if needs else _pairs(fs, method)})
    except ValueError as exc:  # an invalid document, or a component without data
        return {"ok": False, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc)[:200])], "methods": []}
    return {"ok": True, "issues": [], "methods": rows}
