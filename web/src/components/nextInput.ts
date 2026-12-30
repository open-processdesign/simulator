import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { showOnCanvas, type Selection, type SettingsTab, type SettingsTarget } from "@/state/SelectionProvider";
import { findField } from "@/flowsheet/window/status";
import { loadSettingsWindow } from "@/views";

export type NextInput = { view: "components" } | { view: "flowsheet"; target: NonNullable<Selection>; fields: string[]; port?: string };

export function issueInput(issue: EngineIssue, allowOtherSeverities = false): NextInput | null {
  if (issue.code === "no_components") return { view: "components" };
  const { kind, id } = issue.target ?? {};
  const { spec, option, port } = issue.params ?? {};
  return (issue.severity === "error" || allowOtherSeverities) && id && (kind === "unit" || kind === "stream")
    ? { view: "flowsheet", target: { kind, id }, fields: String(spec ?? option ?? "").split(" / "),
      port: typeof port === "string" ? port : undefined } : null;
}

/** The next thing the user has to enter: components first, then the first incomplete unit or stream. */
export function nextInput(doc: Flowsheet, issues: EngineIssue[] | null): NextInput | null {
  if (doc.components.length === 0) return { view: "components" };
  for (const issue of issues ?? []) {
    const next = issueInput(issue);
    if (next) return next;
  }
  return null;
}

export function goToNextInput(next: NextInput, setSelection: (s: Selection) => void, setSettings?: (target: SettingsTarget) => void) {
  if (next.view === "components") window.location.hash = "#/components";
  else {
    showOnCanvas(setSelection, next.target);
    if (!setSettings) {
      setTimeout(() => focusInput(next.fields, next.port), 80);
      return;
    }
    setSettings({ ...next.target, tab: "inputs" });
    const scheduleFocus = () => {
      setTimeout(() => focusInput(next.fields, next.port, (tab) => setSettings({ ...next.target, tab })), 80);
    };
    void loadSettingsWindow().then(scheduleFocus, scheduleFocus);
  }
}

/** Puts the cursor into the first empty one of these inputs, in the settings window or the side panel; else shows what is missing. */
function focusInput(fields: string[], port?: string, showTab?: (tab: SettingsTab) => void) {
  const places = [...document.querySelectorAll<HTMLElement>(".settings-window")];
  if (!places.length) places.push(...document.querySelectorAll<HTMLElement>("[data-inspector]"));
  const found = places.map((place) => findField(place, { fields, port, text: "" })).find(Boolean);
  const shown = found ?? places.flatMap((place) => [...place.querySelectorAll<HTMLElement>("[data-issues]")])[0] ?? places[0];
  const focus = () => {
    shown?.scrollIntoView?.({ block: "center" });
    (found ?? places[0])?.focus({ preventScroll: true });
  };
  const section = found?.closest<HTMLElement>("[data-section]");
  if (section?.hidden && showTab) {
    showTab(section.dataset.section as SettingsTab);
    requestAnimationFrame(focus);
  } else focus();
}
