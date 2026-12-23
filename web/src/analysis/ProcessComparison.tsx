import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { resultName } from "@/results/UnitResults";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { parseDocument } from "@/state/persistence";
import type { RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { FlowsheetTables } from "./ModelComparison";
import { diffProcesses, type Difference, type Side } from "./processDiff";
import { Card } from "./shared";

const byId = <T extends { id: string }>(a: T[], b: T[]) => [...a, ...b.filter((x) => !a.some((y) => y.id === x.id))];

/** Two processes side by side: the inputs that differ and the solved results (T317). */
export function ProcessComparison() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const desk = useDocuments();
  const { client, status } = useEngine();
  const picker = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<Flowsheet | null>(null);
  const [choice, setChoice] = useState("");
  const [error, setError] = useState("");
  const [solving, setSolving] = useState("");
  const [solved, setSolved] = useState<{ a: Flowsheet; b: Flowsheet; results: [string, RunResults][]; failed: [string, string][] } | null>(null);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const tabs = desk?.book.sheets.filter((s) => s.id !== desk.book.active) ?? [];
  const other = choice === "file" ? file : tabs.find((s) => s.id === choice)?.doc ?? null;
  const differences = useMemo(() => (other ? diffProcesses(doc, other) : []), [doc, other]);
  const names: [string, string] = [doc.name, other?.name === doc.name ? t("analysis.processes.second", { name: doc.name }) : other?.name ?? ""];

  const read = async (chosen?: File) => {
    if (!chosen) return;
    try {
      const parsed = parseDocument(await chosen.text());
      if (!parsed.ok) return setError(t(`file.error_${parsed.reason}`, { file: chosen.name }));
      setFile(parsed.doc);
      setChoice("file");
      setError("");
    } catch {
      setError(t("documents.readError", { file: chosen.name }));
    }
  };
  const solve = async () => {
    if (!client || !other) return;
    const results: [string, RunResults][] = [], failed: [string, string][] = [];
    for (const [k, d] of [doc, other].entries()) {
      setSolving(names[k]);
      try {
        const { result } = await client.simulate({ ...d, results: undefined });
        const issue = result.issues.find((i) => i.severity === "error") ?? result.issues[0];
        if (result.converged) results.push([names[k], result.document.results as unknown as RunResults]);
        else failed.push([names[k], issue ? issueText(t, issue) : t("analysis.compare.no_result")]);
      } catch (e) {
        failed.push([names[k], String(e)]);
      }
      if (!mounted.current) return;
    }
    setSolving("");
    setSolved({ a: doc, b: other, results, failed });
  };
  // An answer belongs to the inputs it was solved with.
  const answer = solved && solved.a === doc && solved.b === other ? solved : null;
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-muted">
          {t("analysis.processes.other")}
          <select value={other ? choice : ""} onChange={(e) => setChoice(e.target.value)} className="h-8 w-72 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text">
            <option value="" disabled>{t("analysis.processes.choose")}</option>
            {tabs.map((s) => <option key={s.id} value={s.id}>{s.doc.name}</option>)}
            {file && <option value="file">{file.name}</option>}
          </select>
        </label>
        <Button type="button" variant="secondary" onClick={() => picker.current?.click()}>{t("analysis.processes.file")}</Button>
        <input ref={picker} type="file" hidden aria-label={t("analysis.processes.file")} accept=".json,application/json"
          onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} />
        <Button type="button" disabled={!other || status.state !== "ready" || solving !== ""} onClick={() => void solve()}>{t("analysis.processes.solve")}</Button>
        <span role="status" className="text-sm text-muted">{solving && t("analysis.processes.solving", { name: solving })}</span>
      </div>
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
      {!other && <p className="text-sm text-muted">{t("analysis.processes.need")}</p>}
      {other && (
        <Card title={t("analysis.processes.inputs")}>
          {differences.length ? <DifferenceTable a={doc} b={other} names={names} rows={differences} /> : <p className="text-sm">{t("analysis.processes.same")}</p>}
        </Card>
      )}
      {answer?.failed.map(([name, message]) => <p key={name} className="border-l-2 border-accent pl-3 text-sm">{t("analysis.processes.no_answer", { name })} {message}</p>)}
      {answer && answer.results.length > 0 && (
        <FlowsheetTables all doc={{ streams: byId(answer.a.streams, answer.b.streams), components: byId(answer.a.components, answer.b.components) }} answers={answer.results} />
      )}
      {other && <p className="text-xs text-subtle">{t("analysis.processes.help")}</p>}
    </div>
  );
}

/** The inputs that differ, each side under its name. */
export function DifferenceTable({ a, b, names, rows }: { a: Flowsheet; b: Flowsheet; names: [string, string]; rows: Difference[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const component = (id: string) => [...a.components, ...b.components].find((c) => c.id === id)?.name ?? id;
  const words = (s: string) => s.replace(/_/g, " ");
  const label = (d: Difference): string => {
    const named = (key: string) => t(`analysis.processes.${key}`);
    if (d.field === "pair") return t("analysis.processes.pair", { pair: d.detail!.split("–").map(component).join("–"), name: d.id });
    if (d.group === "process") return named(d.field);
    const item = d.group === "component" ? component(d.id) : d.id;
    if (!d.field) return item;
    const field = d.field === "mole_fraction" ? `x ${component(d.detail!)}`
      : ["connection", "type", "data"].includes(d.field) ? named(d.field)
      : d.field === "cas" ? "CAS" : resultName(t, d.field) === d.field ? words(d.field) : resultName(t, d.field);
    return `${item} · ${field}`;
  };
  const show = (d: Difference, v: Side, only: "only_this" | "only_other"): string => {
    if (v === undefined) return "–";
    if (typeof v === "number") return formatNumber(v, i18n.resolvedLanguage, 4);
    if (typeof v === "string") {
      if (d.field === "thermo") return t(`thermo.packages.${v}.name`);
      const text = d.group === "unit" && (d.field === "" || d.field === "type") ? t(`units.${v}`, { defaultValue: v })
        : d.group === "unit" ? t(`flowsheet.${d.field}.${v}`, { defaultValue: component(v) === v ? words(v) : component(v) }) : v;
      return d.field ? text : `${text}, ${t(`analysis.processes.${only}`)}`;
    }
    if ("entries" in v) return t("analysis.processes.entries", { count: v.entries });
    const unit = units.unit(d.field);
    return `${formatNumber(units.toDisplay(d.field, v.value), i18n.resolvedLanguage, units.digits(d.field))}${unit === "–" ? "" : ` ${unit}`}`;
  };
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{[t("analysis.processes.item"), ...names].map((h, k) => <th key={k} scope="col" className="px-2 py-1.5 text-left font-medium">{h}</th>)}</tr>
        </thead>
        <tbody>{rows.map((d) => {
          const before = show(d, d.before, "only_this"), after = show(d, d.after, "only_other");
          return (
            <tr key={[d.group, d.id, d.field, d.detail].join("|")} className="border-b border-border last:border-b-0">
              <th scope="row" className="px-2 py-1 text-left font-normal">{label(d)}</th>
              <td className="px-2 py-1">{before}</td>
              {/* Lists and values that look alike on screen still differ. */}
              <td className="px-2 py-1 font-medium">{after}{before === after && ` (${t("analysis.processes.changed")})`}</td>
            </tr>
          );
        })}</tbody>
      </table>
    </div>
  );
}
