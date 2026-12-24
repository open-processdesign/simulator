"""T318. Interpret the runtime envelope without solving or changing the document.

Step keys refer to the existing trace catalogue. Check identifiers are suggestions, in the order
in which they are worth trying,
never inferred root causes. Evidence indices are zero-based within a unit's trace.
"""
from copy import deepcopy
from typing import Any

_CHECKS = {
    "missing_spec": ["supply_required_spec"],
    "conflicting_specs": ["keep_one_spec"],
    "non_si_unit": ["convert_input_to_si"],
    "out_of_range": ["check_units_and_bounds"],
    "unconnected_port": ["connect_required_port"],
    "missing_binary_parameter": ["verify_pair_and_property_method"],
    "estimated_binary_parameters": ["verify_pair_and_property_method"],
    "uniquac_disagrees": ["verify_pair_and_property_method"],
    "unknown_component_data": ["verify_component_identifier"],
    "unsupported_thermo": ["check_property_method_support"],
    "calculation_failed": ["inspect_inlet_state", "check_property_method_support", "solve_unit_alone"],
    "pump_vapor_inlet": ["inspect_inlet_phase", "compare_inlet_pressure_to_bubble_pressure"],
    "pressure_gas_required": ["inspect_inlet_phase", "separate_liquid_first"],
    "compressor_liquid_inlet": ["inspect_inlet_phase", "separate_liquid_first"],
    "compressor_pressure": ["compare_inlet_and_outlet_pressure"],
    "expander_pressure": ["compare_inlet_and_outlet_pressure"],
    "temperature_cross": ["compare_terminal_temperatures", "review_specified_duty"],
    "internal_temperature_cross": ["inspect_heating_curve", "review_specified_duty"],
    "co_current_cross": ["compare_terminal_temperatures", "try_counter_current"],
    "low_f_correction": ["try_counter_current"],
    "hx_empty_side": ["trace_flow_upstream"],
    "column_empty_feed": ["trace_flow_upstream"],
    "column_not_converged": ["compare_distillate_with_light_components", "raise_reflux_or_stages", "start_from_shortcut_column"],
    "column_target_unreachable": ["compare_distillate_with_light_components", "raise_reflux_or_stages", "look_for_azeotrope"],
    "column_rmin_invalid": ["check_keys", "look_for_azeotrope"],
    "keys_not_volatile": ["check_keys", "look_for_azeotrope"],
    "reaction_overconsumes": ["check_limiting_reactant", "review_conversion_basis"],
    "unbalanced_reaction": ["check_element_balance"],
    "yield_elements": ["check_element_balance"],
    "recycle_not_converged": ["check_purge_and_accumulation", "inspect_tear_estimate", "open_solution_check"],
}
#: Steps whose heat the user reads as "added" or "removed".
_DUTY_STEPS = {"common.energy_balance", "reactor.specified_heat", "reactor.fixed_temperature"}
#: Steps that find the phase of an outlet.
_PHASE_STEPS = {"flash.rachford_rice", "common.flash_pt", "common.flash_pvf", "common.flash_duty", "common.flash_ph"}


def _finding(key: str, values: dict[str, Any]) -> tuple[str, str] | None:
    """What the numbers of one step say: (finding, quantity it is read from)."""
    if key in _DUTY_STEPS and "duty" in values:
        q = values["duty"]["value"]
        return ("heat_added" if q > 0 else "heat_removed" if q < 0 else "zero_duty"), "duty"
    if key in _PHASE_STEPS and "vapor_fraction" in values:
        vf = values["vapor_fraction"]["value"]
        if not 0 <= vf <= 1:
            return "invalid_fraction", "vapor_fraction"
        return ("liquid" if vf == 0 else "vapor" if vf == 1 else "two_phase"), "vapor_fraction"
    if key.startswith("exchanger.lmtd_") and {"approach_hot_end", "approach_cold_end"} <= values.keys():
        hot, cold = values["approach_hot_end"]["value"], values["approach_cold_end"]["value"]
        if hot != cold:
            end = "hot" if hot < cold else "cold"
            return f"closest_at_{end}_end", f"approach_{end}_end"
    return None


def explain(run: dict[str, Any]) -> dict[str, Any]:
    """Accept runtime.simulate output. Never explain stale results after failure."""
    diagnostics = [
        {"issue": deepcopy(issue), "checks": list(_CHECKS.get(issue["code"], []))}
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
            if found := _finding(step["key"], step.get("values", {})):
                findings.append({"key": found[0], "step": index, "quantity": found[1]})
        answer["units"][uid] = {
            "status": "traced" if steps else "no_trace",
            "references": list(trace.get("references", [])),
            "steps": deepcopy(steps),
            "findings": findings,
        }
    return answer
