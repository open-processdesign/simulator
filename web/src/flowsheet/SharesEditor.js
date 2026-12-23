import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
/** One number per component: recovery to the top of a splitter, or mass yield of a reactor (T145B). */
export function SharesEditor({ unit }) {
    const { t, i18n } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const option = unit.type === "component_splitter" ? "recoveries" : "yields";
    const shares = unit.options?.[option] ?? {};
    const sum = Object.values(shares).reduce((a, b) => a + b, 0);
    if (doc.components.length === 0)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") });
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t(`flowsheet.specs.${option}`) }), _jsx("p", { className: "text-xs text-muted", children: t(`flowsheet.${option}_hint`) }), doc.components.map((c) => (_jsx(QuantityField, { label: c.name, name: "fraction", value: shares[c.id], onCommit: (v) => {
                    const { [c.id]: _old, ...rest } = shares;
                    dispatch({ type: "set_options", id: unit.id, options: { [option]: v === null ? rest : { ...rest, [c.id]: v } } });
                } }, c.id))), option === "yields" && (_jsx("span", { className: Math.abs(sum - 1) > 1e-4 ? "num text-sm text-warn" : "num text-sm text-muted", children: t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) }) }))] }));
}
