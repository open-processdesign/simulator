"""T318. Interpret the runtime envelope without solving or changing the document.

Step keys refer to the existing trace catalogue. Check identifiers are suggestions,
never inferred root causes. Evidence indices are zero-based within a unit's trace.
"""
from copy import deepcopy
from typing import Any

_CHECKS = {
    "missing_spec": ["supply_required_spec"],
    "non_si_unit": ["convert_input_to_si"],
    "out_of_range": ["check_units_and_bounds"],
    "unconnected_port": ["connect_required_port"],
    "missing_binary_parameter": ["verify_pair_and_property_method"],
    "unknown_component_data": ["verify_component_identifier"],
    "pump_vapor_inlet": ["inspect_inlet_phase", "compare_inlet_pressure_to_bubble_pressure"],
    "pressure_gas_required": ["inspect_inlet_phase"],
    "temperature_cross": ["compare_terminal_temperatures", "review_specified_duty"],
    "reaction_overconsumes": ["check_limiting_reactant", "review_conversion_basis"],
    "unbalanced_reaction": ["check_element_balance"],
    "recycle_not_converged": ["inspect_tear_estimate", "check_purge_and_accumulation"],
    "unsupported_thermo": ["check_property_method_support"],
}


def explain(run: dict[str, Any]) -> dict[str, Any]:
    """Accept runtime.simulate output. Never explain stale results after failure."""
    diagnostics = [
        {"issue": deepcopy(issue), "checks": list(_CHECKS.get(issue["code"], ["inspect_issue"]))}
        for issue in run["issues"]
    ]
    answer = {"status": "failed", "diagnostics": diagnostics, "units": {}}
    if run["converged"] is not True:
        return answer
    results = run["document"].get("results") or {}
    traces = results.get("traces", {})
    units = results.get("units", {})
    answer["status"] = "converged"
    for uid in dict.fromkeys([*units, *traces]):
        trace = traces.get(uid, {})
        steps = trace.get("steps", [])
        findings = []
        for index, step in enumerate(steps):
            values = step.get("values", {})
            if step["key"] == "common.energy_balance" and "duty" in values:
                name = "duty"
                q = values[name]["value"]
                key = "heat_added" if q > 0 else "heat_removed" if q < 0 else "zero_duty"
            elif step["key"] == "flash.rachford_rice" and "vapor_fraction" in values:
                name = "vapor_fraction"
                vf = values[name]["value"]
                if not 0 <= vf <= 1:
                    key = "invalid_fraction"
                else:
                    key = "liquid" if vf == 0 else "vapor" if vf == 1 else "two_phase"
            else:
                continue
            findings.append({"key": key, "step": index, "quantity": name})
        answer["units"][uid] = {
            "status": "traced" if steps else "no_trace",
            "references": list(trace.get("references", [])),
            "steps": deepcopy(steps),
            "findings": findings,
        }
    return answer
