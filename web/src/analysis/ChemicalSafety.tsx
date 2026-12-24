import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { Component } from "@/opd/types";
import { chemicalsOf, isoToday, type ChemicalRecords, type HazardRow, type PairRow, type SheetRow } from "@/safety/record";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { Grid } from "./CostTools";
import { Badge, CheckMessages, DateField, SafetyNote, SelectField, TextField, nodeKey, useCheck, useNodes } from "./SafetyFields";
import { Card } from "./shared";

/** The chemical records of the document, the change of one part, and the names of the components. */
function useChemicals() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const records = chemicalsOf(doc);
  const save = (part: Partial<ChemicalRecords>) => dispatch({ type: "set_safety", input: { chemicals: { ...doc.safety?.chemicals, ...part } } });
  const byCas = (cas: string) => doc.components.find((c) => c.cas === cas)?.name ?? cas;
  const byId = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  return { t, doc, records, save, readOnly, byCas, byId };
}
const filled = (...values: string[]) => values.every((v) => v.trim() !== "");
const list = (doc: { components: Component[] }) => ({ components: doc.components });

/** Records with one line each; the chosen one is open for editing. */
export function Records<T>({ rows, title, complete, disabled, onChange, open, setOpen, children }: {
  rows: T[]; title: (row: T) => string; complete: (row: T) => boolean; disabled: boolean; onChange: (rows: T[]) => void; open: number | null; setOpen: (k: number | null) => void;
  children: (row: T, set: (patch: Partial<T>) => void) => ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <ul className="flex flex-col divide-y divide-border">
      {rows.map((row, k) => (
        <li key={k} className="flex flex-col gap-3 py-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="min-w-0 flex-1">{title(row)}</span>
            {!complete(row) && <Badge tone="warn">{t("safety.chemicals.incomplete")}</Badge>}
            <Button type="button" size="sm" variant="ghost" aria-expanded={open === k} onClick={() => setOpen(open === k ? null : k)}>{t(open === k ? "safety.chemicals.close" : "safety.chemicals.edit")}</Button>
            <Button type="button" size="sm" variant="ghost" disabled={disabled} onClick={() => { onChange(rows.filter((_, i) => i !== k)); setOpen(null); }}>{t("safety.chemicals.remove")}</Button>
          </div>
          {open === k && <div className="grid items-end gap-3 bg-surface-muted p-3 sm:grid-cols-2 lg:grid-cols-4">{children(row, (patch) => onChange(rows.map((r, i) => (i === k ? { ...r, ...patch } : r))))}</div>}
        </li>
      ))}
    </ul>
  );
}

/** Choice of a component with a CAS number and the button that adds a record for it. */
function AddRecord({ label, disabled, onAdd, children }: { label: string; disabled: boolean; onAdd: (cas: string) => void; children?: ReactNode }) {
  const { t, doc } = useChemicals();
  const [picked, setPicked] = useState("");
  const known = doc.components.filter((c) => c.cas), without = doc.components.filter((c) => !c.cas);
  const cas = known.some((c) => c.cas === picked) ? picked : known[0]?.cas ?? "";
  if (!doc.components.length) return <p className="text-sm text-muted">{t("safety.chemicals.none")}</p>;
  return (
    <>
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-64 max-w-full"><SelectField label={t("safety.chemicals.component")} value={cas} options={known.map((c) => ({ value: c.cas!, label: `${c.name} · ${c.cas}` }))} onChange={setPicked} /></div>
        <Button type="button" disabled={disabled || !cas} onClick={() => onAdd(cas)}>{label}</Button>
        {children}
      </div>
      {without.length > 0 && <p className="text-xs text-muted">{t("safety.chemicals.no_cas", { names: without.map((c) => c.name).join(", ") })}</p>}
    </>
  );
}

const sheetComplete = (r: SheetRow) => filled(r.supplier, r.product_name, r.language, r.jurisdiction, r.version, r.revision_date, r.url ?? r.file_name ?? "");
type SheetAnswer = { components: { component: string; cas: string | null; sheets: (SheetRow & { old: boolean })[]; newest_revision: string | null }[] };
const answered = <T,>(result: AnalysisResult | undefined) => (result?.ok ? (result as unknown as T) : undefined);

/** Safety data sheets of the components and their age (T261). */
export function SafetySheets() {
  const { t, doc, records, save, readOnly, byCas, byId } = useChemicals();
  const [open, setOpen] = useState<number | null>(null);
  const rows = records.sheets;
  const name = (key: string) => t(`safety.chemicals.sheets.${key}`);
  const answer = useCheck("sds_links", list(doc), doc.components.length ? { as_of: isoToday(), max_age_days: records.max_age_days, records: rows.filter(sheetComplete) } : null);
  const result = answered<SheetAnswer>(answer.result);
  const change = (sheets: SheetRow[]) => save({ sheets });
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <AddRecord label={name("add")} disabled={readOnly} onAdd={(cas) => { change([...rows, { cas, supplier: "", product_name: byCas(cas), language: "", jurisdiction: "", version: "", revision_date: "", file_name: "" }]); setOpen(rows.length); }}>
        <label className="flex w-36 flex-col gap-1 text-xs text-muted">{name("max_age")}<NumberCell label={name("max_age")} value={records.max_age_days} onCommit={(v) => v !== null && v >= 0 && !readOnly && save({ max_age_days: Math.round(v) })} /></label>
      </AddRecord>
      <CheckMessages answer={answer} />
      {result && (
        <Card title={name("overview")}>
          <Grid headers={[t("safety.chemicals.component"), name("state"), "CAS", name("newest")]}
            rows={result.components.map((c) => ({ key: c.component, cells: [byId(c.component),
              <Badge key="s" tone={!c.sheets.length ? "error" : c.sheets[0].old ? "warn" : "ok"}>{name(!c.sheets.length ? "missing" : c.sheets[0].old ? "old" : "current")}</Badge>, c.cas ?? "–",
              c.sheets[0]?.url ? <a key="l" className="text-accent-strong hover:underline" href={c.sheets[0].url} target="_blank" rel="noopener noreferrer">{c.newest_revision}</a> : c.newest_revision ?? "–"] }))} />
        </Card>
      )}
      {rows.length > 0 && (
        <Card title={name("records")}>
          <Records rows={rows} complete={sheetComplete} disabled={readOnly} onChange={change} open={open} setOpen={setOpen} title={(r) => [byCas(r.cas), r.supplier, r.revision_date].filter(Boolean).join(" · ")}>
            {(r, set) => <>
              {(["supplier", "product_name", "language", "version"] as const).map((key) => <TextField key={key} label={name(key)} value={r[key]} disabled={readOnly} onCommit={(v) => set({ [key]: v })} />)}
              <TextField label={t("safety.chemicals.jurisdiction")} value={r.jurisdiction} disabled={readOnly} onCommit={(v) => set({ jurisdiction: v })} />
              <DateField label={name("revision_date")} value={r.revision_date} disabled={readOnly} onChange={(v) => set({ revision_date: v })} />
              <div className="sm:col-span-2"><TextField label={name("link")} value={r.url ?? r.file_name ?? ""} disabled={readOnly}
                onCommit={(v) => set(/^https?:/i.test(v.trim()) ? { url: v.trim(), file_name: undefined } : { file_name: v.trim(), url: undefined })} /></div>
            </>}
          </Records>
        </Card>
      )}
      <p className="text-xs text-subtle">{name("help")}</p>
      <SafetyNote />
    </div>
  );
}

const hazardComplete = (r: HazardRow) => filled(r.jurisdiction, r.hazard_class, r.category, r.h_code, r.source, r.date);
type HazardAnswer = { jurisdictions: string[]; components: { component: string; by_jurisdiction: Record<string, HazardRow[]> }[];
  disagreements: { component: string; hazard_class: string; jurisdictions: string[]; kind: "coverage" | "classification" }[] };

/** GHS classes by component and region, as entered from a source (T262). */
export function HazardClasses() {
  const { t, doc, records, save, readOnly, byCas, byId } = useChemicals();
  const [open, setOpen] = useState<number | null>(null);
  const rows = records.hazards;
  const name = (key: string) => t(`safety.chemicals.hazards.${key}`);
  const answer = useCheck("ghs", list(doc), rows.some(hazardComplete) ? { records: rows.filter(hazardComplete) } : null);
  const result = answered<HazardAnswer>(answer.result);
  const change = (hazards: HazardRow[]) => save({ hazards });
  const last = rows[rows.length - 1];
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      {/* A new entry starts with the region, source and date of the last one. */}
      <AddRecord label={name("add")} disabled={readOnly} onAdd={(cas) => { change([...rows, { cas, jurisdiction: last?.jurisdiction ?? "", hazard_class: "", category: "", h_code: "", pictogram: null, signal_word: null, source: last?.source ?? "", date: last?.date ?? "" }]); setOpen(rows.length); }} />
      <CheckMessages answer={answer} />
      {result && (
        <Card title={name("overview")}>
          <Grid headers={[t("safety.chemicals.component"), ...result.jurisdictions]}
            rows={result.components.map((c) => ({ key: c.component, cells: [byId(c.component), ...result.jurisdictions.map((j) => (c.by_jurisdiction[j].length
              ? <ul key={j} className="flex flex-col gap-0.5 text-left font-sans">{c.by_jurisdiction[j].map((h, k) => <li key={k}><b className="num font-semibold">{h.h_code}</b> {h.hazard_class}, {h.category}{h.signal_word ? ` · ${name(h.signal_word)}` : ""}{h.pictogram ? ` · ${h.pictogram}` : ""}</li>)}</ul>
              : <span key={j} className="text-muted">{name("missing")}</span>))] }))} />
          {result.disagreements.length > 0 && <>
            <h3 className="text-sm font-semibold">{name("differences")}</h3>
            <ul className="list-disc pl-5 text-sm">{result.disagreements.map((d, k) => <li key={k}>{byId(d.component)}, {d.hazard_class}: {d.jurisdictions.join(" / ")}, {name(d.kind)}</li>)}</ul>
          </>}
        </Card>
      )}
      {rows.length > 0 && (
        <Card title={name("records")}>
          <Records rows={rows} complete={hazardComplete} disabled={readOnly} onChange={change} open={open} setOpen={setOpen} title={(r) => [byCas(r.cas), r.jurisdiction, r.h_code, r.hazard_class].filter(Boolean).join(" · ")}>
            {(r, set) => <>
              {(["hazard_class", "category"] as const).map((key) => <TextField key={key} label={name(key)} value={r[key]} disabled={readOnly} onCommit={(v) => set({ [key]: v })} />)}
              <TextField label={name("h_code")} value={r.h_code} disabled={readOnly} onCommit={(v) => set({ h_code: v.trim().replace(/^h/, "H") })} />
              <TextField label={t("safety.chemicals.jurisdiction")} value={r.jurisdiction} disabled={readOnly} onCommit={(v) => set({ jurisdiction: v })} />
              <SelectField label={name("signal_word")} value={r.signal_word ?? ""} disabled={readOnly} onChange={(v) => set({ signal_word: v || null })} options={["", "danger", "warning"].map((value) => ({ value, label: name(value || "no") }))} />
              <SelectField label={name("pictogram")} value={r.pictogram ?? ""} disabled={readOnly} onChange={(v) => set({ pictogram: v || null })} options={[{ value: "", label: name("no") }, ...Array.from({ length: 9 }, (_, k) => ({ value: `GHS0${k + 1}`, label: `GHS0${k + 1}` }))]} />
              <TextField label={t("safety.chemicals.source")} value={r.source} disabled={readOnly} onCommit={(v) => set({ source: v })} />
              <DateField label={t("safety.chemicals.date")} value={r.date} disabled={readOnly} onChange={(v) => set({ date: v })} />
            </>}
          </Records>
        </Card>
      )}
      <p className="text-xs text-subtle">{name("help")}</p>
      <SafetyNote />
    </div>
  );
}

const RESULTS = ["incompatible", "caution", "no reaction expected"] as const;
const TONE = { incompatible: "error", caution: "warn", "no reaction expected": "ok" } as const;
const pairComplete = (r: PairRow) => filled(r.hazard_text, r.evidence.source, r.evidence.date);
type Cell = { status: "reviewed" | "unreviewed" | "conflicting" | "not assessed"; result: PairRow["result"] | null } | null;
type PairAnswer = { components: string[]; matrix: Record<string, Record<string, Cell>>; missing_composition: string[] };

/** Matrix of the components that meet in the flowsheet, a unit or a stream (T263). */
export function Compatibility() {
  const { t, doc, records, save, readOnly, byId } = useChemicals();
  const { run, stale } = useRun();
  const nodes = useNodes(doc);
  const [scope, setScope] = useState("");
  const [pair, setPair] = useState<[string, string] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const name = (key: string, more: Record<string, unknown> = {}) => t(`safety.chemicals.pairs.${key}`, more);
  // Records of a deleted component stay in the file but are not sent, because the engine refuses unknown ones.
  const ids = new Set(doc.components.map((c) => c.id));
  const known = records.pairs.filter((r) => r.pair.every((id) => ids.has(id)));
  const node = nodes.find((n) => nodeKey(n.node) === scope)?.node;
  const answer = useCheck("compatibility", { ...list(doc), units: doc.units, streams: doc.streams, results: run.state === "done" && !stale ? run.results : null },
    doc.components.length > 1 ? { scope: node ?? { kind: "document" }, records: known.filter(pairComplete).map((r) => ({ ...r, review: { ...r.review, status: r.review.name && r.review.date ? "reviewed" : "unreviewed" } })) } : null);
  const result = answered<PairAnswer>(answer.result);
  const same = (r: PairRow) => pair !== null && r.pair.includes(pair[0]) && r.pair.includes(pair[1]);
  const mine = records.pairs.filter(same);
  const change = (rows: PairRow[]) => save({ pairs: [...records.pairs.filter((r) => !same(r)), ...rows] });
  const cell = (c: NonNullable<Cell>) => (c.result ? <Badge tone={TONE[c.result]}>{name(c.result)}</Badge> : <Badge tone={c.status === "conflicting" ? "error" : "plain"}>{name(`states.${c.status}`)}</Badge>);
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      {doc.components.length < 2 ? <p className="text-sm text-muted">{t("analysis.need_components", { count: 2 })}</p>
        : <div className="w-72 max-w-full"><SelectField label={name("scope")} value={node ? scope : ""} onChange={setScope} options={[{ value: "", label: name("all") }, ...nodes.map((n) => ({ value: nodeKey(n.node), label: n.label }))]} /></div>}
      <CheckMessages answer={answer} />
      {result && (
        <Card title={name("matrix")}>
          {result.missing_composition.length > 0 && <p className="text-sm text-warn-text">{name("missing_composition", { names: result.missing_composition.join(", ") })}</p>}
          {result.components.length < 2 ? <p className="text-sm text-muted">{name("need_two")}</p> : <>
            <div className="overflow-x-auto">
              <table className="text-sm">
                <thead><tr><td />{result.components.slice(0, -1).map((id) => <th key={id} scope="col" className="px-2 py-1.5 text-left text-xs font-medium text-muted">{byId(id)}</th>)}</tr></thead>
                <tbody>{result.components.slice(1).map((row, k) => (
                  <tr key={row} className="border-t border-border">
                    <th scope="row" className="px-2 py-1.5 text-left font-medium">{byId(row)}</th>
                    {result.components.slice(0, -1).map((column, j) => (
                      <td key={column} className="px-1 py-1">{j <= k && (
                        <button type="button" aria-pressed={pair !== null && pair.includes(row) && pair.includes(column)} aria-label={`${byId(row)} + ${byId(column)}`} onClick={() => { setPair([row, column]); setOpen(null); }}
                          className="rounded-sm p-1 hover:bg-surface-muted aria-pressed:outline aria-pressed:outline-2 aria-pressed:outline-accent">{cell(result.matrix[row][column]!)}</button>
                      )}</td>
                    ))}
                  </tr>
                ))}</tbody>
              </table>
            </div>
            {!pair && <p className="text-xs text-subtle">{name("choose")}</p>}
          </>}
        </Card>
      )}
      {pair && ids.has(pair[0]) && ids.has(pair[1]) && (
        <Card title={`${byId(pair[0])} + ${byId(pair[1])}`}>
          <Records rows={mine} complete={pairComplete} disabled={readOnly} onChange={change} open={open} setOpen={setOpen} title={(r) => [name(r.result), r.hazard_text, r.evidence.source].filter(Boolean).join(" · ")}>
            {(r, set) => <>
              <SelectField label={name("result")} value={r.result} disabled={readOnly} onChange={(v) => set({ result: v as PairRow["result"] })} options={RESULTS.map((value) => ({ value, label: name(value) }))} />
              <div className="sm:col-span-1 lg:col-span-3"><TextField label={name("hazard_text")} value={r.hazard_text} disabled={readOnly} onCommit={(v) => set({ hazard_text: v })} /></div>
              <TextField label={t("safety.chemicals.source")} value={r.evidence.source} disabled={readOnly} onCommit={(v) => set({ evidence: { ...r.evidence, source: v } })} />
              <DateField label={t("safety.chemicals.date")} value={r.evidence.date} disabled={readOnly} onChange={(v) => set({ evidence: { ...r.evidence, date: v } })} />
              <TextField label={name("reviewed_by")} value={r.review.name ?? ""} disabled={readOnly} onCommit={(v) => set({ review: { ...r.review, name: v.trim() || null } })} />
              <DateField label={name("review_date")} value={r.review.date ?? ""} disabled={readOnly} onChange={(v) => set({ review: { ...r.review, date: v || null } })} />
            </>}
          </Records>
          <Button type="button" size="sm" variant="secondary" className="self-start" disabled={readOnly}
            onClick={() => { change([...mine, { kind: "component", pair, result: "caution", hazard_text: "", evidence: { source: "", date: "" }, review: { status: "unreviewed", name: null, date: null } }]); setOpen(mine.length); }}>{name("add")}</Button>
        </Card>
      )}
      <p className="text-xs text-subtle">{name("help")}</p>
      <SafetyNote />
    </div>
  );
}
