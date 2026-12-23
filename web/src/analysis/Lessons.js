import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { EXAMPLES } from "@/examples";
import { useUnits } from "@/units/UnitSetProvider";
import { applyChange, LESSONS, read } from "./lessonFiles";
import { Card, Choice, ToolLayout } from "./shared";
const DIRECTIONS = ["increase", "same", "decrease"];
/** Predict, run, compare, explain, on a copy of an example; the user's flowsheet is not touched (T158B). */
export function Lessons() {
    const { t, i18n } = useTranslation();
    const { client, status } = useEngine();
    const units = useUnits();
    const [id, setId] = useState(LESSONS[0].id);
    const [k, setStep] = useState(0);
    const [guess, setGuess] = useState(null);
    const [outcome, setOutcome] = useState({ state: "idle" });
    const [found, setFound] = useState(null);
    const [right, setRight] = useState(0);
    const language = i18n.resolvedLanguage === "tr" ? "tr" : "en";
    const lesson = LESSONS.find((l) => l.id === id);
    const step = lesson.steps[k];
    const doc = EXAMPLES.find((e) => e.file === lesson.example).doc;
    const done = outcome.state === "done" && !!found;
    const go = (lessonId, index) => {
        setId(lessonId);
        setStep(index);
        setGuess(null);
        setFound(null);
        setOutcome({ state: "idle" });
        if (index === 0)
            setRight(0);
    };
    const solve = async (d) => {
        const { result } = await client.simulate(d);
        if (!result.converged)
            throw new Error(result.issues.map((i) => t(i.message_key, i.params)).join(" "));
        return result.document.results;
    };
    const run = async () => {
        setOutcome({ state: "running" });
        try {
            const before = read(await solve(doc), step.watch), after = read(await solve(applyChange(doc, step.change)), step.watch);
            setFound({ before, after });
            if (guess === step.answer)
                setRight((n) => n + 1);
            setOutcome({ state: "done", result: { ok: true, issues: [] } });
        }
        catch (error) {
            setOutcome({ state: "failed", error: String(error) });
        }
    };
    const number = (name, v) => {
        const unit = units.unit(name);
        return units.toDisplay(name, v).toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 4 }) + (unit === "–" ? "" : ` ${unit}`);
    };
    const label = (item) => {
        const component = doc.components.find((c) => c.id === item.component)?.name;
        const quantity = item.name.startsWith("extent_") ? t("flowsheet.extent_n", { n: item.name.slice(7) })
            : item.name.startsWith("split_") ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${item.name.slice(6)}`) })
                : component ? t("analysis.phase.fraction", { name: component }) : t(`flowsheet.specs.${item.name}`);
        return `${item.id} · ${quantity}`;
    };
    const start = (step.change.kind === "unit" ? doc.units.find((u) => u.id === step.change.id)?.specs : doc.streams.find((s) => s.id === step.change.id)?.state)?.[step.change.name];
    const last = k === lesson.steps.length - 1;
    return (_jsx(ToolLayout, { outcome: outcome, ready: status.state === "ready" && outcome.state !== "running" && !done, onRun: () => void run(), blocked: guess ? undefined : t("analysis.lessons.predict_first"), idle: t("analysis.lessons.idle"), action: t("analysis.lessons.check"), inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.lessons.lesson"), value: id, options: LESSONS.map((l) => ({ value: l.id, label: `${l.order}. ${l.title[language]}` })), onChange: (v) => go(v, 0) }), _jsx("p", { className: "text-sm text-muted", children: lesson.goal[language] }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.lessons.example", { name: doc.name }) }), _jsx("h3", { className: "mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle", children: t("analysis.lessons.step", { n: k + 1, count: lesson.steps.length }) }), _jsx("p", { className: "text-sm", children: step.question[language] }), start && _jsxs("p", { className: "num text-xs text-muted", children: [label(step.change), ": ", number(step.change.name, start.value), " \u2192 ", number(step.change.name, step.change.value)] }), _jsxs("fieldset", { disabled: done || outcome.state === "running", className: "flex flex-col gap-1.5", children: [_jsx("legend", { className: "mb-1 text-sm text-muted", children: t("analysis.lessons.prediction") }), DIRECTIONS.map((d) => (_jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "radio", name: "prediction", checked: guess === d, onChange: () => setGuess(d) }), t(`analysis.lessons.${d}`)] }, d)))] })] }), children: () => found && (_jsxs(Card, { title: t(guess === step.answer ? "analysis.lessons.right" : "analysis.lessons.wrong"), children: [_jsxs("table", { className: "max-w-xl text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1.5 text-left font-medium", children: t("analysis.lessons.watched") }), _jsx("th", { className: "px-2 py-1.5 text-right font-medium", children: t("analysis.lessons.before") }), _jsx("th", { className: "px-2 py-1.5 text-right font-medium", children: t("analysis.lessons.after") })] }) }), _jsx("tbody", { children: _jsxs("tr", { children: [_jsx("td", { className: "px-2 py-1.5", children: label(step.watch) }), _jsx("td", { className: "num px-2 py-1.5 text-right", children: number(step.watch.name, found.before) }), _jsx("td", { className: "num px-2 py-1.5 text-right", children: number(step.watch.name, found.after) })] }) })] }), _jsx("p", { className: "max-w-prose text-sm", children: step.explain[language] }), last ? _jsx("p", { className: "text-sm font-medium", children: t("analysis.lessons.finished", { right, count: lesson.steps.length }) })
                    : _jsx(Button, { type: "button", size: "sm", className: "self-start", onClick: () => go(id, k + 1), children: t("analysis.lessons.next") })] })) }));
}
