import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Stream, StreamState } from "@/opd/types";
import { downloadText, tableCsv } from "@/results/csv";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { feedState, merged, readFeedTable, templateRows, type Basis, type Choices } from "./feedTable";
import { readFile, readText, type Sheet } from "./sheets";
import { FEED_UNITS, unitOf, unitsOf } from "./units";

/** Opens the window from anywhere (File menu, feed editor). */
export const OPEN_FEEDS = "opd:open-feeds";
export const openFeedImport = () => window.dispatchEvent(new Event(OPEN_FEEDS));

const box = "h-7 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

/** The window for reading feeds from a table (T1025); one of it stands beside the pages. */
export function FeedImport() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN_FEEDS, show);
    return () => window.removeEventListener(OPEN_FEEDS, show);
  }, []);
  return open ? <FeedWindow onClose={() => setOpen(false)} /> : null;
}

function FeedWindow({ onClose }: { onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const { doc, dispatch, readOnly } = useFlowsheet();
  const units = useUnits();
  const dialog = useRef<HTMLDialogElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const [sheets, setSheets] = useState<Sheet[] | null>(null);
  const [sheet, setSheet] = useState(0);
  const [failed, setFailed] = useState(false);
  const [chosen, setChosen] = useState<Partial<Omit<Choices, "units">> & { units: Partial<Choices["units"]> }>({ units: {} });
  const [targets, setTargets] = useState<Record<number, string>>({});
  useEffect(() => { dialog.current?.showModal(); }, []);

  const feeds = useMemo(() => {
    const ids = new Map(doc.units.filter((u) => u.type === "feed").map((u) => [u.id, u]));
    return doc.streams.filter((s) => ids.has(s.from.unit)).map((stream) => ({ stream, unit: ids.get(stream.from.unit)! }));
  }, [doc]);
  const tables = useMemo(() => (sheets ?? []).map((s) => readFeedTable(s.rows, doc.components)), [sheets, doc.components]);
  const table = tables[sheet] ?? null;
  const show = (loaded: Sheet[] | null) => {
    setFailed(!loaded?.length);
    setSheets(loaded);
    setSheet(Math.max(0, (loaded ?? []).findIndex((s) => readFeedTable(s.rows, doc.components))));
    setTargets({});
    setChosen({ units: {} });
  };

  // Units the table does not give start from the app's own unit set.
  const shownUnit = (field: string, fallback: string) => unitOf(units.unit(field)) ?? fallback;
  const choices: Choices = {
    decimal: chosen.decimal ?? table?.decimal ?? ".",
    basis: chosen.basis ?? table?.basis ?? "mole",
    units: { temperature: shownUnit("temperature", "K"), pressure: shownUnit("pressure", "Pa"), flow: shownUnit("molar_flow", "mol/s"), composition: shownUnit("molar_flow", "mol/s"), ...chosen.units },
  };
  const matching = (name: string, row: number, count: number) => {
    const same = (a?: string) => !!a && a.trim().toLocaleLowerCase(lang) === name.trim().toLocaleLowerCase(lang);
    const hit = feeds.find(({ stream, unit }) => same(stream.id) || same(unit.id) || same(unit.label));
    return hit?.stream.id ?? (count === 1 && feeds.length === 1 && row === 0 ? feeds[0].stream.id : "");
  };
  const target = (row: number) => targets[row] ?? (table ? matching(table.streams[row], row, table.streams.length) : "");
  const before = (id: string): StreamState => feeds.find((f) => f.stream.id === id)?.stream.state ?? {};
  const rows = table ? table.streams.map((_, k) => ({ ...feedState(table, k, choices, doc.components, before(target(k))), id: target(k) })) : [];
  const used = rows.filter((r) => r.id);
  const twice = used.length !== new Set(used.map((r) => r.id)).size;
  const ready = used.some((r) => Object.keys(r.state).length > 0) && !twice && !doc.assignment && !readOnly;

  const missingUnits = table ? ([["temperature", ["temperature"]], ["pressure", ["pressure"]], ["flow", ["molar_flow", "mass_flow"]]] as const)
    .filter(([field]) => table.columns.some((c) => c.field === field && !c.unit)) : [];
  const partUnit = table?.columns.some((c) => c.field === "composition" && !(c.unit && FEED_UNITS[c.unit].dimension !== "fraction"));
  const hasParts = table?.columns.some((c) => c.field === "composition");
  const left = table ? doc.components.filter((c) => hasParts && !table.columns.some((k) => k.component === c.id)) : [];

  const unitSelect = (field: keyof Choices["units"], dimensions: readonly ("temperature" | "pressure" | "molar_flow" | "mass_flow")[]) => (
    <label key={field} className="flex items-center gap-1.5">
      {t(`feeds.unit_of.${field}`)}
      <select className={box} value={choices.units[field]} onChange={(e) => setChosen({ ...chosen, units: { ...chosen.units, [field]: e.target.value } })}>
        {unitsOf(...dimensions).map((u) => <option key={u} value={u}>{FEED_UNITS[u].names[0]}</option>)}
      </select>
    </label>
  );

  const value = (state: StreamState, field: "temperature" | "pressure" | "molar_flow" | "vapor_fraction") => {
    const q = state[field];
    return q ? units.toDisplay(field, q.value).toLocaleString(lang, { maximumSignificantDigits: 6 }) : "–";
  };
  const change = (old: string, next: string) => (old === next ? <span className="text-muted">{next}</span>
    : <><span className="sr-only">{t("feeds.was")} </span><del className="mr-1.5 text-muted">{old === "–" ? "" : old}</del><ins className="font-medium no-underline">{next}</ins></>);
  const thermal = rows.some((r) => r.state.vapor_fraction) ? ["temperature", "vapor_fraction"] as const : ["temperature"] as const;
  const fields = [...thermal, "pressure", "molar_flow"] as const;
  const parts = table ? doc.components.filter((c) => table.columns.some((k) => k.component === c.id)) : [];

  const template = () => {
    const header = [t("flowsheet.stream"), ...(["temperature", "pressure", "molar_flow"] as const).map((f) => `${t(`flowsheet.specs.${f}`)} [${units.unit(f)}]`), ...doc.components.map((c) => c.name)];
    downloadText(tableCsv([{ headers: header, rows: templateRows(feeds.map(({ stream, unit }) => ({ name: unit.id, state: stream.state ?? {} })), doc.components, "mole", units.toDisplay) }], lang), "feeds.csv");
  };
  const apply = () => {
    const states: Record<string, StreamState> = {};
    for (const r of used) if (Object.keys(r.state).length) states[r.id] = merged(before(r.id), r.state);
    dispatch({ type: "set_feeds", states });
    onClose();
  };
  const name = ({ stream, unit }: { stream: Stream; unit: { id: string; label?: string } }) => `${unit.id}${unit.label ? ` · ${unit.label}` : ""} (${stream.id})`;

  return (
    <dialog ref={dialog} aria-label={t("feeds.title")} onClose={onClose}
      className="m-auto max-h-[88dvh] w-[min(64rem,94vw)] flex-col overflow-hidden rounded-md border border-border bg-surface text-sm text-text shadow-[var(--opd-shadow)] open:flex"
      onPaste={(e) => {
        const text = e.clipboardData.getData("text/plain");
        if (!text.includes("\t") && !text.includes("\n")) return;
        e.preventDefault();
        show([{ name: t("feeds.pasted"), rows: readText(text) }]);
      }}>
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="font-semibold">{t("feeds.title")}</h2>
        <button type="button" aria-label={t("studio.close")} onClick={() => dialog.current?.close()}><X size={18} /></button>
      </header>
      <div className="flex min-h-0 flex-col gap-3 overflow-auto p-4">
        <p className="max-w-3xl text-muted">{t("feeds.intro")}</p>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" size="sm" onClick={() => file.current?.click()}>{t("feeds.choose")}</Button>
          <Button type="button" size="sm" variant="secondary" disabled={!feeds.length} onClick={template}>{t("feeds.template")}</Button>
          <input ref={file} type="file" hidden accept=".xlsx,.xlsm,.csv,.tsv,.txt" aria-label={t("feeds.choose")}
            onChange={(e) => { const picked = e.target.files?.[0]; e.target.value = ""; if (picked) void readFile(picked).then(show); }} />
          {sheets && sheets.length > 1 && (
            <label className="flex items-center gap-1.5">{t("feeds.sheet")}
              <select className={box} value={sheet} onChange={(e) => { setSheet(Number(e.target.value)); setTargets({}); setChosen({ units: {} }); }}>
                {sheets.map((s, k) => <option key={s.name} value={k}>{s.name}</option>)}
              </select>
            </label>
          )}
        </div>
        {failed && <p role="alert" className="text-error">{t("feeds.cannot_read")}</p>}
        {sheets && !failed && !table && <p role="alert" className="text-error">{t("feeds.no_table")}</p>}
        {!feeds.length && <p role="alert" className="text-warn-text">{t("feeds.no_feeds")}</p>}
        {doc.assignment && <p role="alert" className="text-warn-text">{t("feeds.assignment")}</p>}

        {table && (
          <>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-border pt-3">
              {hasParts && (
                <label className="flex items-center gap-1.5">{t("feeds.basis.label")}
                  <select className={box} value={choices.basis} onChange={(e) => setChosen({ ...chosen, basis: e.target.value as Basis })}>
                    {(["mole", "mass", "flow"] as const).map((b) => <option key={b} value={b}>{t(`feeds.basis.${b}`)}</option>)}
                  </select>
                </label>
              )}
              {table.columns.some((c) => c.values.some((v) => typeof v === "string" && /[.,]/.test(v))) && (
                <label className="flex items-center gap-1.5">{t("feeds.decimal")}
                  <select className={box} value={choices.decimal} onChange={(e) => setChosen({ ...chosen, decimal: e.target.value as "." | "," })}>
                    <option value=".">0.5</option><option value=",">0,5</option>
                  </select>
                </label>
              )}
              {missingUnits.map(([field, dimensions]) => unitSelect(field, dimensions))}
              {choices.basis === "flow" && partUnit && unitSelect("composition", ["molar_flow", "mass_flow"])}
            </div>
            {missingUnits.length > 0 && <p className="text-warn-text">{t("feeds.no_unit")}</p>}
            {table.unused.length > 0 && <p className="text-muted">{t("feeds.unused", { names: table.unused.slice(0, 12).join(", ") })}</p>}
            {left.length > 0 && <p className="text-muted">{t("feeds.left", { names: left.map((c) => c.name).join(", ") })}</p>}
            <div className="overflow-x-auto">
              <table className="w-full">
                <caption className="pb-1 text-left font-semibold">{t("feeds.preview")}</caption>
                <thead className="text-xs text-muted">
                  <tr>
                    <th scope="col" className="px-2 py-1 text-left font-medium">{t("feeds.in_table")}</th>
                    <th scope="col" className="px-2 py-1 text-left font-medium">{t("feeds.into")}</th>
                    {fields.map((f) => <th scope="col" key={f} className="px-2 py-1 text-right font-medium">{t(`flowsheet.specs.${f}`)}{units.unit(f) === "–" ? "" : ` [${units.unit(f)}]`}</th>)}
                    {parts.map((c) => <th scope="col" key={c.id} className="px-2 py-1 text-right font-medium">x {c.name}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, k) => {
                    const old = r.id ? before(r.id) : {};
                    const next = r.id ? merged(old, r.state) : r.state;
                    return (
                      <tr key={k} className={r.id ? "border-t border-border align-top" : "border-t border-border align-top text-muted"}>
                        <th scope="row" className="px-2 py-1.5 text-left font-medium">{r.name}
                          {r.notes.map((n, i) => <p key={i} className="max-w-64 text-xs font-normal text-warn-text">{t(`feeds.notes.${n.key}`, n.params ?? {})}</p>)}
                        </th>
                        <td className="px-2 py-1">
                          <select className={box} aria-label={t("feeds.into_for", { name: r.name })} value={r.id} onChange={(e) => setTargets({ ...targets, [k]: e.target.value })}>
                            <option value="">{t("feeds.not_used")}</option>
                            {feeds.map((f) => <option key={f.stream.id} value={f.stream.id}>{name(f)}</option>)}
                          </select>
                        </td>
                        {fields.map((f) => <td key={f} className="num whitespace-nowrap px-2 py-1.5 text-right">{r.id ? change(value(old, f), value(next, f)) : value(next, f)}</td>)}
                        {parts.map((c) => {
                          const share = (s: StreamState) => (s.mole_fractions?.[c.id] === undefined ? "–" : s.mole_fractions[c.id].toLocaleString(lang, { maximumFractionDigits: 4 }));
                          return <td key={c.id} className="num whitespace-nowrap px-2 py-1.5 text-right">{r.id ? change(share(old), share(next)) : share(next)}</td>;
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {twice && <p role="alert" className="text-error">{t("feeds.twice")}</p>}
          </>
        )}
      </div>
      <footer className="flex items-center justify-end gap-2 border-t border-border px-4 py-3">
        <Button type="button" size="sm" variant="secondary" onClick={() => dialog.current?.close()}>{t("feeds.cancel")}</Button>
        <Button type="button" size="sm" disabled={!ready} onClick={apply}>{t("feeds.apply", { count: used.length })}</Button>
      </footer>
    </dialog>
  );
}
