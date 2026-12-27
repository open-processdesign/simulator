"""Calculation steps of the properties of a solved stream (T1409, D918).

`stream_properties` hands over the phases and volumes it has just used; the steps show them and the values of the stream table.
Equations and sources by family of methods: ideal and activity-coefficient methods (K = γ Psat/P, liquid enthalpy from the heat of
vaporisation and the excess enthalpy), equations of state (K and enthalpy from the same equation), K-values of the user,
Grayson–Streed and IAPWS-IF97. The phases are those of the flash that `stream_properties` accepts, whose enthalpy is within
1 J/mol of that of the stream.
"""

from __future__ import annotations

import math
from typing import Any

from .adapters.trace import PACKAGE_REFERENCES, k_value_family, q, step, table, trace


def _phases(notes: dict[str, Any]) -> list[tuple[str, float, Any]]:
    """Name, molar share and phase; a trace that `stream_properties` ignores is left out."""
    vf, found = notes["vapor_fraction"], notes["found"]
    gas, liquid = notes["gas"], getattr(found, "liquid0", None)
    if vf in (0.0, 1.0) and not notes["two_liquids"]:
        return [("vapor", 1.0, gas)] if vf else [("liquid", 1.0, liquid)]
    if not notes["two_liquids"]:
        return [("vapor", vf, gas), ("liquid", 1 - vf, liquid)]
    names = iter(("liquid", "second_liquid"))
    return [("vapor" if phase is gas else next(names), share, phase) for phase, share in zip(found.phases, found.betas) if share > 1e-9]


def _enthalpy(package: str, phases: list[tuple[str, float, Any]], molar_enthalpy: float, flow: float) -> dict[str, Any]:
    values = {"molar_enthalpy": q(molar_enthalpy, "J/mol"), "molar_flow": q(flow, "mol/s"), "enthalpy_flow": q(flow * molar_enthalpy, "W")}
    if package == "IAPWS97":
        return step("stream.enthalpy_steam", values, table([("phase_fraction", "1"), ("h", "J/mol")], [(n, [b, p.H()]) for n, b, p in phases]))
    rows = [(name, [share, phase.H_ideal_gas(), phase.H_dep(), phase.H()]) for name, share, phase in phases]
    family = "activity" if k_value_family(package) in ("ideal", "activity", "curve") else "eos"
    return step(f"stream.enthalpy_{family}", values, table(
        [("phase_fraction", "1"), ("ideal_gas_enthalpy", "J/mol"), ("enthalpy_departure", "J/mol"), ("h", "J/mol")], rows))


def stream(th: Any, state: Any, notes: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    """`notes` from `stream_properties`, `out` its answer."""
    molar_mass = out["molar_mass"]
    steps = [step("stream.molar_mass", {"molar_mass": molar_mass, "molar_flow": q(state.F, "mol/s"), "mass_flow": out["mass_flow"]}, table(
        [("z", "1"), ("component_molar_mass", "kg/mol"), ("mass_fraction", "1")],
        [(cid, [z, m / 1000, w]) for cid, z, m, w in zip(th.ids, state.zs, th.constants.MWs, out["mass_fractions"].values())]))]
    references = []
    if "found" in notes:
        package, phases = th.package, _phases(notes)
        names = [name for name, _, _ in phases]
        split = "single" if len(phases) == 1 else "liquids" if "second_liquid" in names else "two"
        steps.insert(0, step(f"stream.phases_{split}", {"temperature": q(state.T, "K"), "pressure": q(state.P, "Pa"), "vapor_fraction": q(state.VF or 0.0, "1")},
                             table([("phase_fraction", "1")], [(name, [share]) for name, share, _ in phases])))
        if split == "two" and package != "IAPWS97":
            (_, _, gas), (_, _, liquid) = phases
            rows = [(cid, [z, x, y, y / x]) for cid, z, x, y in zip(th.ids, state.zs, liquid.zs, gas.zs) if z > 0 and x > 0 and y > 0]
            steps.insert(1, step(f"flash.k_values_{k_value_family(package)}", None, table([("z", "1"), ("x", "1"), ("y", "1"), ("K", "1")], rows)))
        enthalpy = th.enthalpy_package
        steps.append(_enthalpy(enthalpy, phases, state.H, state.F))
        references = [PACKAGE_REFERENCES[p] for p in dict.fromkeys((package, enthalpy)) if p in PACKAGE_REFERENCES]
        if "density" in out:
            volumes = notes["volumes"]
            total = math.fsum(share * V for _, share, V in volumes)
            source = "method" if all(name == "vapor" for name, _, _ in volumes) else notes["liquid_volume"]
            steps.append(step(f"stream.density_{source}", {
                "molar_mass": molar_mass, "molar_volume": q(total, "m3/mol"), "density": out["density"], "molar_flow": q(state.F, "mol/s"), "volumetric_flow": out["volumetric_flow"],
            }, table([("phase_fraction", "1"), ("molar_volume", "m3/mol")], [(name, [share, V]) for name, share, V in volumes])))
        if "molar_heat_capacity" in out:
            kind = "steam" if package == "IAPWS97" else "gas" if names == ["vapor"] else "liquid"
            ideal = {"ideal_gas_heat_capacity": q(phases[0][2].Cp_ideal_gas(), "J/mol/K")} if kind == "gas" else {}
            steps.append(step(f"stream.heat_capacity_{kind}", {"temperature": q(state.T, "K"), **ideal, "molar_heat_capacity": out["molar_heat_capacity"]}))
    return trace(steps, references)
