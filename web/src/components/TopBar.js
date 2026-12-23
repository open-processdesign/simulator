import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { Redo2, Save, Undo2 } from "lucide-react";
import { LANGUAGES, rememberLanguage } from "@/i18n";
import { ProcessName } from "@/components/FileMenu";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument } from "@/state/persistence";
import { useUnits } from "@/units/UnitSetProvider";
import { UNIT_SETS } from "@/units/units";
function Quick({ icon: Icon, label, keys, disabled, onClick }) {
    return (_jsx("button", { type: "button", "aria-label": label, title: keys ? `${label} (${keys})` : label, disabled: disabled, onClick: onClick, className: "rounded-sm p-1.5 text-chrome-text hover:bg-chrome-raised disabled:opacity-35", children: _jsx(Icon, { "aria-hidden": true, className: "size-4" }) }));
}
/** Title strip (T170): logo · quick access (save, undo, redo) · process name · unit set · language. */
export function TopBar() {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const { doc, undo, redo, canUndo, canRedo, readOnly } = useFlowsheet();
    return (_jsxs("header", { className: "flex h-topbar min-w-0 shrink-0 items-center gap-2 bg-chrome px-3 text-chrome-text", children: [_jsx("img", { src: "./favicon.svg", alt: "", className: "size-5 shrink-0" }), _jsx("span", { className: "hidden whitespace-nowrap text-sm font-semibold lg:inline", children: t("app.name") }), _jsxs("div", { role: "group", "aria-label": t("ribbon.quick"), className: "flex shrink-0 items-center border-l border-chrome-raised pl-1.5 lg:ml-1", children: [_jsx(Quick, { icon: Save, label: t("file.save"), onClick: () => downloadDocument(doc) }), _jsx(Quick, { icon: Undo2, label: t("studio.undo"), keys: "Ctrl+Z", disabled: readOnly || !canUndo, onClick: undo }), _jsx(Quick, { icon: Redo2, label: t("studio.redo"), keys: "Ctrl+Y", disabled: readOnly || !canRedo, onClick: redo })] }), _jsx("div", { className: "flex min-w-0 flex-1 justify-center", children: _jsx(ProcessName, {}) }), _jsxs("label", { className: "flex shrink-0 items-center", children: [_jsx("span", { className: "sr-only", children: t("shell.units") }), _jsx("select", { title: t(`shell.unit_sets_long.${units.set}`), className: "h-7 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised", value: units.set, onChange: (event) => units.setSet(event.target.value), children: UNIT_SETS.map((u) => (_jsx("option", { value: u, children: t(`shell.unit_sets.${u}`) }, u))) })] }), _jsxs("label", { className: "flex shrink-0 items-center", children: [_jsx("span", { className: "sr-only", children: t("shell.language") }), _jsx("select", { className: "h-7 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised", value: i18n.resolvedLanguage, onChange: (event) => {
                            const lng = event.target.value;
                            rememberLanguage(lng);
                            void i18n.changeLanguage(lng);
                        }, children: LANGUAGES.map((lng) => (_jsx("option", { value: lng, children: t(`languages.${lng}`) }, lng))) })] })] }));
}
