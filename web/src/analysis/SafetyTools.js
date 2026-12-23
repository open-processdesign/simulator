import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
const ATM = 101325;
const DAY = 86400;
/** The streams of the last run, for tools that size equipment for one of them. */
export function useSolvedStream() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const results = run.state === "done" && !stale ? run.results : null;
    const [stream, setStream] = useState(doc.streams[0]?.id ?? "");
    return {
        stream, state: results?.streams?.[stream], solved: { ...doc, results },
        blocked: results ? undefined : t("analysis.hydraulics.need_run"),
        picker: _jsx(Choice, { label: t("analysis.safety.stream"), value: stream, onChange: setStream, options: doc.streams.map((s) => ({ value: s.id, label: s.id })) }),
    };
}
const figure = (result, label, key, kind, digits) => ({ label, kind, value: result.values[key]?.value ?? null, digits });
/** Orifice of a relief valve for a blocked outlet or a fire (T159E). */
export function ReliefValve() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("safety");
    const { stream, solved, blocked, picker } = useSolvedStream();
    const [choice, setChoice] = useState({ case: "gas", drainage: "yes", rupture_disk: "no" });
    const [f, setF] = useState({ set_pressure: 1e6, back_pressure: ATM, wetted_area: 50 });
    const fire = choice.case === "fire";
    const field = (key, kind, value = f[key]) => (_jsx(QuantityField, { label: t(`analysis.relief.${key}`), name: kind, value: value, onCommit: (v) => setF({ ...f, [key]: v ?? undefined }) }, key));
    const select = (key, values) => (_jsx(Choice, { label: t(`analysis.relief.${key}`), value: choice[key], options: values.map((v) => ({ value: v, label: t(`analysis.relief.${key}_${v}`) })), onChange: (v) => setChoice({ ...choice, [key]: v }) }));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void run(solved, { type: "relief", stream, case: choice.case, rupture_disk: choice.rupture_disk === "yes",
            set_pressure: f.set_pressure, back_pressure: f.back_pressure, overpressure: f.overpressure ?? (fire ? 0.21 : 0.1),
            ...(fire ? { wetted_area: f.wetted_area, drainage: choice.drainage === "yes" } : { mass_flow: f.mass_flow, temperature: f.temperature }) }), inputs: _jsxs(_Fragment, { children: [picker, select("case", ["gas", "liquid", "fire"]), field("set_pressure", "pressure"), field("overpressure", "fraction", f.overpressure ?? (fire ? 0.21 : 0.1)), field("back_pressure", "pressure"), fire ? _jsxs(_Fragment, { children: [field("wetted_area", "area"), select("drainage", ["yes", "no"])] })
                    : _jsxs(_Fragment, { children: [field("mass_flow", "mass_flow"), field("temperature", "temperature"), _jsx("p", { className: "-mt-1 text-xs text-subtle", children: t("analysis.relief.flow_help") })] }), select("rupture_disk", ["no", "yes"]), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.relief.help") })] }), children: (r) => (_jsxs(_Fragment, { children: [_jsxs(Card, { title: t("analysis.relief.result"), children: [_jsxs("p", { className: "text-2xl font-medium", children: [r.valve.count > 1 ? `${r.valve.count} × ` : "", t("analysis.relief.orifice", { letter: r.valve.letter })] }), r.valve.critical !== null && _jsx("p", { className: "text-sm text-muted", children: t(r.valve.critical ? "analysis.relief.critical" : "analysis.relief.subcritical") })] }), _jsx(KeyFigures, { items: [
                        figure(r, t("analysis.relief.area"), "area", "orifice_area"),
                        figure(r, t("analysis.relief.orifice_area"), "orifice_area", "orifice_area"),
                        figure(r, t("analysis.relief.load"), "mass_flow", "mass_flow"),
                        figure(r, t("analysis.relief.capacity"), "capacity", "mass_flow"),
                        figure(r, t("analysis.relief.relieving_pressure"), "relieving_pressure", "pressure"),
                        figure(r, t("analysis.relief.temperature"), "temperature", "temperature", 1),
                        ...(r.values.heat_input ? [figure(r, t("analysis.relief.heat_input"), "heat_input", "power")] : []),
                        ...(r.values.heat_capacity_ratio ? [figure(r, t("analysis.relief.heat_capacity_ratio"), "heat_capacity_ratio", "number", 3)] : []),
                        ...(r.values.compressibility ? [figure(r, t("analysis.relief.compressibility"), "compressibility", "number", 3)] : []),
                    ] }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.relief.note") })] })) }));
}
/** Storage tank for a liquid stream (T159E). */
export function StorageTank() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("safety");
    const { stream, solved, blocked, picker } = useSolvedStream();
    const [count, setCount] = useState("1");
    const [f, setF] = useState({ days: 7, fill_fraction: 0.9, height_ratio: 0.5, corrosion_allowance: 0.0015 });
    const field = (key, kind) => (_jsx(QuantityField, { label: t(`analysis.tank.${key}`), name: kind, value: f[key], onCommit: (v) => v !== null && setF({ ...f, [key]: v }) }, key));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => { const { days, ...rest } = f; void run(solved, { type: "tank", stream, count: Number(count), time: days * DAY, ...rest }); }, inputs: _jsxs(_Fragment, { children: [picker, field("days", "number"), _jsx(Choice, { label: t("analysis.tank.count"), value: count, onChange: setCount, options: Array.from({ length: 10 }, (_, k) => ({ value: String(k + 1), label: String(k + 1) })) }), field("fill_fraction", "fraction"), field("height_ratio", "number"), field("corrosion_allowance", "diameter"), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.tank.help") })] }), children: (r) => (_jsxs(_Fragment, { children: [_jsxs(Card, { title: t("analysis.tank.roof"), children: [_jsx("p", { className: "text-lg font-medium", children: t(`analysis.tank.roofs.${r.roof}`) }), _jsx("p", { className: "text-sm text-muted", children: t("analysis.tank.roof_help") })] }), _jsx(KeyFigures, { items: [
                        figure(r, t("analysis.tank.volume"), "volume", "volume", 1),
                        figure(r, t("analysis.tank.diameter"), "diameter", "length", 2),
                        figure(r, t("analysis.tank.height"), "height", "length", 2),
                        figure(r, t("analysis.tank.shell_thickness"), "shell_thickness", "diameter", 1),
                        figure(r, t("analysis.tank.liquid_volume"), "liquid_volume", "volume", 1),
                        figure(r, t("analysis.tank.stored_mass"), "stored_mass", "mass", 0),
                        figure(r, t("analysis.tank.vapor_pressure"), "vapor_pressure", "pressure"),
                    ] })] })) }));
}
