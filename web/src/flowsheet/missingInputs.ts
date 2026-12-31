import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet, Unit } from "@/opd/types";
import { feedState } from "@/state/feedState";
import { splitBasisOf } from "./portSpec";
import { unitDef, type SpecGroup } from "./catalog";
import type { RateLaw } from "./RateLawTerms";
import { issuesForUnit } from "./useIssues";

/** Rates per kg of catalyst size the reactor by its catalyst mass; the volume is then optional. */
const byCatalyst = (unit: Unit) => {
  const laws = unit.type === "cstr" || unit.type === "pfr" ? (unit.options?.reactions as RateLaw[] | undefined) ?? [] : [];
  return laws.length > 0 && laws.every((law) => law.per === "catalyst_mass");
};

/** The spec groups of a unit with its present options: a column with a target finds one of its values itself. */
export function specGroups(unit: Unit): SpecGroup[] {
  const metric = unit.type === "distillation_column" ? unit.options?.column_target_metric : undefined;
  const adjusted = metric === "purity" ? "reflux_ratio" : metric === "recovery" ? "distillate_rate" : undefined;
  const optionalVolume = byCatalyst(unit);
  return (unitDef(unit.type)?.groups ?? []).filter((g) => g.key !== adjusted)
    .map((g) => (g.key === "volume" && optionalVolume ? { ...g, optional: true } : g));
}

export function groupRequired(unit: Unit, group: SpecGroup) {
  // Geometry or a U/A pair can determine the duty of a heat exchanger.
  const sized = unit.options?.geometry !== undefined || unit.specs?.u_overall !== undefined || unit.specs?.area !== undefined;
  return !group.optional || (group.key === "hx_spec" && !sized);
}

/** Required inputs without a value, as far as the form itself knows; for the seconds before the engine can say. */
function emptyInForm(unit: Unit, doc: Flowsheet): string[] {
  if (unit.type !== "feed") {
    if (unit.type === "pump" && unit.options?.switched_off === true) return [];
    const missing = specGroups(unit).filter((g) => groupRequired(unit, g) && !g.options.some((o) => unit.specs?.[o] !== undefined)).flatMap((g) => g.options);
    if (unit.type === "heat_exchanger") {
      const pair = ["u_overall", "area"];
      if (pair.some((name) => unit.specs?.[name])) missing.push(...pair.filter((name) => !unit.specs?.[name]));
    }
    return missing;
  }
  const state = feedState(doc, unit);
  return [
    ...(state?.temperature || state?.vapor_fraction ? [] : ["temperature", "vapor_fraction"]),
    ...(["pressure", "molar_flow", "mole_fractions"] as const).filter((name) => !state?.[name]),
  ];
}

/** Names of the required inputs a unit still misses, any one of those that exclude each other. A feed's are on its stream. */
export function missingInputs(unit: Unit, doc: Flowsheet, issues: EngineIssue[] | null): string[] {
  if (!issues || (unit.type === "feed" && !doc.streams.some((s) => s.from.unit === unit.id))) return emptyInForm(unit, doc);
  return issuesForUnit(unit.id, doc, issues).filter((i) => i.severity === "error").flatMap((i) =>
    i.code === "missing_spec" ? String(i.params?.spec ?? "").split(" / ")
      : i.code === "split_needs_one_open_outlet" ? doc.streams.filter((s) => s.from.unit === unit.id).map((s) => `${splitBasisOf(unit)}${s.from.port}`)
      : []);
}
