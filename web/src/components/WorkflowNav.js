import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { ChartSpline, FlaskConical, Network, TableProperties, Thermometer } from "lucide-react";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { STEPS } from "@/steps";
const ICON = { flowsheet: Network, components: FlaskConical, thermo: Thermometer, results: TableProperties, analysis: ChartSpline };
/**
 * The views of a case (T104): the canvas is home, the others are one click away. A list or a strip of
 * icons at the foot of the left pane (T170); a row in narrow windows, which have no left pane.
 */
export function WorkflowNav({ current, onChange, layout }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const badge = {
        components: String(doc.components.length),
        thermo: doc.thermo.package,
    };
    const row = layout === "row";
    return (_jsx("nav", { "aria-label": t("shell.steps_label"), className: cn("shrink-0", row ? "h-full" : "border-t border-border-strong bg-surface-muted"), children: _jsx("ol", { className: cn("flex", row ? "h-full items-stretch" : "flex-col py-1"), children: STEPS.map((step) => {
                const Icon = ICON[step];
                const active = step === current;
                return (_jsx("li", { children: _jsxs("a", { href: `#/${step}`, "data-tour": step, "aria-current": active ? "page" : undefined, "aria-label": layout === "rail" ? t(`steps.${step}`) : undefined, title: layout === "rail" ? t(`steps.${step}`) : undefined, onClick: () => onChange(step), className: cn("flex items-center gap-2 whitespace-nowrap text-sm no-underline", row ? "h-full border-b-2 px-2.5" : "h-8 border-l-[3px]", layout === "list" && "px-3", layout === "rail" && "justify-center pr-[3px]", row
                            ? active ? "border-chrome-accent bg-chrome-raised font-medium text-chrome-text" : "border-transparent text-chrome-muted hover:text-chrome-text"
                            : active ? "border-accent bg-accent-soft font-medium text-text" : "border-transparent text-text hover:bg-surface"), children: [_jsx(Icon, { "aria-hidden": true, className: cn("size-4 shrink-0", !row && (active ? "text-accent" : "text-muted")) }), layout !== "rail" && t(`steps.${step}`), layout === "list" && badge[step] && _jsx("span", { className: "num ml-auto text-xs text-muted", children: badge[step] })] }) }, step));
            }) }) }));
}
