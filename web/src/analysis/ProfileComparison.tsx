import { Download } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { issueText } from "@/flowsheet/SidePanel";
import type { Flowsheet } from "@/opd/types";
import { downloadText, tableCsv } from "@/results/csv";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRevisions } from "@/state/revisions";
import type { Profile, RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { diffProcesses } from "./processDiff";
import { SelectField } from "./SafetyFields";
import { Card } from "./shared";

/** More lines than this cannot be told apart. */
const MOST = 5;
interface Source { id: string; name: string; doc: Flowsheet }
interface Solved { id: string; name: string; doc: Flowsheet; profiles: Record<string, Profile> }

/** Profiles of one unit for several versions of the process or open processes, on the same axes (T228). */
export function ProfileComparison() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const desk = useDocuments();
  const { client, status } = useEngine();
  const units = useUnits();
  const [picked, setPicked] = useState<string[]>([]);
  const [solving, setSolving] = useState("");
  const [answer, setAnswer] = useState<{ doc: Flowsheet; runs: Solved[]; failed: [string, string][] } | null>(null);
  const [unit, setUnit] = useState("");
  const [series, setSeries] = useState("");
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const when = (time: string) => new Date(time).toLocaleString(i18n.resolvedLanguage, { dateStyle: "medium", timeStyle: "short" });
  const versions = useRevisions().filter(r => !!desk && r.document === desk.book.active && (!r.run || r.run.status === "succeeded"))
    .map((r) => ({ id: r.id, name: `${r.note ?? t(`analysis.revisions.reason_${r.reason}`)}, ${when(r.time)}`, doc: r.doc, count: diffProcesses(r.doc, doc).length }))
    // A version with the inputs of now would draw the same line twice.
    .filter((r) => r.count > 0);
  const tabs = (desk?.book.sheets ?? []).filter((s) => s.id !== desk!.book.active).map((s) => ({ id: s.id, name: s.doc.name, doc: s.doc, count: null }));
  const sources = [...versions, ...tabs];
  const chosen = sources.filter((s) => picked.includes(s.id));

  const solve = async () => {
    if (!client) return;
    const runs: Solved[] = [], failed: [string, string][] = [];
    const all: Source[] = [{ id: "now", name: t("analysis.revisions.now"), doc }, ...chosen];
    for (const s of all) {
      setSolving(s.name);
      try {
        const { result } = await client.simulate({ ...s.doc, results: undefined });
        const issue = result.issues.find((i) => i.severity === "error") ?? result.issues[0];
        if (result.converged) runs.push({ ...s, profiles: (result.document.results as unknown as RunResults).profiles ?? {} });
        else failed.push([s.name, issue ? issueText(t, issue) : t("analysis.compare.no_result")]);
      } catch (e) {
        failed.push([s.name, String(e)]);
      }
      if (!mounted.current) return;
    }
    setSolving("");
    setAnswer({ doc, runs, failed });
  };

  // An answer belongs to the inputs it was solved with.
  const current = answer?.doc === doc ? answer : null;
  const unitIds = [...new Set((current?.runs ?? []).flatMap((r) => Object.keys(r.profiles)))];
  const id = unitIds.includes(unit) ? unit : unitIds[0];
  const withUnit = (current?.runs ?? []).filter((r) => r.profiles[id]);
  const axis = withUnit[0]?.profiles[id].axis;
  const drawn = withUnit.filter((r) => r.profiles[id].axis.name === axis!.name);
  const names = [...new Set(drawn.flatMap((r) => Object.keys(r.profiles[id].series)))];
  const key = names.includes(series) ? series : names[0];
  const component = (name: string) => /^[xy]_/.test(name) ? drawn.flatMap((r) => r.doc.components).find((c) => c.id === name.slice(2)) : undefined;
  const label = (name: string) => {
    const c = component(name);
    return c ? `${name[0]} ${c.name}` : t(`flowsheet.specs.${name}`, { defaultValue: name });
  };
  const kindOfSeries = (name: string) => (component(name) ? "fraction" : name);
  const withUnitOf = (text: string, kind: string) => (units.unit(kind) === "–" ? text : `${text} [${units.unit(kind)}]`);
  const isStage = axis?.name === "stage";
  const xLabel = !axis ? "" : isStage ? t("profiles.stage") : withUnitOf(t(`flowsheet.specs.${axis.name}`, { defaultValue: axis.name }), axis.name);
  const yLabel = key ? withUnitOf(label(key), kindOfSeries(key)) : "";
  const lines: Line[] = drawn.filter((r) => r.profiles[id].series[key]).map((r) => {
    const p = r.profiles[id];
    return { id: r.id, name: r.name, color: `var(--opd-series-${current!.runs.indexOf(r) + 1})`, dashed: r.id !== "now",
      points: p.axis.values.map((x, k): [number, number] => [isStage ? x : units.toDisplay(p.axis.name, x), units.toDisplay(kindOfSeries(key), p.series[key].values[k])]) };
  });
  const save = () => {
    const rows = Array.from({ length: Math.max(...lines.map((l) => l.points.length)) }, (_, k) => lines.flatMap((l) => l.points[k] ?? [null, null]));
    downloadText(tableCsv([{ headers: lines.flatMap((l) => [`${l.name}: ${xLabel}`, `${l.name}: ${yLabel}`]), rows }], i18n.resolvedLanguage), "profiles.csv");
  };

  return (
    <div className="flex max-w-5xl flex-col gap-4">
      <Card title={t("analysis.profiles.with")}>
        {!sources.length ? <p className="text-sm text-muted">{t("analysis.profiles.none")}</p> : (
          <ul className="flex max-h-64 flex-col gap-1 overflow-auto text-sm">
            {sources.map((s) => (
              <li key={s.id}>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={picked.includes(s.id)} disabled={!picked.includes(s.id) && chosen.length >= MOST - 1}
                    onChange={(e) => setPicked(e.target.checked ? [...picked, s.id] : picked.filter((p) => p !== s.id))} />
                  <span className="min-w-0 flex-1 truncate">{s.name}</span>
                  <span className="text-xs text-muted">{s.count === null ? t("analysis.profiles.open_process") : t("analysis.profiles.differences", { count: s.count })}</span>
                </label>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" disabled={!chosen.length || status.state !== "ready" || solving !== ""} onClick={() => void solve()}>{t("analysis.profiles.solve")}</Button>
          <span role="status" className="text-sm text-muted">{solving && t("analysis.processes.solving", { name: solving })}</span>
        </div>
      </Card>
      {current?.failed.map(([name, why]) => <p key={name} role="alert" className="text-sm text-error">{name}: {why}</p>)}
      {current && !unitIds.length && <p className="text-sm text-muted">{t("analysis.profiles.no_profiles")}</p>}
      {current && lines.length > 0 && (
        <Card title={`${id}: ${label(key)}`}>
          <div className="flex flex-wrap items-end gap-3">
            <SelectField label={t("analysis.profiles.unit")} value={id} options={unitIds.map((u) => ({ value: u, label: u }))} onChange={setUnit} />
            <SelectField label={t("analysis.profiles.quantity")} value={key} options={names.map((n) => ({ value: n, label: label(n) }))} onChange={setSeries} />
            <Button type="button" variant="secondary" size="sm" onClick={save}><Download aria-hidden />{t("analysis.csv")}</Button>
          </div>
          <XYChart title={`${id}: ${label(key)}`} xLabel={xLabel} yLabel={yLabel} lines={lines} />
          {lines.length < current.runs.length && <p className="text-xs text-subtle">{t("analysis.profiles.left_out", { list: current.runs.filter((r) => !lines.some((l) => l.id === r.id)).map((r) => r.name).join("; ") })}</p>}
        </Card>
      )}
      <p className="text-xs text-subtle">{t("analysis.profiles.help", { count: MOST - 1 })}</p>
    </div>
  );
}
