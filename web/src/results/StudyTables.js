import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
export function StudyTables({ study }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const label = (v) => `${v.id} · ${t(`flowsheet.specs.${v.field}`, { defaultValue: t(`properties.${v.field}`, { defaultValue: v.field }) })}`;
    const quantity = (v, q) => {
        const unit = units.unit(v.field);
        return unit && unit !== "–"
            ? `${formatNumber(units.toDisplay(v.field, q.value), i18n.resolvedLanguage, units.digits(v.field))} ${unit}`
            : `${formatNumber(q.value, i18n.resolvedLanguage, 4)} ${q.unit}`;
    };
    const { adjustments, sensitivity } = study;
    if (!adjustments.length && !sensitivity)
        return null;
    return (_jsxs("section", { className: "flex flex-col gap-3", "aria-label": t("study.title"), children: [_jsx("h2", { className: "text-base font-semibold", children: t("study.title") }), adjustments.length > 0 && (_jsx("dl", { className: "grid gap-2 rounded-md border border-border bg-surface p-3 text-sm", children: adjustments.map(({ input, output, value, observed }) => (_jsxs("div", { children: [_jsxs("dt", { children: [label(input), " ", _jsx("span", { className: "num", children: quantity(input, value) })] }), _jsxs("dd", { className: "text-muted", children: [label(output), " ", _jsx("span", { className: "num", children: quantity(output, observed) })] })] }, `${input.id}.${input.field}`))) })), sensitivity && (_jsx("div", { className: "overflow-x-auto rounded-md border border-border bg-surface", children: _jsxs("table", { className: "w-full text-left text-sm", children: [_jsx("caption", { className: "px-3 py-2 text-left font-medium", children: t("study.sensitivity") }), _jsx("thead", { className: "border-b border-border text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: label(sensitivity.input) }), sensitivity.outputs.map((v, i) => _jsx("th", { className: "px-3 py-2", children: label(v) }, i))] }) }), _jsx("tbody", { children: sensitivity.rows.map((row, i) => (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsx("td", { className: "num px-3 py-2", children: quantity(sensitivity.input, row.input) }), "error" in row
                                        ? _jsx("td", { colSpan: sensitivity.outputs.length, title: row.error, className: "px-3 py-2 text-error", children: t("study.failed_point") })
                                        : row.outputs.map((q, j) => _jsx("td", { className: "num px-3 py-2", children: quantity(sensitivity.outputs[j], q) }, j))] }, i))) })] }) }))] }));
}
