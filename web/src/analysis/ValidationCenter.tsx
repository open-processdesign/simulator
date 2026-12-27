import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { BenchmarkRow, BenchmarkStatus } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { ErrorTable } from "@/evidence/ErrorTable";
import { ReleaseErrors } from "@/evidence/ReleaseErrors";
import type { ErrorLine } from "@/evidence/types";
import { cn } from "@/lib/utils";
import { CampaignCoverage } from "./CampaignCoverage";
import { Grid } from "./CostTools";
import { Card, KeyFigures } from "./shared";
import { CASES, exampleOf } from "./validationCases";

interface Answer { status: BenchmarkStatus; rows: BenchmarkRow[]; summary: { model: string; quantity: string; unit: string; absolute: boolean; points: number; mean: number; largest: number }[]; error: string | null }

const COLOR: Record<BenchmarkStatus, string> = { pass: "text-text", closed: "text-text", gap: "text-accent-strong", fail: "text-error" };

/** Published cases solved live by the engine in this browser, with the error of every value (T315B). */
export function ValidationCenter() {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [selected, setSelected] = useState(CASES[0].id);
  const [running, setRunning] = useState<string | null>(null);
  const [errors, setErrors] = useState<ErrorLine[]>([]);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const language = i18n.resolvedLanguage === "tr" ? "tr" : "en";
  const number = (v: number, digits = 5) => v.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: digits, useGrouping: Math.abs(v) >= 10000 });
  const difference = (r: { unit: string; absolute: boolean }, v: number) =>
    !r.absolute ? `${number(100 * v, 2)} %` : r.unit === "1" ? number(v, 2) : `${number(v, 2)} K`;
  const share = (rows: BenchmarkRow[]) => Math.max(...rows.map((r) => (r.deviation === null ? Infinity : Math.abs(r.deviation) / r.tolerance)));
  const inside = (rows: BenchmarkRow[]) => rows.filter((r) => r.status === "pass" || r.status === "closed").length;
  const mark = (s: BenchmarkStatus) => <span className={cn("font-sans", COLOR[s])}>{t(`analysis.validation.status.${s}`)}</span>;

  const run = async () => {
    if (!client) return;
    setAnswers({});
    setErrors([]);
    const solved: { case: unknown; answer: Answer }[] = [];
    for (const c of CASES) {
      if (!mounted.current) return;
      setRunning(c.id);
      let answer: Answer;
      try {
        answer = (await client.calculate("benchmark", exampleOf(c), c)) as unknown as Answer;
      } catch (error) {
        answer = { status: "fail", rows: [], summary: [], error: String(error) };
      }
      if (!mounted.current) return;
      setAnswers((all) => ({ ...all, [c.id]: answer }));
      solved.push({ case: { id: c.id, group: c.group, source: c.source, calculation: c.calculation }, answer });
    }
    try {
      const statistics = (await client.calculate("evidence_errors", null, { results: solved })) as unknown as { statistics: ErrorLine[] };
      if (mounted.current) setErrors(statistics.statistics);
    } catch {
      // The cases above stay; only the summary is missing.
    }
    if (mounted.current) setRunning(null);
  };

  const done = Object.values(answers), rows = done.flatMap((a) => a.rows);
  const chosen = CASES.find((c) => c.id === selected)!, answer = answers[selected];
  const notes = [...new Set((answer?.rows ?? []).flatMap((r) => (r.gap ? [r.gap[language]] : [])))];
  return (
    <div className="flex max-w-5xl flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" disabled={status.state !== "ready" || running !== null} onClick={() => void run()}>{t("analysis.validation.run")}</Button>
        <span role="status" className="text-sm text-muted">
          {running ? t("analysis.validation.running", { done: done.length + 1, all: CASES.length, name: CASES.find((c) => c.id === running)!.title[language] }) : !done.length && t("analysis.validation.idle")}
        </span>
      </div>
      {rows.length > 0 && (
        <KeyFigures items={[
          { label: t("analysis.validation.cases_done"), kind: "number", value: done.length, digits: 0 },
          { label: t("analysis.validation.values"), kind: "number", value: rows.length, digits: 0 },
          { label: t("analysis.validation.inside"), kind: "number", value: inside(rows), digits: 0 },
          { label: t("analysis.validation.gaps"), kind: "number", value: rows.length - inside(rows), digits: 0 }]} />
      )}
      <Card title={t("analysis.validation.cases")}>
        <Grid headers={["case", "source", "within", "share", "result"].map((k) => t(`analysis.validation.${k}`))}
          rows={CASES.map((c) => {
            const a = answers[c.id];
            return { key: c.id, cells: [
              <button key="b" type="button" aria-pressed={c.id === selected} onClick={() => setSelected(c.id)}
                className={cn("text-left underline-offset-2 hover:underline", c.id === selected && "font-medium text-accent-strong")}>{c.title[language]}</button>,
              t(`analysis.validation.kinds.${c.source.kind}`),
              a?.rows.length ? `${inside(a.rows)} / ${a.rows.length}` : "–",
              a?.rows.length && Number.isFinite(share(a.rows)) ? `${number(100 * share(a.rows), 3)} %` : "–",
              a ? mark(a.status) : c.id === running ? "…" : "–"] };
          })} />
        <p className="text-xs text-subtle">{t("analysis.validation.share_help")}</p>
      </Card>
      <Card title={chosen.title[language]}>
        <p className="text-sm text-muted">
          {t("analysis.validation.source")}: {chosen.source.url
            ? <a href={chosen.source.url} target="_blank" rel="noreferrer" className="text-accent-strong underline">{chosen.source.text}</a> : chosen.source.text}
          {chosen.source.data && <> · <a href={chosen.source.data} target="_blank" rel="noreferrer" className="text-accent-strong underline">{t("analysis.validation.data")}</a></>}
        </p>
        {chosen.note && <p className="text-sm text-muted">{chosen.note[language]}</p>}
        {!answer && <p className="text-sm text-muted">{t("analysis.validation.not_run")}</p>}
        {answer?.error && <p role="alert" className="text-sm text-error">{answer.error}</p>}
        {notes.map((n) => <p key={n} className="border-l-2 border-border-strong pl-3 text-sm">{t("analysis.validation.status.gap")}: {n}</p>)}
        {!!answer?.summary.length && (
          <Grid headers={["model", "quantity", "points", "mean", "largest"].map((k) => t(`analysis.validation.${k}`))}
            rows={answer.summary.map((s) => ({ key: s.model + s.quantity, cells: [t(`thermo.packages.${s.model}.name`), t(`analysis.validation.quantities.${s.quantity}`),
              s.points, difference(s, s.mean), difference(s, s.largest)] }))} />
        )}
        {!!answer?.rows.length && (
          <Grid headers={["value", "model", "published", "engine", "deviation", "limit", "result"].map((k) => t(`analysis.validation.${k}`))}
            rows={answer.rows.map((r, k) => ({ key: String(k), cells: [
              r.quantity ? `${r.label[language]}, ${t(`analysis.validation.quantities.${r.quantity}`)}` : r.label[language],
              r.model ? t(`thermo.packages.${r.model}.name`) : "–",
              `${number(r.reference, 9)}${unitOf(r.unit)}`, r.value === null ? "–" : `${number(r.value)}${unitOf(r.unit)}`,
              r.deviation === null ? "–" : difference(r, r.deviation), difference(r, r.tolerance), mark(r.status)] }))} />
        )}
      </Card>
      {errors.length > 0 && <Card title={t("evidence.errors.title")}><ErrorTable lines={errors} /></Card>}
      <ReleaseErrors />
      <CampaignCoverage />
    </div>
  );
}

const NAMES: Record<string, string> = { "1": "", degC: "°C", m2: "m²", "m3/kg": "m³/kg", "kg/m3": "kg/m³", "cm2/s": "cm²/s", "kJ/(kg*K)": "kJ/(kg·K)", "kg/(m2*h)": "kg/(m²·h)" };
const unitOf = (unit: string) => { const name = NAMES[unit] ?? unit; return name && ` ${name}`; };
