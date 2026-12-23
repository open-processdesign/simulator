import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { EXAMPLES } from "@/examples";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
/**
 * First-run tour (T134, D054): a short, skippable walk through the usual way through a case
 * on the flash-drum example. Shown once per browser on an empty process; File → Take the tour
 * starts it again. A docked card (not a modal), so the app stays usable during the tour.
 */
export const TOUR_KEY = "opd.tour";
export const START_TOUR = "opd:start-tour";
const EXAMPLE = "flash-drum.opd.json";
export const TOUR_STEPS = [
    { key: "canvas", target: "canvas", view: "flowsheet" },
    { key: "components", target: "components", view: "components" },
    { key: "thermo", target: "thermo", view: "thermo" },
    { key: "run", target: "run", view: "flowsheet" },
    { key: "results", target: "results", view: "results" },
];
// The example opens in a tab of its own when there is work, which mounts a new Tour; this hands the first step over.
let handedOver = false;
function remember(value) {
    try {
        window.localStorage.setItem(TOUR_KEY, value);
    }
    catch { /* storage blocked */ }
}
function seen() {
    try {
        return window.localStorage.getItem(TOUR_KEY) !== null;
    }
    catch {
        return true;
    }
}
export function Tour() {
    const { t } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    const documents = useDocuments();
    const { setSelection } = useSelection();
    // -1: welcome card; 0…n-1: steps; null: hidden.
    const [step, setStep] = useState(() => handedOver ? 0 :
        !seen() && doc.units.length === 0 && !readOnly && !doc.assignment && !window.location.hash.includes("share=") ? -1 : null);
    useEffect(() => { handedOver = false; }, []);
    useEffect(() => {
        const start = () => setStep(-1);
        window.addEventListener(START_TOUR, start);
        return () => window.removeEventListener(START_TOUR, start);
    }, []);
    const current = step !== null && step >= 0 ? TOUR_STEPS[step] : null;
    useEffect(() => {
        if (!current)
            return;
        if (window.location.hash !== `#/${current.view}`)
            window.location.hash = `#/${current.view}`;
        let el = null;
        const mark = () => {
            el?.removeAttribute("data-tour-active");
            el = document.querySelector(`[data-tour="${current.target}"]`);
            el?.setAttribute("data-tour-active", "");
        };
        const timer = setTimeout(mark, 0); // after the view has rendered
        return () => { clearTimeout(timer); el?.removeAttribute("data-tour-active"); };
    }, [current]);
    const close = useCallback((how) => { remember(how); setStep(null); }, []);
    const begin = () => {
        const example = EXAMPLES.find((e) => e.file === EXAMPLE);
        const hasWork = doc.components.length > 0 || doc.units.length > 0;
        if (example && hasWork && documents) {
            handedOver = true;
            documents.open([structuredClone(example.doc)]);
            return;
        }
        if (example && (!hasWork || window.confirm(t("file.confirm_replace", { name: doc.name })))) {
            dispatch({ type: "replace", doc: structuredClone(example.doc) });
            setSelection(null);
        }
        setStep(0);
    };
    if (step === null)
        return null;
    const last = step === TOUR_STEPS.length - 1;
    return (_jsx("section", { "data-welcome": step === -1 && doc.units.length > 0, role: "dialog", "aria-modal": "false", "aria-labelledby": "tour-title", className: "fixed bottom-12 right-4 z-50 flex w-80 flex-col gap-2 rounded-md border border-border bg-surface p-4 text-sm shadow-[var(--opd-shadow)]", children: step === -1 ? (_jsxs(_Fragment, { children: [_jsx("h2", { id: "tour-title", className: "font-semibold", children: t("tour.welcome_title") }), _jsx("p", { className: "text-muted", children: t("tour.welcome_text") }), _jsxs("div", { className: "flex justify-end gap-2", children: [_jsx(Button, { size: "sm", variant: "secondary", onClick: () => close("skipped"), children: t("tour.skip") }), _jsx(Button, { size: "sm", onClick: begin, children: t("tour.start") })] })] })) : (_jsxs(_Fragment, { children: [_jsx("p", { className: "num text-xs text-subtle", children: t("tour.progress", { n: step + 1, total: TOUR_STEPS.length }) }), _jsx("h2", { id: "tour-title", className: "font-semibold", children: t(`tour.steps.${current.key}.title`) }), _jsx("p", { className: "text-muted", children: t(`tour.steps.${current.key}.text`) }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsx("button", { type: "button", className: "mr-auto text-xs text-muted underline", onClick: () => close("skipped"), children: t("tour.skip") }), step > 0 && _jsx(Button, { size: "sm", variant: "secondary", onClick: () => setStep(step - 1), children: t("tour.back") }), _jsx(Button, { size: "sm", onClick: () => (last ? close("done") : setStep(step + 1)), children: last ? t("tour.finish") : t("tour.next") })] })] })) }));
}
