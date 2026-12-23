import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { startEngine } from "@/engine/client";
import example from "../../../examples/flash-drum.opd.json";
/**
 * Developer page for T03: boots the engine in a Web Worker and solves the flash-drum
 * example. Shows load timings so they can be recorded (DECISIONS.md D014).
 */
export function EngineTestPage() {
    const { t, i18n } = useTranslation();
    const engine = useRef(null);
    const [progress, setProgress] = useState("");
    const [timings, setTimings] = useState(null);
    const [error, setError] = useState(null);
    const [solved, setSolved] = useState(null);
    const started = useRef(performance.now());
    useEffect(() => {
        const client = startEngine();
        engine.current = client;
        client.onProgress(setProgress);
        client.ready
            .then((info) => setTimings([...info.timings, { step: "total", ms: Math.round(performance.now() - started.current) }]))
            .catch((e) => setError(e.message));
        return () => client.terminate();
    }, []);
    const fmt = (value, digits) => value.toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: digits, minimumFractionDigits: digits });
    const streams = solved?.result.document.results?.streams;
    return (_jsxs("main", { className: "mx-auto flex max-w-3xl flex-col gap-4 px-6 py-10", children: [_jsx("h1", { className: "font-display text-2xl font-medium", children: t("engine_test.title") }), _jsx("p", { className: "text-muted", children: t("engine_test.intro") }), error ? (_jsx("p", { role: "alert", className: "text-error", children: t("engine_test.failed", { error }) })) : timings ? (_jsx("p", { className: "text-ok", children: t("engine_test.ready") })) : (_jsx("p", { "aria-live": "polite", className: "text-muted", children: t("engine_test.loading", { step: progress || "…" }) })), timings && (_jsxs("table", { className: "num w-full max-w-md text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-left text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1 font-medium", children: t("engine_test.step") }), _jsx("th", { className: "px-2 py-1 text-right font-medium", children: t("engine_test.time") })] }) }), _jsx("tbody", { children: timings.map((row) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "px-2 py-1 font-sans", children: row.step }), _jsxs("td", { className: "px-2 py-1 text-right", children: [fmt(row.ms / 1000, 2), " s"] })] }, row.step))) })] })), _jsx("div", { children: _jsx(Button, { disabled: !timings, onClick: async () => setSolved(await engine.current.simulate(example)), children: t("engine_test.run") }) }), solved && streams && (_jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("p", { className: "text-sm text-muted", children: t("engine_test.solve_time", { ms: solved.ms }) }), _jsxs("table", { "data-testid": "stream-table", className: "num w-full text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-right text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1 text-left font-medium", children: t("engine_test.stream") }), _jsx("th", { className: "px-2 py-1 font-medium", children: "T [K]" }), _jsx("th", { className: "px-2 py-1 font-medium", children: "P [Pa]" }), _jsx("th", { className: "px-2 py-1 font-medium", children: "F [mol/s]" }), _jsx("th", { className: "px-2 py-1 font-medium", children: "x benzene" }), _jsx("th", { className: "px-2 py-1 font-medium", children: "x toluene" })] }) }), _jsx("tbody", { children: Object.entries(streams).map(([id, s]) => (_jsxs("tr", { className: "border-t border-border text-right", children: [_jsx("td", { className: "px-2 py-1 text-left", children: id }), _jsx("td", { className: "px-2 py-1", children: fmt(s.temperature.value, 2) }), _jsx("td", { className: "px-2 py-1", children: fmt(s.pressure.value, 0) }), _jsx("td", { className: "px-2 py-1", children: fmt(s.molar_flow.value, 3) }), _jsx("td", { className: "px-2 py-1", children: s.mole_fractions ? fmt(s.mole_fractions.benzene, 4) : "–" }), _jsx("td", { className: "px-2 py-1", children: s.mole_fractions ? fmt(s.mole_fractions.toluene, 4) : "–" })] }, id))) })] })] }))] }));
}
