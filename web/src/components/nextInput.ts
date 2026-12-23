import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { showOnCanvas, type Selection } from "@/state/SelectionProvider";

export type NextInput = { view: "components" } | { view: "flowsheet"; target: NonNullable<Selection> };

/** The next thing the user has to enter: components first, then the first incomplete unit or stream. */
export function nextInput(doc: Flowsheet, issues: EngineIssue[] | null): NextInput | null {
  if (doc.components.length === 0) return { view: "components" };
  for (const issue of issues ?? []) {
    const { kind, id } = issue.target ?? {};
    if (issue.severity === "error" && id && (kind === "unit" || kind === "stream")) return { view: "flowsheet", target: { kind, id } };
  }
  return null;
}

export function goToNextInput(next: NextInput, setSelection: (s: Selection) => void) {
  if (next.view === "components") window.location.hash = "#/components";
  else showOnCanvas(setSelection, next.target);
}
