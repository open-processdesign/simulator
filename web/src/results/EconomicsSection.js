import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { calculateEconomics } from "./economics";
import { equipmentPurchaseCost, TURTON_BASE_CEPCI } from "./equipmentCost";
const FIELDS = [
    "reference_purchase_cost", "reference_cepci", "estimate_cepci", "installation_factor", "other_capex",
    "annual_opex", "annual_revenue", "operating_years", "discount_rate",
];
export function EconomicsSection({ unitResults }) {
    const { t, i18n } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    const input = doc.economics ?? {};
    const useCorrelations = input.equipment_cost_source === "turton";
    const selected = new Set(input.costed_unit_ids);
    const eligible = new Map(doc.units.filter(({ type }) => type === "pump" || type === "heat_exchanger")
        .map((unit) => [unit.id, unit]));
    const equipmentIds = new Set([...eligible.keys(), ...selected]);
    const estimates = new Map([...equipmentIds].map((id) => [id, equipmentPurchaseCost(eligible.get(id)?.type ?? "", unitResults?.[id])]));
    const selectedEstimates = [...selected].map((id) => estimates.get(id));
    const complete = selectedEstimates.length > 0 && selectedEstimates.every((item) => item?.status === "ready");
    const total = complete ? selectedEstimates.reduce((sum, item) => sum + item.cost, 0) : undefined;
    const basis = useCorrelations
        ? { ...input, currency: "USD", reference_cepci: TURTON_BASE_CEPCI, reference_purchase_cost: total }
        : input;
    const result = calculateEconomics(basis);
    const money = result && new Intl.NumberFormat(i18n.resolvedLanguage, {
        style: "currency", currency: basis.currency, currencyDisplay: "code",
    });
    const baseUsd = new Intl.NumberFormat(i18n.resolvedLanguage, {
        style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 0,
    });
    return (_jsxs("details", { className: "rounded-md border border-border bg-surface p-4", children: [_jsx("summary", { className: "cursor-pointer font-semibold", children: t("economics.title") }), _jsx("p", { className: "my-3 text-sm text-muted", children: t(useCorrelations ? "economics.correlation_basis" : "economics.basis") }), _jsxs("label", { className: "mb-3 flex items-center justify-between gap-2 text-sm text-muted", children: [t("economics.cost_source"), _jsxs("select", { className: "h-7 rounded-sm border border-border-strong bg-surface px-2", disabled: readOnly, value: useCorrelations ? "turton" : "quoted", onChange: (e) => dispatch({ type: "set_economics", input: {
                                equipment_cost_source: e.target.value === "turton" ? "turton" : "quoted",
                            } }), children: [_jsx("option", { value: "quoted", children: t("economics.quoted") }), useCorrelations && _jsx("option", { value: "turton", children: t("economics.turton") })] })] }), useCorrelations && (_jsxs("fieldset", { className: "mb-4 grid gap-2 rounded-sm border border-border p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("economics.costed_units") }), !unitResults && _jsx("p", { className: "text-sm text-muted", children: t("economics.solve_for_costs") }), equipmentIds.size === 0 && _jsx("p", { className: "text-sm text-muted", children: t("economics.no_costed_units") }), [...estimates].map(([id, estimate]) => {
                        const unit = eligible.get(id);
                        const label = unit?.type === "pump" ? "centrifugal_pump"
                            : unit?.type === "heat_exchanger" ? "fixed_tube_sheet" : "unavailable_unit";
                        return (_jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm", children: [_jsxs("span", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: selected.has(id), disabled: readOnly, onChange: (e) => {
                                                const ids = new Set(selected);
                                                if (e.target.checked)
                                                    ids.add(id);
                                                else
                                                    ids.delete(id);
                                                dispatch({ type: "set_economics", input: { costed_unit_ids: [...ids] } });
                                            } }), id, " \u00B7 ", t(`economics.${label}`)] }), _jsx("span", { className: "num text-muted", children: estimate.status === "ready" ? baseUsd.format(estimate.cost)
                                        : t(`economics.cost_${estimate.status}`) })] }, id));
                    }), total !== undefined && (_jsxs("p", { className: "flex justify-between gap-2 border-t border-border pt-2 text-sm font-semibold", children: [_jsx("span", { children: t("economics.reference_purchase_cost") }), _jsx("span", { className: "num", children: baseUsd.format(total) })] }))] })), _jsxs("div", { className: "grid gap-x-8 gap-y-2 md:grid-cols-2", children: [!useCorrelations && _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("economics.currency"), _jsx("input", { className: "num h-7 w-40 rounded-sm border border-border-strong bg-surface px-2 text-right", value: input.currency ?? "", maxLength: 3, disabled: readOnly, onChange: (e) => dispatch({ type: "set_economics", input: { currency: e.target.value.toUpperCase() } }) })] }), FIELDS.filter((name) => !useCorrelations || (name !== "reference_purchase_cost" && name !== "reference_cepci")).map((name) => (_jsx(QuantityField, { label: t(`economics.${name}`), name: name, value: input[name], disabled: readOnly, onCommit: (value) => dispatch({ type: "set_economics", input: { [name]: value ?? undefined } }) }, name)))] }), result && money ? (_jsx("dl", { className: "mt-4 grid gap-x-8 gap-y-2 border-t border-border pt-4 text-sm md:grid-cols-2", children: Object.entries(result).map(([name, value]) => (_jsxs("div", { className: "flex justify-between gap-4", children: [_jsx("dt", { children: t(`economics.${name}`) }), _jsx("dd", { className: "num text-right", children: money.format(value) })] }, name))) })) : _jsx("p", { className: "mt-3 text-sm text-muted", children: t(useCorrelations ? "economics.correlation_requirements" : "economics.requirements") })] }));
}
