import { formatNumber } from "@/lib/format";
/** Round-off is shown as 0; an error is a percentage of the flow or of the largest energy term. */
function percent(value, lang) {
    if (value === undefined)
        return "–";
    const shown = Math.abs(value) < 5e-7 ? 0 : value * 100;
    return formatNumber(shown, lang, 4);
}
/** The whole flowsheet first, then each unit; shared by Results and the report (T146). */
export function balanceTable(balance, t, units, lang) {
    const flow = (name, v) => (v === undefined ? "–" : formatNumber(units.toDisplay(name, v), lang, units.digits(name)));
    const row = (label, e) => [label,
        flow("mass_flow", e.mass_in?.value), flow("mass_flow", e.mass_out?.value), percent(e.mass_error?.value, lang),
        flow("power", e.heat?.value), flow("power", e.work?.value), percent(e.energy_error?.value, lang)];
    const mass = units.unit("mass_flow");
    const power = units.unit("power");
    return {
        head: [t("balance.scope"), `${t("balance.mass_in")} (${mass})`, `${t("balance.mass_out")} (${mass})`, `${t("balance.mass_error")} (%)`,
            `${t("balance.heat")} (${power})`, `${t("balance.work")} (${power})`, `${t("balance.energy_error")} (%)`],
        rows: [row(t("balance.overall"), balance.overall), ...Object.entries(balance.units).map(([id, e]) => row(id, e))],
    };
}
/** Component flows entering, formed by reaction and leaving the flowsheet. */
export function componentTable(balance, components, t, units, lang) {
    const flow = (v) => (v === undefined ? "–" : formatNumber(units.toDisplay("molar_flow", v), lang, units.digits("molar_flow")));
    const u = units.unit("molar_flow");
    return {
        head: [t("balance.component"), `${t("balance.in")} (${u})`, `${t("balance.generated")} (${u})`, `${t("balance.out")} (${u})`],
        rows: components.filter((c) => balance.components[c.id]).map((c) => {
            const e = balance.components[c.id];
            return [c.name, flow(e.in?.value), flow(e.generated?.value), flow(e.out?.value)];
        }),
    };
}
