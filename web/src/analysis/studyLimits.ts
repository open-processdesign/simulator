import type { Flowsheet, StudyVariable } from "@/opd/types";
import { inputOptions, keyOf } from "./study";

export function independentInputs(doc: Flowsheet) {
  const study = doc.study;
  const written = new Set([
    ...study?.sets?.map(s => keyOf(s.destination)) ?? [],
    ...study?.adjust?.map(a => keyOf(a.variable)) ?? [],
    ...study?.formulas?.flatMap(f => f.destination ? [keyOf(f.destination)] : []) ?? [],
  ]);
  return inputOptions(doc).filter(o => !written.has(keyOf(o.variable)));
}

// Mirror the reference adapter's input checks. Never infer a property bank's range.
export function domain(doc: Flowsheet, v: StudyVariable) {
  const field = v.field;
  const unit = v.kind === "unit" && doc.units.find(u => u.id === v.id);
  const positive = (reason: string, min = 0) => ({ reason, range: `> ${min}`, accepts: (x: number) => x > min });
  if (field === "temperature") return positive("temperature");
  if (field === "pressure") return positive("pressure");
  if (field === "molar_flow") return { reason: "flow", range: "≥ 0", accepts: (x: number) => x >= 0 };
  if (field === "vapor_fraction") return { reason: "fraction", range: "[0, 1]", accepts: (x: number) => x >= 0 && x <= 1 };
  if (field === "efficiency") return { reason: "efficiency", range: "(0, 1]", accepts: (x: number) => x > 0 && x <= 1 };
  if (field === "reflux_ratio_factor") return positive("factor", 1);
  if (unit && unit.type === "distillation_column") {
    const specs = unit.specs ?? {};
    const internal = (k: string) => k.startsWith("feed_stage") || k.endsWith("_stage");
    if (internal(field) && specs.number_of_stages) {
      const max = specs.number_of_stages.value - 1;
      return { reason: "tray", range: `[2, ${max}]`, accepts: (x: number) => Number.isInteger(x) && x >= 2 && x <= max };
    }
    if (field === "number_of_stages") {
      const min = Math.max(3, ...Object.entries(specs).flatMap(([k, q]) => internal(k) ? [q.value + 1] : []));
      return { reason: "count", range: `≥ ${min}`, accepts: (x: number) => Number.isInteger(x) && x >= min };
    }
    if (field === "reflux_ratio" || field === "distillate_rate") return positive("column");
  }
  return { reason: "unknown", range: "", accepts: Number.isFinite };
}

export function validRange(doc: Flowsheet, variable?: StudyVariable, lower?: number, upper?: number) {
  if (!variable || lower === undefined || upper === undefined || !(lower < upper)) return false;
  const rule = domain(doc, variable);
  return [lower, upper].every(x => Number.isFinite(x) && rule.accepts(x));
}
