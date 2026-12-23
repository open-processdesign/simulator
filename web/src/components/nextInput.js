import { showOnCanvas } from "@/state/SelectionProvider";
/** The next thing the user has to enter: components first, then the first incomplete unit or stream. */
export function nextInput(doc, issues) {
    if (doc.components.length === 0)
        return { view: "components" };
    for (const issue of issues ?? []) {
        const { kind, id } = issue.target ?? {};
        if (issue.severity === "error" && id && (kind === "unit" || kind === "stream"))
            return { view: "flowsheet", target: { kind, id } };
    }
    return null;
}
export function goToNextInput(next, setSelection) {
    if (next.view === "components")
        window.location.hash = "#/components";
    else
        showOnCanvas(setSelection, next.target);
}
