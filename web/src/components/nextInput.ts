import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { showOnCanvas, type Selection } from "@/state/SelectionProvider";

export type NextInput = { view: "components" } | { view: "flowsheet"; target: NonNullable<Selection>; /** The inputs that would do, as the engine names them. */ fields: string[] };

/** The next thing the user has to enter: components first, then the first incomplete unit or stream. */
export function nextInput(doc: Flowsheet, issues: EngineIssue[] | null): NextInput | null {
  if (doc.components.length === 0) return { view: "components" };
  for (const issue of issues ?? []) {
    const { kind, id } = issue.target ?? {};
    if (issue.severity === "error" && id && (kind === "unit" || kind === "stream")) return { view: "flowsheet", target: { kind, id }, fields: String(issue.params?.spec ?? "").split(" / ") };
  }
  return null;
}

export function goToNextInput(next: NextInput, setSelection: (s: Selection) => void) {
  if (next.view === "components") window.location.hash = "#/components";
  else {
    showOnCanvas(setSelection, next.target);
    setTimeout(() => focusInput(next.fields), 80); // once the panel shows the unit
  }
}

/** The first empty one of these inputs on the page, or the choice that brings it, where the form shows none yet. */
export function emptyInput(places: Element[], fields: string[]): HTMLInputElement | undefined {
  const all = (selector: string) => places.flatMap((place) => [...place.querySelectorAll<HTMLInputElement>(selector)]);
  return all("input[data-field]:enabled").find((input) => fields.includes(input.dataset.field!) && input.value.trim() === "")
    ?? all("input[data-choice]:enabled").find((input) => fields.includes(input.dataset.choice!));
}

/** Puts the cursor into the first empty one of these inputs, in the settings window or the side panel; else shows what is missing. */
function focusInput(fields: string[]) {
  const places = [...document.querySelectorAll<HTMLElement>(".settings-window, [data-inspector]")];
  const found = emptyInput(places, fields);
  const shown = found ?? places.flatMap((place) => [...place.querySelectorAll<HTMLElement>("[data-issues]")])[0] ?? places[0];
  shown?.scrollIntoView?.({ block: "center" });
  (found ?? places[0])?.focus({ preventScroll: true });
}
