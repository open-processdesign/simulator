import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
const HOUR = 3600;
const FATES = ["product", "burned", "vented", "other"];
/** Greenhouse gases per year and per kilogram of product, cradle to gate (T159I2). */
export function Footprint() {
    const { t } = useTranslation();
    const units = useUnits();
    const show = useShow();
    const { document, blocked } = useSolved();
    const { outcome, run, ready } = useCalculation("footprint");
    const [hours, setHours] = useState(8000);
    const [feeds, setFeeds] = useState({});
    const [outlets, setOutlets] = useState({});
    const [allocation, setAllocation] = useState("mass");
    const of = (type) => document.units.filter((u) => u.type === type);
    const name = (id) => {
        const label = document.units.find((u) => u.id === id)?.label;
        return label ? `${id} · ${label}` : id;
    };
    const present = (all, type) => Object.fromEntries(of(type).flatMap((u) => (u.id in all ? [[u.id, all[u.id]]] : [])));
    const products = of("product").filter((u) => (outlets[u.id] ?? "product") === "product");
    // A product that is now burned or deleted can no longer carry the whole footprint.
    const shared = products.some((u) => u.id === allocation) ? allocation : "mass";
    const none = products.length ? undefined : t("analysis.footprint.need_product");
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked ?? none, onRun: () => void run(document, { feeds: present(feeds, "feed"), outlets: present(outlets, "product"), allocation: shared, operating_time: hours * HOUR }), inputs: _jsxs(_Fragment, { children: [_jsx("h2", { className: "text-sm font-semibold", children: t("analysis.footprint.feeds") }), of("feed").map((u) => (_jsx(QuantityField, { label: name(u.id), name: "number", value: feeds[u.id], onCommit: (v) => setFeeds(({ [u.id]: _old, ...rest }) => (v === null ? rest : { ...rest, [u.id]: v })) }, u.id))), _jsx("p", { className: "-mt-1 text-xs text-subtle", children: t("analysis.footprint.feeds_help") }), _jsx("h2", { className: "text-sm font-semibold", children: t("analysis.footprint.outlets") }), of("product").map((u) => (_jsx(Choice, { label: name(u.id), value: outlets[u.id] ?? "product", onChange: (v) => setOutlets({ ...outlets, [u.id]: v }), options: FATES.map((value) => ({ value, label: t(`analysis.footprint.${value}`) })) }, u.id))), _jsx(Choice, { label: t("analysis.footprint.allocation"), value: shared, onChange: setAllocation, options: [{ value: "mass", label: t("analysis.footprint.by_mass") }, ...products.map((u) => ({ value: u.id, label: name(u.id) }))] }), _jsx(QuantityField, { label: t("analysis.utilities.hours"), name: "number", value: hours, onCommit: (v) => v && setHours(v) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.footprint.help") })] }), children: (result) => {
            const total = result.totals.co2e.value, unit = `CO₂e [${units.unit("emission")}]`;
            return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                            { label: t("analysis.footprint.total"), kind: "emission", value: total },
                            { label: t("analysis.footprint.intensity"), kind: "number", value: result.totals.intensity.value, digits: 3 }
                        ] }), _jsx(Card, { title: t("analysis.footprint.sources"), children: _jsx(Grid, { headers: [t("analysis.footprint.source"), t("analysis.footprint.origin"), unit, t("analysis.footprint.share")], rows: result.sources.map((s) => ({ key: s.source + s.id, cells: [t(`analysis.footprint.${s.source}`),
                                    s.source === "utility" ? t(`analysis.utilities.names.${s.id}`) : name(s.id), show("emission", s.co2e.value), total ? show("fraction", s.co2e.value / total, 3) : "–"] })) }) }), _jsx(Card, { title: t("analysis.footprint.products"), children: _jsx(Grid, { headers: [t("analysis.footprint.product"), t("analysis.footprint.share"), `${t("analysis.footprint.amount")} [${units.unit("emission")}]`, unit, t("analysis.footprint.intensity")], rows: result.products.map((p) => ({ key: p.id, cells: [name(p.id), show("fraction", p.share.value, 3), show("emission", p.mass.value),
                                    show("emission", p.co2e.value), show("number", p.intensity.value, 3)] })) }) })] }));
        } }));
}
