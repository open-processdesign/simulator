"""DWSIM adapter (T91, D036, D039).

DWSIM runs unmodified as a separate GPL service, the DWSIM headless MCP server
(`deploy/dwsim-mcp/`). This adapter only speaks that server's public JSON-RPC tools through
`dwsim_mcp_client`: it translates an OPD document into server calls, solves, and maps the
stream results back into OPD `results`. No DWSIM code or objects cross this boundary, and no
DWSIM source is copied here (AGENTS.md §5).

The adapter supports material recycle loops and these units: feed, product, mixer, splitter (≤ 3 outlets), heater
(temperature or vapour-fraction spec, optional pressure drop), valve, flash (pressure or
pressure drop with temperature, duty or vapour fraction), pump, compressor, conversion reactor
(adiabatic, specified outlet temperature or specified duty), a single gas-phase equilibrium reaction
(adiabatic, specified outlet temperature or specified duty, with formation data or a user correlation),
an isothermal ideal-gas Gibbs reactor with a directly specified feed, and specified-duty,
specified-UA or outlet-temperature heat exchangers. Anything else is reported as `unsupported_unit` /
`unsupported_spec` before a solve, so the caller can fall back to `reference`.

Unit duties and shaft power are energy balances over DWSIM's own stream enthalpies
(mass flow × specific enthalpy of the overall phase), so every number still comes from DWSIM.
"""

from __future__ import annotations

import copy
import itertools
import math
import os
import re
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import ValidationError

from .. import flowsheet_solids as slurry
from ..adapter import Capabilities, Issue, OPDDocument, Severity, SimulationResult, Target
from ..models import Flowsheet, Unit, check_references, load
from .dwsim_mcp_client import DwsimMcpClient, DwsimMcpError, http_transport
from .equilibrium import P_REF, correlation_ln_k
from .recycle import Edge, solve_plan

_REACTORS = frozenset({"conversion_reactor", "equilibrium_reactor", "gibbs_reactor"})
UNIT_TYPES = _REACTORS | {"feed", "product", "mixer", "splitter", "heater", "valve", "flash", "pump", "filter",
                          "compressor", "heat_exchanger"}

# OPD package → DWSIM property package name, as `dwsim_thermo_list_property_packages` lists it.
PACKAGES = {
    "PR": "Peng-Robinson (PR)",
    "SRK": "Soave-Redlich-Kwong (SRK)",
    "IDEAL": "Raoult's Law",
    "NRTL": "NRTL",
}
# UNIQUAC is deliberately not mapped: on a methanol–water flash DWSIM 10.3.0 gave a vapour flow
# 65 % below `reference`, whose UNIQUAC matches experimental VLE (test_uniquac.py). Until the cause
# is found (T92I), a UNIQUAC document is rejected with `unsupported_thermo` and stays on `reference`.

# DWSIM names these modes for the outlet it calculates, not the one it specifies.
_HX_THERMAL_SPECS = frozenset({"duty", "hot_outlet_temperature", "cold_outlet_temperature", "ua"})
_FLASH_THERMAL_SPECS = frozenset({"temperature", "duty", "vapor_fraction"})
_FLASH_PRESSURE_SPECS = frozenset({"pressure", "pressure_drop"})

# Specs each unit type accepts in part 1 (the reference engine accepts more).
_SPECS: dict[str, frozenset[str]] = {
    "feed": frozenset(),
    "product": frozenset(),
    "mixer": frozenset(),
    "splitter": frozenset(),  # split_<port> names are checked separately
    "heater": frozenset({"temperature", "vapor_fraction", "pressure_drop"}),
    "valve": frozenset({"pressure", "pressure_drop"}),
    "flash": _FLASH_THERMAL_SPECS | _FLASH_PRESSURE_SPECS,
    "conversion_reactor": frozenset({"duty", "temperature", "pressure_drop"}),
    "equilibrium_reactor": frozenset({"duty", "temperature", "pressure_drop"}),
    "gibbs_reactor": frozenset({"temperature", "pressure_drop"}),
    "pump": frozenset({"pressure", "pressure_increase", "efficiency"}),
    "compressor": frozenset({"pressure", "pressure_increase", "efficiency"}),
    "heat_exchanger": (_HX_THERMAL_SPECS
                       | {"hot_pressure_drop", "cold_pressure_drop", "u_overall", "area"}),
}

# Standard atomic weights (IUPAC 2021, abridged), g/mol: only to convert OPD mole fractions to
# the mass fractions the server's stream tools take.
_ATOMIC_WEIGHT = {
    "H": 1.008, "He": 4.0026, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998,
    "Ne": 20.180, "Na": 22.990, "Mg": 24.305, "Al": 26.982, "Si": 28.085, "P": 30.974,
    "S": 32.06, "Cl": 35.45, "Ar": 39.95, "K": 39.098, "Ca": 40.078, "Br": 79.904,
    "Kr": 83.798, "I": 126.90, "Xe": 131.29,
}

_ZERO_FLOW = 1e-12
_DWSIM_GAS_REFERENCE_PRESSURE = 101325.0  # Pa, in the pinned DWSIM gas fugacity expression.


def molar_mass(formula: str) -> float:
    """Molar mass in g/mol from a Hill-style formula such as 'C7H8' (no brackets)."""
    total = 0.0
    for symbol, count in re.findall(r"([A-Z][a-z]?)(\d*)", formula):
        if symbol not in _ATOMIC_WEIGHT:
            raise ValueError(f"unknown element '{symbol}' in formula '{formula}'")
        total += _ATOMIC_WEIGHT[symbol] * (int(count) if count else 1)
    if total <= 0:
        raise ValueError(f"empty formula '{formula}'")
    return total


def _issue(code: str, kind: str, id_: str | None, severity: Severity = Severity.ERROR,
           **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target(kind, id_), params)


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


class DwsimAdapter:
    name = "dwsim"

    def __init__(self, client: DwsimMcpClient | None = None, service_url: str | None = None,
                 token: str | None = None) -> None:
        if client is None:
            url = service_url or os.environ.get("DWSIM_MCP_URL")
            if url:
                client = DwsimMcpClient(http_transport(url, token or os.environ.get("DWSIM_MCP_TOKEN")))
        self.client = client
        self._version: str | None = None

    # ------------------------------------------------------------------ interface

    def version(self) -> str:
        if self.client is None:
            return "unconfigured"
        if self._version is None:
            try:
                info = self.client.initialize().get("serverInfo", {})
                self._version = f"{info.get('name', 'dwsim-mcp-server')} {info.get('version', '?')}"
            except (DwsimMcpError, OSError):
                return "unreachable"
        return self._version

    def capabilities(self) -> Capabilities:
        return Capabilities(unit_types=UNIT_TYPES, thermo_packages=frozenset(PACKAGES),
                            supports_recycle=True)

    def validate(self, doc: OPDDocument) -> list[Issue]:
        issues: list[Issue] = []
        if self.client is None:
            issues.append(_issue("engine_unavailable", "thermo", None, engine=self.name))
        try:
            fs = load(doc)
        except ValidationError as exc:
            first = exc.errors()[0]
            return issues + [_issue("invalid_document", "thermo", None,
                                    where=".".join(str(p) for p in first["loc"]),
                                    detail=first["msg"])]
        issues += check_references(fs)
        if fs.study is not None:
            issues.append(_issue("unsupported_study", "thermo", None, engine=self.name))
        if fs.thermo.package not in PACKAGES:
            issues.append(_issue("unsupported_thermo", "thermo", None,
                                 package=fs.thermo.package, engine=self.name))
        if fs.thermo.henry_components and fs.thermo.package in ("NRTL", "WILSON"):
            issues.append(_issue("unsupported_thermo", "thermo", None,
                                 package=f"{fs.thermo.package} + Henry", engine=self.name))
        if fs.thermo.binary_parameters:
            issues.append(_issue("engine_ignores_binary_parameters", "thermo", None,
                                 engine=self.name))
        for c in fs.components:
            if c.correlations:
                issues.append(_issue("correlations_engine", "component", c.id, engine=self.name))
            if c.petroleum is not None:
                issues.append(_issue("petroleum_engine", "component", c.id, engine=self.name))
            elif c.user is not None:
                issues.append(_issue("user_component_engine", "component", c.id, engine=self.name))
            elif not c.formula:
                issues.append(_issue("missing_formula", "component", c.id, engine=self.name))
            else:
                try:
                    molar_mass(c.formula)
                except ValueError as exc:
                    issues.append(_issue("unknown_component_data", "component", c.id,
                                         detail=str(exc)))
        ins, outs = _connections(fs)
        for u in fs.units:
            issues += self._check_unit(u, ins.get(u.id, {}), outs.get(u.id, {}))
            if u.type == "conversion_reactor":
                issues += _check_conversion_reactor(u, {c.id for c in fs.components})
            elif u.type == "equilibrium_reactor":
                issues += _check_equilibrium_reactor(u, {c.id for c in fs.components})
            elif u.type == "gibbs_reactor":
                if fs.thermo.package != "IDEAL":
                    issues.append(_issue("gibbs_requires_ideal", "unit", u.id, target=u.id))
                inlet = next((s for s in fs.streams if s.id == ins.get(u.id, {}).get("in")), None)
                source = fs.unit(inlet.from_.unit) if inlet else None
                if (source is None or source.type != "feed" or inlet.state is None
                        or inlet.state.molar_flow is None or inlet.state.molar_flow.value <= _ZERO_FLOW):
                    issues.append(_issue("unsupported_spec", "unit", u.id, target=u.id,
                                         spec="in", type=u.type, engine=self.name))
                else:
                    temperature = u.specs.get("temperature")
                    if temperature is None:
                        issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                             spec="temperature", type=u.type))
                    elif temperature.value <= 0:
                        issues.append(_issue("out_of_range", "unit", u.id, target=u.id,
                                             spec="temperature", min=0, max=None))
        return issues

    def simulate(self, doc: OPDDocument) -> SimulationResult:
        issues = self.validate(doc)
        if any(i.severity is Severity.ERROR for i in issues):
            return self._result(doc, False, issues)
        fs = load(doc)
        assert self.client is not None
        try:
            ins, outs = _connections(fs)
            solids = slurry._route(fs, ins, outs)
            streams, reactor_duties = self._run(fs)
            ids = {c.name.lower(): c.id for c in fs.components}
            results = {sid: _stream_out(raw, ids) for sid, raw in streams.items()}
            units = _unit_results(fs, streams, results, reactor_duties)
            _check_slurry_energy(fs, ins, outs, solids, streams, results, units)
            for sid, part in solids.items():
                results[sid]["solids"] = part
        except slurry.SolidsError as exc:
            return self._result(doc, False, issues + [exc.issue])
        except DwsimMcpError as exc:
            issues.append(_issue("calculation_failed", "thermo", None, detail=str(exc)))
            return self._result(doc, False, issues)
        except OSError as exc:
            issues.append(_issue("engine_unavailable", "thermo", None, engine=self.name,
                                 detail=str(exc)))
            return self._result(doc, False, issues)

        out = copy.deepcopy(doc)
        out["results"] = {
            "engine": self.name,
            "engine_version": self.version(),
            "converged": True,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "streams": results,
            "units": units,
        }
        return SimulationResult(True, out, issues, self.name, self.version())

    # ------------------------------------------------------------------ helpers

    def _result(self, doc: OPDDocument, ok: bool, issues: list[Issue]) -> SimulationResult:
        return SimulationResult(ok, doc, issues, self.name, self.version())

    def _check_unit(self, u: Unit, ins: dict[str, str], outs: dict[str, str]) -> list[Issue]:
        if u.type == "filter":
            return slurry._filter_issues(u, ins, outs)
        if u.type not in UNIT_TYPES:
            return [_issue("unsupported_unit", "unit", u.id, target=u.id, type=u.type,
                           engine=self.name)]
        issues: list[Issue] = []
        allowed = _SPECS[u.type]
        for name in u.specs:
            ok = name in allowed or (u.type == "splitter" and name.startswith("split_")
                                     and name[6:] in outs)
            if not ok:
                issues.append(_issue("unsupported_spec", "unit", u.id, target=u.id, spec=name,
                                     type=u.type, engine=self.name))
        if u.type in _REACTORS:
            for port, connections in (("in", ins), ("out", outs)):
                if port not in connections:
                    issues.append(_issue("unconnected_port", "unit", u.id, target=u.id, port=port))
        if u.type == "splitter":
            if len(outs) > 3:
                issues.append(_issue("unsupported_spec", "unit", u.id, target=u.id,
                                     spec="outlets", type=u.type, engine=self.name))
            given = [p for p in outs if f"split_{p}" in u.specs]
            if len(given) != len(outs) - 1:
                issues.append(_issue("split_needs_one_open_outlet", "unit", u.id, target=u.id))
        if u.type == "heater" and not ({"temperature", "vapor_fraction"} & set(u.specs)):
            issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                 spec="temperature", type=u.type))
        if u.type == "flash":
            thermal = sorted(u.specs.keys() & _FLASH_THERMAL_SPECS)
            pressure = sorted(u.specs.keys() & _FLASH_PRESSURE_SPECS)
            if not thermal:
                issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                     spec="temperature / duty / vapor_fraction", type=u.type))
            if not pressure:
                issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                     spec="pressure / pressure_drop", type=u.type))
            for group in (thermal, pressure):
                if len(group) > 1:
                    issues.append(_issue("conflicting_specs", "unit", u.id, target=u.id, specs=group))
            for name, low, high in (("pressure", 0.0, None), ("vapor_fraction", 0.0, 1.0)):
                if name in u.specs:
                    value = u.specs[name].value
                    if value < low or (high is None and value == low) or (high is not None and value > high):
                        issues.append(_issue("out_of_range", "unit", u.id, target=u.id,
                                             spec=name, min=low, max=high))
        if u.type == "valve" and not ({"pressure", "pressure_drop"} & set(u.specs)):
            issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                 spec="pressure", type=u.type))
        if u.type in ("pump", "compressor") and not ({"pressure", "pressure_increase"} & set(u.specs)):
            issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                 spec="pressure", type=u.type))
        if u.type == "heat_exchanger":
            thermal_specs = sorted(_HX_THERMAL_SPECS & u.specs.keys())
            rating_specs = {"u_overall", "area"}
            if rating_specs & u.specs.keys():
                thermal_specs.append("u_overall · area")
                for missing in sorted(rating_specs - u.specs.keys()):
                    issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                         spec=missing, type=u.type))
            if not thermal_specs:
                issues.append(_issue("missing_spec", "unit", u.id, target=u.id,
                                     spec="duty", type=u.type))
            elif len(thermal_specs) > 1:
                issues.append(_issue("conflicting_specs", "unit", u.id, target=u.id,
                                     specs=thermal_specs))
            for name in ("ua", "u_overall", "area"):
                if name in u.specs and u.specs[name].value <= 0:
                    issues.append(_issue("out_of_range", "unit", u.id, target=u.id,
                                         spec=name, min=0, max=None))
            for option in u.options.keys() & {"geometry", "zones", "flow"}:
                issues.append(_issue("unsupported_spec", "unit", u.id, target=u.id,
                                     spec=option, type=u.type, engine=self.name))
        return issues

    def _run(self, fs: Flowsheet) -> tuple[dict[str, dict[str, Any]], dict[str, float]]:
        c = self.client
        assert c is not None
        fid = c.call("dwsim_flowsheet_create", name=fs.name[:60])["flowsheet_id"]
        try:
            added = c.call("dwsim_thermo_add_compounds", flowsheet_id=fid,
                           names=[comp.name for comp in fs.components]).get("added", [])
            if len(added) != len(fs.components):
                raise DwsimMcpError("DWSIM did not return a name for each requested compound")
            names = {comp.id: name for comp, name in zip(fs.components, added)}
            c.call("dwsim_thermo_set_property_package", flowsheet_id=fid,
                   name=PACKAGES[fs.thermo.package])
            mw = {comp.id: molar_mass(comp.formula or "") for comp in fs.components}
            feeds = {s.id for s in fs.streams
                     if (src := fs.unit(s.from_.unit)) is not None and src.type == "feed"}
            for s in fs.streams:
                args: dict[str, Any] = {"flowsheet_id": fid, "name": s.id}
                if s.id in feeds and s.state is not None:
                    st = s.state
                    z = {k: float(v) for k, v in (st.mole_fractions or {}).items()}
                    total = sum(z[k] * mw[k] for k in z)
                    args["composition"] = {names[k]: z[k] * mw[k] / total for k in z if z[k] > 0}
                    args["pressure_Pa"] = st.pressure.value if st.pressure else 101325.0
                    args["molar_flow_mol_s"] = st.molar_flow.value if st.molar_flow else 0.0
                    if st.temperature is not None:
                        args["temperature_K"] = st.temperature.value
                    elif st.vapor_fraction is not None:
                        args["vapor_fraction"] = st.vapor_fraction.value
                c.call("dwsim_stream_add_material", **args)

            ins, outs = _connections(fs)
            _add_recycles(c, fid, fs, outs)
            flash_tag = _internal_tags(fs, "OPD_FLASH")
            reactor_tag = _internal_tags(fs, "OPD_REACTOR")
            reactor_energies = {}
            formulas = {comp.id: comp.formula or "" for comp in fs.components}
            feed_compositions = {s.id: s.state.mole_fractions or {} for s in fs.streams
                                 if s.id in feeds and s.state is not None}
            for u in fs.units:
                if u.type == "gibbs_reactor":
                    inlet = ins[u.id]["in"]
                    elements = {el for key, fraction in feed_compositions[inlet].items() if fraction > 0
                                for el in re.findall(r"[A-Z][a-z]?", formulas[key])}
                    compounds = [name for key, name in names.items()
                                 if set(re.findall(r"[A-Z][a-z]?", formulas[key])) <= elements]
                    reactor_energies[u.id] = _build_gibbs(c, fid, u, inlet, outs[u.id]["out"], compounds, reactor_tag)
                elif u.type in _REACTORS:
                    energy = _build_reactor(c, fid, u, ins[u.id]["in"], outs[u.id]["out"], names, reactor_tag)
                    if energy is not None:
                        reactor_energies[u.id] = energy
                else:
                    _build_unit(c, fid, u, ins.get(u.id, {}), outs.get(u.id, {}), flash_tag)

            solve = c.call("dwsim_solve_run", flowsheet_id=fid)
            if not solve.get("ok", True) or solve.get("error_count", 0):
                raise DwsimMcpError(f"solve failed: {solve.get('errors')}")
            results = {s.id: c.call("dwsim_stream_get_results", flowsheet_id=fid, name=s.id)
                       for s in fs.streams}
            # DWSIM identifies the hot side from the solved inlet temperatures.
            for u in fs.units:
                if u.type == "heat_exchanger":
                    hot = results[ins[u.id]["hot_in"]]["temperature_K"]
                    cold = results[ins[u.id]["cold_in"]]["temperature_K"]
                    if hot <= cold:
                        raise DwsimMcpError(f"{u.id}: hot inlet is not warmer than cold inlet")
            reactor_duties = {uid: sign * _read_energy_duty(c, fid, name)
                              for uid, (name, sign) in reactor_energies.items()}
            return results, reactor_duties
        finally:
            try:
                c.call("dwsim_flowsheet_close", flowsheet_id=fid)
            except (DwsimMcpError, OSError):
                pass


# ---------------------------------------------------------------------- translation

def _connections(fs: Flowsheet) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    ins: dict[str, dict[str, str]] = {}
    outs: dict[str, dict[str, str]] = {}
    for s in fs.streams:
        outs.setdefault(s.from_.unit, {})[s.from_.port] = s.id
        ins.setdefault(s.to.unit, {})[s.to.port] = s.id
    return ins, outs


def _internal_tags(fs: Flowsheet, prefix: str) -> Callable[[], str]:
    used = {s.id.casefold() for s in fs.streams}
    used.update(u.id.casefold() for u in fs.units)
    used.update(f"E_{u.id}".casefold() for u in fs.units)
    tags = (f"{prefix}_{i}" for i in itertools.count(1))

    def tag() -> str:
        return next(name for name in tags if name.casefold() not in used)

    return tag


def _check_conversion_reactor(u: Unit, components: set[str]) -> list[Issue]:
    issues = []
    thermal = sorted(u.specs.keys() & {"duty", "temperature"})
    if not thermal:
        issues.append(_issue("missing_spec", "unit", u.id, target=u.id, spec="temperature / duty", type=u.type))
    elif len(thermal) > 1:
        issues.append(_issue("conflicting_specs", "unit", u.id, target=u.id, specs=thermal))
    reactions = u.options.get("reactions")
    if not isinstance(reactions, list) or not reactions:
        return issues + [_issue("missing_spec", "unit", u.id, target=u.id, spec="reactions", type=u.type)]
    for rank, reaction in enumerate(reactions, start=1):
        stoich = reaction.get("stoichiometry") if isinstance(reaction, dict) else None
        if not isinstance(stoich, dict) or not stoich or any(
            not isinstance(value, (int, float)) or not math.isfinite(value) for value in stoich.values()
        ):
            issues.append(_issue("invalid_reaction", "unit", u.id, target=u.id, reaction=rank))
            continue
        unknown = sorted(stoich.keys() - components)
        if unknown:
            issues.append(_issue("unknown_component", "unit", u.id, target=u.id, components=unknown))
        key = reaction.get("key")
        if not isinstance(key, str) or stoich.get(key, 0) >= 0:
            issues.append(_issue("invalid_reaction_key", "unit", u.id, target=u.id, reaction=rank))
        conversion = reaction.get("conversion")
        if not isinstance(conversion, (int, float)) or not 0 <= conversion <= 1:
            issues.append(_issue("out_of_range", "unit", u.id, target=u.id,
                                 spec=f"conversion {rank}", min=0, max=1))
    return issues


def _check_equilibrium_reactor(u: Unit, components: set[str]) -> list[Issue]:
    issues = []
    thermal = sorted(u.specs.keys() & {"duty", "temperature"})
    if not thermal:
        issues.append(_issue("missing_spec", "unit", u.id, target=u.id, spec="temperature / duty", type=u.type))
    elif len(thermal) > 1:
        issues.append(_issue("conflicting_specs", "unit", u.id, target=u.id, specs=thermal))
    if u.options.get("phase", "gas") != "gas":
        issues.append(_issue("unsupported_spec", "unit", u.id, target=u.id, spec="phase",
                             type=u.type, engine="dwsim"))
    reactions = u.options.get("reactions")
    if not isinstance(reactions, list) or not reactions:
        return issues + [_issue("missing_spec", "unit", u.id, target=u.id, spec="reactions", type=u.type)]
    if len(reactions) != 1:
        return issues + [_issue("unsupported_spec", "unit", u.id, target=u.id, spec="reactions",
                                type=u.type, engine="dwsim")]
    reaction = reactions[0]
    stoich = reaction.get("stoichiometry") if isinstance(reaction, dict) else None
    if (not isinstance(stoich, dict) or not stoich
            or any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)
                   for v in stoich.values())
            or min(stoich.values()) >= 0 or max(stoich.values()) <= 0):
        return issues + [_issue("invalid_reaction", "unit", u.id, target=u.id, reaction=1)]
    unknown = sorted(stoich.keys() - components)
    if unknown:
        issues.append(_issue("unknown_component", "unit", u.id, target=u.id, components=unknown))
    ln_k = reaction.get("ln_k")
    if ln_k is not None and not (
        isinstance(ln_k, dict) and ln_k and ln_k.keys() <= {"a", "b", "c"}
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in ln_k.values())
    ):
        issues.append(_issue("invalid_option", "unit", u.id, target=u.id, option="ln_k 1"))
    return issues


def _gas_ln_k_expression(coefficients: dict[str, float], stoich: dict[str, float]) -> str:
    """Translate a validated OPD gas correlation from the 1 bar to the 1 atm standard state."""
    delta_n = math.fsum(stoich.values())
    a = float(coefficients.get("a", 0.0)) + delta_n * math.log(P_REF / _DWSIM_GAS_REFERENCE_PRESSURE)
    b = float(coefficients.get("b", 0.0))
    c = float(coefficients.get("c", 0.0))
    return f"({a!r}) + ({b!r}) / T + ({c!r}) * Log(T)"


def _build_reactor(c: DwsimMcpClient, fid: str, u: Unit, inlet: str, outlet: str,
                   names: dict[str, str], tag: Callable[[], str]) -> tuple[str, int] | None:
    equilibrium = u.type == "equilibrium_reactor"
    reaction_set, mixer, vapour, liquid = (tag() for _ in range(4))
    c.call("dwsim_reactionset_create", flowsheet_id=fid, name=reaction_set)
    for rank, reaction in enumerate(u.options["reactions"]):
        stoich = reaction["stoichiometry"]
        args = {"flowsheet_id": fid, "name": f"{reaction_set}_{rank}", "reaction_set": reaction_set,
                "rank": rank, "stoichiometry": {names[cid]: v for cid, v in stoich.items() if v != 0.0}}
        if equilibrium:
            base = min(stoich, key=stoich.__getitem__)
            if reaction.get("ln_k") is not None:
                args["lnkeq_expression"] = _gas_ln_k_expression(reaction["ln_k"], stoich)
            c.call("dwsim_reaction_add_equilibrium", **args, phase="Vapor", basis="fugacity",
                   base_compound=names[base])
        else:
            c.call("dwsim_reaction_add_conversion", **args, phase="Mixture", base_compound=names[reaction["key"]],
                   conversion=str(reaction["conversion"] * 100))
    for stream in (vapour, liquid):
        c.call("dwsim_stream_add_material", flowsheet_id=fid, name=stream)
    kind = "EquilibriumReactor" if equilibrium else "ConversionReactor"
    c.call("dwsim_unitop_add", flowsheet_id=fid, type=kind, name=u.id)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id,
           feed_stream=inlet, feed_port=0, product_stream=vapour, product_port=0)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id, product_stream=liquid, product_port=1)
    drop = u.specs.get("pressure_drop")
    properties = {"ReactionSetID": reaction_set, "ReactorOperationMode": "Adiabatic",
                  "DeltaP": drop.value if drop else 0.0}
    if equilibrium and u.options["reactions"][0].get("ln_k") is not None:
        # DWSIM compares a squared residual with this tolerance. Limit |ln(Q/K)| to about 1e-4.
        properties["InternalLoopTolerance"] = 1e-8
    duty = u.specs["duty"].value if "duty" in u.specs else 0.0
    specified_temperature = u.specs.get("temperature")
    energy = None
    if specified_temperature is not None or (equilibrium and duty != 0.0):
        energy_name = tag()
        c.call("dwsim_stream_add_energy", flowsheet_id=fid, name=energy_name)
        c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id, energy_feed=energy_name)
        energy = (energy_name, 1)
        if specified_temperature is not None:
            properties.update(ReactorOperationMode="OutletTemperature", OutletTemperature=specified_temperature.value)
        else:
            # The equilibrium solver uses the signed input while finding the temperature and extent together.
            c.call("dwsim_unitop_set", flowsheet_id=fid, name=energy_name, properties={"EnergyFlow": duty / 1000.0})
    c.call("dwsim_unitop_set", flowsheet_id=fid, name=u.id, properties=properties)
    c.call("dwsim_unitop_add", flowsheet_id=fid, type="Mixer", name=mixer)
    condition_products = not equilibrium and duty != 0.0
    mixed = outlet
    if condition_products:
        # DWSIM's reactor would apply heat at each reaction rank. Apply it once to the combined products.
        mixed = tag()
        c.call("dwsim_stream_add_material", flowsheet_id=fid, name=mixed)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=mixer,
           feed_stream=vapour, feed_port=0, product_stream=mixed, product_port=0)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=mixer, feed_stream=liquid, feed_port=1)
    if condition_products:
        energy = _add_duty_conditioner(c, fid, mixed, outlet, duty, 0.0, tag)
    return energy


def _build_gibbs(c: DwsimMcpClient, fid: str, u: Unit, inlet: str, outlet: str,
                 compounds: list[str], tag: Callable[[], str]) -> tuple[str, int]:
    vapour, liquid, energy, mixer = (tag() for _ in range(4))
    for stream in (vapour, liquid):
        c.call("dwsim_stream_add_material", flowsheet_id=fid, name=stream)
    c.call("dwsim_stream_add_energy", flowsheet_id=fid, name=energy)
    c.call("dwsim_unitop_add", flowsheet_id=fid, type="GibbsReactor", name=u.id)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id, feed_stream=inlet, feed_port=0,
           product_stream=vapour, product_port=0, energy_feed=energy)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id, product_stream=liquid, product_port=1)
    c.call("dwsim_reactor_set_compounds", flowsheet_id=fid, name=u.id, compounds=compounds)
    drop = u.specs.get("pressure_drop")
    c.call("dwsim_unitop_set", flowsheet_id=fid, name=u.id, properties={
        "ReactivePhaseBehavior": "Vapor", "ReactorOperationMode": "OutletTemperature",
        "OutletTemperature": u.specs["temperature"].value, "DeltaP": drop.value if drop else 0.0,
    })
    c.call("dwsim_unitop_add", flowsheet_id=fid, type="Mixer", name=mixer)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=mixer, feed_stream=vapour, feed_port=0,
           product_stream=outlet, product_port=0)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=mixer, feed_stream=liquid, feed_port=1)
    return energy, 1


def _read_energy_duty(c: DwsimMcpClient, fid: str, name: str) -> float:
    """Read power in W from a native energy stream."""
    result = c.call("dwsim_unitop_get_results", flowsheet_id=fid, name=name)
    scale = {"w": 1.0, "kw": 1000.0}
    for entry in result.get("properties", {}).values():
        unit = str(entry.get("units", "")).lower().strip()
        if unit in scale:
            try:
                duty = float(entry["value"]) * scale[unit]
            except (KeyError, TypeError, ValueError):
                break
            if math.isfinite(duty):
                return duty
    raise DwsimMcpError(f"{name}: DWSIM did not report a finite energy flow in W or kW")


def _add_recycles(c: DwsimMcpClient, fid: str, fs: Flowsheet,
                  outs: dict[str, dict[str, str]]) -> None:
    """Split OPD tear streams at native DWSIM recycle units.

    The downstream side keeps the OPD stream ID so reporting uses the converged stream.
    """
    edges = [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
    blocks = solve_plan([u.id for u in fs.units], edges)
    if not any(block.tears for block in blocks):
        return

    streams = {s.id: s for s in fs.streams}
    tag = _internal_tags(fs, "OPD_RECYCLE")

    for block in blocks:
        for stream_id in block.tears:
            stream = streams[stream_id]
            upstream, recycle = tag(), tag()
            c.call("dwsim_stream_add_material", flowsheet_id=fid, name=upstream)
            c.call("dwsim_unitop_add", flowsheet_id=fid, type="Recycle", name=recycle)
            c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=recycle,
                   feed_stream=upstream, feed_port=0, product_stream=stream_id, product_port=0)
            outs[stream.from_.unit][stream.from_.port] = upstream


def _port_order(ports: dict[str, str]) -> list[str]:
    """Mixer inlets 'in', 'in1', 'in2', … and splitter outlets in a stable order."""
    def key(p: str) -> tuple[int, str]:
        m = re.search(r"(\d+)$", p)
        return (int(m.group(1)) if m else 0, p)
    return sorted(ports, key=key)


def _build_unit(c: DwsimMcpClient, fid: str, u: Unit, ins: dict[str, str],
                outs: dict[str, str], flash_tag: Callable[[], str]) -> None:
    t, spec = u.type, {k: q.value for k, q in u.specs.items()}
    if t in ("feed", "product"):
        return

    def add(kind: str) -> None:
        c.call("dwsim_unitop_add", flowsheet_id=fid, type=kind, name=u.id)

    def connect(**kw: Any) -> None:
        c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=u.id, **kw)

    def setp(**props: Any) -> None:
        c.call("dwsim_unitop_set", flowsheet_id=fid, name=u.id, properties=props)

    def energy(port_kw: str) -> None:
        name = f"E_{u.id}"
        c.call("dwsim_stream_add_energy", flowsheet_id=fid, name=name)
        connect(**{port_kw: name})

    if t == "mixer":
        add("Mixer")
        for i, port in enumerate(_port_order(ins)):
            connect(feed_stream=ins[port], feed_port=i)
        connect(product_stream=outs["out"], product_port=0)
    elif t in ("splitter", "filter"):
        if t == "filter":
            spec = {"split_cake": spec["cake_liquid_fraction"]}
        add("Splitter")
        connect(feed_stream=ins["in"], feed_port=0)
        # DWSIM's split ratios are positional (SR1, SR2) and the last outlet takes the rest,
        # so the OPD outlet without a split_ spec is connected last.
        ordered = _port_order(outs)
        open_port = next(p for p in ordered if f"split_{p}" not in spec)
        ordered = [p for p in ordered if p != open_port] + [open_port]
        for i, port in enumerate(ordered):
            connect(product_stream=outs[port], product_port=i)
        props = {f"SR{i + 1}": spec[f"split_{p}"] for i, p in enumerate(ordered[:-1])}
        if props:
            setp(**props)
    elif t == "heater":
        add("Heater")
        connect(feed_stream=ins["in"], feed_port=0, product_stream=outs["out"], product_port=0)
        energy("energy_feed")
        props: dict[str, Any] = {"DeltaP": spec.get("pressure_drop", 0.0)}
        if "temperature" in spec:
            props.update(CalcMode="OutletTemperature", OutletTemperature=spec["temperature"])
        else:
            props.update(CalcMode="OutletVaporFraction", OutletVaporFraction=spec["vapor_fraction"])
        setp(**props)
    elif t == "valve":
        add("Valve")
        connect(feed_stream=ins["in"], feed_port=0, product_stream=outs["out"], product_port=0)
        if "pressure" in spec:
            setp(CalcMode="OutletPressure", OutletPressure=spec["pressure"])
        else:
            setp(CalcMode="DeltaP", DeltaP=spec["pressure_drop"])
    elif t == "flash":
        add("Vessel")
        inlet = ins["in"]
        override_tp = "temperature" in spec and "pressure" in spec
        if not override_tp:
            # The new vessel's default mode flashes at the conditioned feed's pressure and enthalpy.
            inlet = _condition_flash_feed(c, fid, inlet, spec, flash_tag)
        connect(feed_stream=inlet, feed_port=0, product_stream=outs["vapor"], product_port=0)
        connect(product_stream=outs["liquid"], product_port=1)
        if override_tp:
            energy("energy_feed")
            setp(OverrideT=True, FlashTemperature=spec["temperature"],
                 OverrideP=True, FlashPressure=spec["pressure"])
    elif t == "heat_exchanger":
        add("HeatExchanger")
        for port, side in enumerate(("cold", "hot")):
            connect(feed_stream=ins[f"{side}_in"], feed_port=port,
                    product_stream=outs[f"{side}_out"], product_port=port)
        if "hot_outlet_temperature" in spec:
            thermal = {"CalcMode": "CalcTempColdOut",
                       "HotSideOutletTemperature": spec["hot_outlet_temperature"]}
        elif "cold_outlet_temperature" in spec:
            thermal = {"CalcMode": "CalcTempHotOut",
                       "ColdSideOutletTemperature": spec["cold_outlet_temperature"]}
        elif "ua" in spec:
            # DWSIM takes U and A separately; OPD supplies their product.
            thermal = {"CalcMode": "CalcBothTemp_UA", "OverallCoefficient": spec["ua"], "Area1": 1.0}
        elif "u_overall" in spec:
            thermal = {"CalcMode": "CalcBothTemp_UA",
                       "OverallCoefficient": spec["u_overall"], "Area1": spec["area"]}
        else:
            thermal = {"CalcMode": "CalcBothTemp", "HeatDuty": spec["duty"] / 1000.0}
        setp(**thermal, HotSidePressureDrop=spec.get("hot_pressure_drop", 0.0),
             ColdSidePressureDrop=spec.get("cold_pressure_drop", 0.0))
    elif t in ("pump", "compressor"):
        add("Pump" if t == "pump" else "Compressor")
        connect(feed_stream=ins["in"], feed_port=0, product_stream=outs["out"], product_port=0)
        energy("energy_feed")
        efficiency_property = "Eficiencia" if t == "pump" else "AdiabaticEfficiency"
        props = {efficiency_property: 100.0 * spec.get("efficiency", 0.75)}
        if "pressure" in spec:
            outlet_property = "Pout" if t == "pump" else "POut"
            props.update(CalcMode="OutletPressure")
            props[outlet_property] = spec["pressure"]
        else:
            props.update(CalcMode="Delta_P", DeltaP=spec["pressure_increase"])
        setp(**props)


def _condition_flash_feed(c: DwsimMcpClient, fid: str, inlet: str, spec: dict[str, float],
                          new_tag: Callable[[], str]) -> str:
    """Apply the flash specs before the vessel splits the phases at inlet pressure and enthalpy."""
    if "pressure" in spec:
        adjusted = new_tag()
        c.call("dwsim_stream_add_material", flowsheet_id=fid, name=adjusted)
        _add_conditioning_unit(c, fid, "Valve", inlet, adjusted,
                               {"CalcMode": "OutletPressure", "OutletPressure": spec["pressure"]}, new_tag)
        inlet = adjusted

    outlet = new_tag()
    c.call("dwsim_stream_add_material", flowsheet_id=fid, name=outlet)
    drop = spec.get("pressure_drop", 0.0)
    if "duty" in spec:
        _add_duty_conditioner(c, fid, inlet, outlet, spec["duty"], drop, new_tag)
        return outlet
    properties: dict[str, Any] = {"DeltaP": drop, "Eficiencia": 100.0}
    if "temperature" in spec:
        properties.update(CalcMode="OutletTemperature", OutletTemperature=spec["temperature"])
    else:
        properties.update(CalcMode="OutletVaporFraction", OutletVaporFraction=spec["vapor_fraction"],
                          OutletVaporFractionMassBasis=False)
    _add_conditioning_unit(c, fid, "Heater", inlet, outlet, properties, new_tag, "energy_feed")
    return outlet


def _add_duty_conditioner(c: DwsimMcpClient, fid: str, inlet: str, outlet: str, duty: float,
                          drop: float, tag: Callable[[], str]) -> tuple[str, int]:
    if duty < 0.0:
        kind, mode, port, sign = "Cooler", "HeatRemoved", "energy_product", -1
    else:
        kind, mode, port, sign = "Heater", "HeatAdded", "energy_feed", 1
    energy = _add_conditioning_unit(c, fid, kind, inlet, outlet,
                                    {"CalcMode": mode, "DeltaQ": abs(duty) / 1000.0,
                                     "DeltaP": drop, "Eficiencia": 100.0}, tag, port)
    assert energy is not None
    return energy, sign


def _add_conditioning_unit(c: DwsimMcpClient, fid: str, kind: str, inlet: str, outlet: str,
                           properties: dict[str, Any], tag: Callable[[], str],
                           energy_port: str | None = None) -> str | None:
    unit = tag()
    c.call("dwsim_unitop_add", flowsheet_id=fid, type=kind, name=unit)
    c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=unit, feed_stream=inlet, feed_port=0,
           product_stream=outlet, product_port=0)
    energy = None
    if energy_port is not None:
        energy = tag()
        c.call("dwsim_stream_add_energy", flowsheet_id=fid, name=energy)
        c.call("dwsim_unitop_connect", flowsheet_id=fid, unitop=unit, **{energy_port: energy})
    c.call("dwsim_unitop_set", flowsheet_id=fid, name=unit, properties=properties)
    return energy


# ---------------------------------------------------------------------- results

def _phase(raw: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((p for p in raw.get("phases", []) if p.get("name", "").lower() == name), None)


def _stream_out(raw: dict[str, Any], ids: dict[str, str]) -> dict[str, Any]:
    F = float(raw.get("molar_flow_mol_s", 0.0))
    out: dict[str, Any] = {
        "temperature": _q(float(raw["temperature_K"]), "K"),
        "pressure": _q(float(raw["pressure_Pa"]), "Pa"),
        "molar_flow": _q(F, "mol/s"),
    }
    mix = _phase(raw, "mixture")
    if F > _ZERO_FLOW and mix is not None:
        vap = _phase(raw, "vapor")
        out["vapor_fraction"] = _q(float(vap["fraction"]) if vap else 0.0, "1")
        out["mole_fractions"] = {
            ids[name.lower()]: float(v["mole_fraction"])
            for name, v in mix.get("compounds", {}).items() if name.lower() in ids
        }
    return out


def _check_slurry_energy(fs, ins, outs, solids, raw, streams, units):
    for unit in fs.units:
        uid = unit.id
        if unit.type == "filter":
            sid = ins[uid]["in"]
            inlet = streams[sid]
            liquid_count = sum(
                phase.get("name", "").lower().replace(" ", "") in {"liquid1", "liquid2", "liquid3", "aqueous"}
                and float(phase.get("fraction", 0.0)) > 1e-9 for phase in raw[sid].get("phases", [])
            )
            if liquid_count > 1 or inlet.get("vapor_fraction", {}).get("value", 0.0) > 1e-9:
                raise slurry.SolidsError(uid, "Filter requires a single-liquid carrier.", "solids_filter_liquid")
        if unit.type not in {"heater", "mixer", "valve", "pump"}:
            continue
        incoming = [sid for sid in ins.get(uid, {}).values() if sid in solids]
        if not incoming:
            continue
        temperature = streams[outs[uid]["out"]]["temperature"]["value"]
        changes = [slurry._sensible_change(solids[sid], uid,
                                         temperature - streams[sid]["temperature"]["value"])
                   for sid in incoming]
        try:
            change = math.fsum(changes)
        except OverflowError as exc:
            raise slurry.SolidsError(uid, "Slurry sensible heat is outside the finite numeric range.") from exc
        if unit.type == "heater":
            duty = units[uid]["duty"]["value"] + change
            if not math.isfinite(duty):
                raise slurry.SolidsError(uid, "Slurry duty is outside the finite numeric range.")
            units[uid]["duty"] = _q(duty, "W")
        elif abs(change) > 1e-6:
            raise slurry.SolidsError(uid, "The DWSIM fluid solution does not close the slurry energy balance.")


def _enthalpy_flow(raw: dict[str, Any]) -> float:
    """W, from DWSIM's overall specific enthalpy (kJ/kg) and mass flow (kg/s)."""
    mix = _phase(raw, "mixture")
    if mix is None or float(raw.get("mass_flow_kg_s", 0.0)) <= 0:
        return 0.0
    return 1000.0 * float(mix["enthalpy_kJ_kg"]) * float(raw["mass_flow_kg_s"])


def _reaction_extents(u: Unit, feed: dict[str, Any], outlet: dict[str, Any]) -> dict[str, Any]:
    """Report sequential extents after checking them against DWSIM's solved component flows."""
    feed_flow = feed["molar_flow"]["value"]
    outlet_flow = outlet["molar_flow"]["value"]
    if feed_flow <= _ZERO_FLOW:
        return {}
    expected = {cid: x * feed_flow for cid, x in feed["mole_fractions"].items()}
    actual = {cid: x * outlet_flow for cid, x in outlet.get("mole_fractions", {}).items()}
    extents = {}
    for rank, reaction in enumerate(u.options["reactions"], start=1):
        stoich = reaction["stoichiometry"]
        if u.type == "equilibrium_reactor":
            key = max(stoich, key=lambda cid: abs(stoich[cid]))
            extent = (actual.get(key, 0.0) - expected.get(key, 0.0)) / stoich[key]
        else:
            key = reaction["key"]
            extent = reaction["conversion"] * expected.get(key, 0.0) / -stoich[key]
        for cid, coefficient in stoich.items():
            expected[cid] = expected.get(cid, 0.0) + coefficient * extent
        if min(expected.values()) < -1e-9 * feed_flow:
            raise DwsimMcpError(f"{u.id}: reaction {rank} overconsumes a reactant")
        extents[f"extent_{rank}"] = _q(extent, "mol/s")
    for cid in expected.keys() | actual.keys():
        if not math.isclose(actual.get(cid, 0.0), expected.get(cid, 0.0),
                            rel_tol=1e-3, abs_tol=1e-5 * feed_flow):
            raise DwsimMcpError(f"{u.id}: solved component balance mismatch for {cid}")
    return extents


def _unit_results(fs: Flowsheet, raw: dict[str, dict[str, Any]],
                  streams: dict[str, dict[str, Any]], reactor_duties: dict[str, float]) -> dict[str, dict[str, Any]]:
    ins, outs = _connections(fs)
    results: dict[str, dict[str, Any]] = {}
    for u in fs.units:
        i, o = ins.get(u.id, {}), outs.get(u.id, {})
        if u.type in ("heater", "flash", "pump", "compressor"):
            dh = (sum(_enthalpy_flow(raw[s]) for s in o.values())
                  - sum(_enthalpy_flow(raw[s]) for s in i.values()))
            first = streams[next(iter(o.values()))]
            r: dict[str, Any] = {"temperature": first["temperature"],
                                 "pressure": first["pressure"]}
            if u.type in ("pump", "compressor"):
                r["power"] = _q(dh, "W")
                r["pressure_increase"] = _q(first["pressure"]["value"]
                                            - streams[i["in"]]["pressure"]["value"], "Pa")
            else:
                r["duty"] = _q(dh, "W")
            if u.type == "flash":
                F = streams[i["in"]]["molar_flow"]["value"]
                r["vapor_fraction"] = _q(streams[o["vapor"]]["molar_flow"]["value"] / F
                                         if F > _ZERO_FLOW else 0.0, "1")
            elif "vapor_fraction" in first:
                r["vapor_fraction"] = first["vapor_fraction"]
            results[u.id] = r
        elif u.type in _REACTORS:
            out = streams[o["out"]]
            if u.type in ("equilibrium_reactor", "gibbs_reactor") and out["molar_flow"]["value"] > _ZERO_FLOW:
                if out.get("vapor_fraction", {}).get("value", 0.0) < 0.99:
                    raise DwsimMcpError(f"{u.id}: expected a gas-phase equilibrium product")
            duty = reactor_duties.get(u.id, 0.0)
            if "duty" in u.specs and not math.isclose(duty, u.specs["duty"].value, rel_tol=1e-3, abs_tol=1e-5):
                raise DwsimMcpError(f"{u.id}: solved heat duty differs from specification")
            results[u.id] = {key: out[key] for key in ("temperature", "pressure", "vapor_fraction") if key in out}
            results[u.id]["duty"] = _q(duty, "W")
            if u.type != "gibbs_reactor":
                results[u.id].update(_reaction_extents(u, streams[i["in"]], out))
            if u.type == "equilibrium_reactor":
                coefficients = u.options["reactions"][0].get("ln_k")
                if coefficients is not None:
                    try:
                        k = math.exp(correlation_ln_k(coefficients, out["temperature"]["value"]))
                    except (OverflowError, ValueError, ZeroDivisionError) as exc:
                        raise DwsimMcpError(f"{u.id}: invalid equilibrium constant at solved temperature") from exc
                    if not math.isfinite(k) or k <= 0.0:
                        raise DwsimMcpError(f"{u.id}: invalid equilibrium constant at solved temperature")
                    results[u.id]["equilibrium_constant_1"] = _q(k, "1")
        elif u.type == "heat_exchanger":
            cold_duty = _enthalpy_flow(raw[o["cold_out"]]) - _enthalpy_flow(raw[i["cold_in"]])
            results[u.id] = {
                "duty": _q(cold_duty, "W"),
                "hot_outlet_temperature": streams[o["hot_out"]]["temperature"],
                "cold_outlet_temperature": streams[o["cold_out"]]["temperature"],
                "hot_pressure_drop": _q(streams[i["hot_in"]]["pressure"]["value"]
                                        - streams[o["hot_out"]]["pressure"]["value"], "Pa"),
                "cold_pressure_drop": _q(streams[i["cold_in"]]["pressure"]["value"]
                                         - streams[o["cold_out"]]["pressure"]["value"], "Pa"),
            }
        elif u.type == "valve":
            out_s, in_s = streams[o["out"]], streams[i["in"]]
            results[u.id] = {
                "temperature": out_s["temperature"],
                "pressure": out_s["pressure"],
                "pressure_drop": _q(in_s["pressure"]["value"] - out_s["pressure"]["value"], "Pa"),
                **({"vapor_fraction": out_s["vapor_fraction"]} if "vapor_fraction" in out_s else {}),
            }
        elif u.type == "mixer":
            out_s = streams[o["out"]]
            results[u.id] = {"temperature": out_s["temperature"], "pressure": out_s["pressure"]}
        elif u.type == "splitter":
            F = streams[i["in"]]["molar_flow"]["value"]
            if F > _ZERO_FLOW:
                results[u.id] = {f"split_{p}": _q(streams[s]["molar_flow"]["value"] / F, "1")
                                 for p, s in o.items()}
    return results
