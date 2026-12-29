import type { TFunction } from "i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet, Unit } from "@/opd/types";
import { unitDef } from "../catalog";
import { missingInputs, specGroups } from "../missingInputs";
import { issueText } from "../SidePanel";
import { issuesForUnit } from "../useIssues";

/** One thing that keeps a unit from being calculated, and where in its window it is put right. */
export interface Todo { text: string; fields: string[]; port?: string; /** Put right by another property method, not in the window. */ method?: true }

/** Issues of a unit that its property method causes. */
const METHOD = new Set(["multiphase_package", "gibbs_requires_ideal", "brine_method"]);

const inputName = (t: TFunction, name: string) => name.startsWith("split_")
  ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) })
  : t([`flowsheet.specs.${name}`, `unit_models.${name}`, `quantities.${name}`], { defaultValue: name.replace(/_/g, " ") });

/** What a unit still needs, in words; empty when it is ready. The engine decides; until it has answered, the form does. */
export function unitTodo(t: TFunction, unit: Unit, doc: Flowsheet, issues: EngineIssue[] | null): Todo[] {
  const missing = (fields: string[]): Todo => ({ fields, text: t("equipment_window.missing", { name: fields.map((f) => inputName(t, f)).join(` ${t("equipment_window.or")} `) }) });
  if (!issues) {
    const names = missingInputs(unit, doc, null);
    const groups = specGroups(unit).map((g) => g.options).filter((options) => options.some((o) => names.includes(o)));
    return groups.length ? groups.map(missing) : names.map((name) => missing([name]));
  }
  const todo = issuesForUnit(unit.id, doc, issues).filter((i) => i.severity === "error").map((issue): Todo => {
    const { spec, option, port } = issue.params ?? {};
    if (issue.code === "missing_spec") return missing(String(spec ?? "").split(" / "));
    if (issue.code === "choose_component") return missing([String(option)]);
    if (METHOD.has(issue.code)) return { text: issueText(t, issue), fields: [], method: true };
    if (issue.code === "multistream_open") return { text: issueText(t, issue), fields: unitDef(unit.type)!.outlets.map((p) => `outlet_temperature_${p.replace(/_out$/, "")}`) };
    if (issue.code === "unconnected_port") return { fields: [], port: String(port), text: t("equipment_window.unconnected", { port: t(`flowsheet.ports.${port}`) }) };
    if (issue.code === "split_needs_one_open_outlet") return { text: issueText(t, issue), fields: missingInputs(unit, doc, [issue]) };
    return { text: issueText(t, issue), fields: [spec, option].filter((x) => typeof x === "string") };
  });
  // Values first: a line can also be drawn later on the sheet.
  return [...todo.filter((x) => !x.port), ...todo.filter((x) => x.port)];
}

/** Where a missing input can be typed: its empty field, else the part of the window that holds it. */
export function findField(root: Element, { fields, port }: Todo): HTMLElement | undefined {
  const all = (selector: string) => [...root.querySelectorAll<HTMLElement>(selector)];
  const control = (place?: Element) => place?.querySelector<HTMLElement>("select:enabled, input:enabled, button:enabled") ?? undefined;
  if (port) return control(all("[data-port]").find((x) => x.dataset.port === port));
  const own = all("input[data-field]:enabled, select[data-field]:enabled").filter((x) => fields.includes(x.dataset.field!));
  return own.find((x) => !(x as HTMLInputElement).value.trim()) ?? own[0]
    ?? control(all("[data-holds]").find((x) => x.dataset.holds!.split(" ").some((name) => fields.includes(name))));
}
