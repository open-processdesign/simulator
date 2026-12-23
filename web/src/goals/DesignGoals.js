import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { Target } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { GOALS, goalDocument, specValue } from "./goals";
function useGoalText() {
    const { t } = useTranslation();
    return (g) => t(`goals.items.${g.id}`, { returnObjects: true });
}
/** Gallery of design goals on the empty canvas (T102); opening one loads its validated example. */
export function GoalGallery() {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const documents = useDocuments();
    const text = useGoalText();
    const open = (g) => {
        if (doc.components.length > 0 && documents)
            return documents.open([goalDocument(g)]);
        if (doc.components.length > 0 && !window.confirm(t("file.confirm_replace", { name: doc.name })))
            return;
        dispatch({ type: "replace", doc: goalDocument(g) });
    };
    return (_jsxs("section", { "aria-label": t("goals.title"), className: "pointer-events-auto flex w-full flex-col gap-2 text-left", children: [_jsx("h2", { className: "text-center text-sm font-semibold text-text", children: t("goals.title") }), _jsx("p", { className: "text-center text-xs", children: t("goals.intro") }), _jsx("ul", { className: "grid grid-cols-1 gap-2 sm:grid-cols-2", children: GOALS.map((g) => (_jsxs("li", { className: "flex flex-col gap-1 rounded-md border border-border bg-surface p-3", children: [_jsxs("h3", { className: "flex items-center gap-1.5 text-sm font-medium text-text", children: [_jsx(Target, { "aria-hidden": true, className: "size-4 shrink-0 text-accent" }), text(g).title] }), _jsx("p", { className: "flex-1 text-xs", children: text(g).goal }), _jsx(Button, { size: "sm", variant: "secondary", className: "self-start", "aria-label": t("goals.open_named", { name: text(g).title }), onClick: () => open(g), children: t("goals.open") })] }, g.id))) })] }));
}
/** Goal, key specifications (live values) and checks of the opened design goal (side panel). */
export function GoalCard({ goal, doc }) {
    const { t } = useTranslation();
    const text = useGoalText()(goal);
    return (_jsxs("section", { "aria-label": t("goals.current"), className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3 text-sm", children: [_jsx("p", { className: "text-xs text-muted", children: t("goals.current") }), _jsxs("h2", { className: "flex items-center gap-1.5 font-semibold", children: [_jsx(Target, { "aria-hidden": true, className: "size-4 text-accent" }), text.title] }), _jsx("p", { children: text.goal }), _jsx("h3", { className: "text-xs font-medium text-muted", children: t("goals.key_specs") }), _jsx("ul", { className: "flex flex-col gap-0.5", children: goal.specs.map((s, k) => _jsx(SpecLine, { spec: s, doc: doc }, k)) }), _jsx("h3", { className: "text-xs font-medium text-muted", children: t("goals.checks") }), _jsx("ul", { className: "list-disc pl-4", children: text.checks.map((c) => _jsx("li", { children: c }, c)) })] }));
}
function SpecLine({ spec, doc }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const value = specValue(doc, spec);
    const name = "spec" in spec ? spec.spec : "fraction";
    const label = "spec" in spec
        ? spec.spec.startsWith("split_")
            ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${spec.spec.slice(6)}`) })
            : t(`flowsheet.specs.${spec.spec}`)
        : `${t("flowsheet.conversion")}, ${t("flowsheet.reaction_n", { n: spec.reaction + 1 })}`;
    const unit = units.unit(name);
    const shown = value === undefined ? "–"
        : `${formatNumber(units.toDisplay(name, value), i18n.resolvedLanguage, units.digits(name))}${unit && unit !== "1" && unit !== "–" ? ` ${unit}` : ""}`;
    return (_jsxs("li", { className: "flex justify-between gap-2", children: [_jsxs("span", { children: [_jsx("span", { className: "num text-muted", children: spec.unit }), " ", label] }), _jsx("span", { className: "num", children: shown })] }));
}
