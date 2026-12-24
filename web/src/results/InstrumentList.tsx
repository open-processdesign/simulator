import { Download } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { pidOf, reading, type Instrument, type PidValve } from "@/pid/model";
import type { RunResults } from "@/state/RunProvider";
import { fileName } from "@/state/persistence";
import { useUnits } from "@/units/UnitSetProvider";
import { downloadText, tableCsv } from "./csv";

export interface InstrumentRow { tag: string; on: string; instrument?: Instrument; valve?: PidValve; linked: string[] }

/** Instruments and valves of the P&ID by loop number; `linked` names the valve moved or the controllers that move it. */
export function instrumentRows(doc: Flowsheet): InstrumentRow[] {
  const { instruments, valves } = pidOf(doc);
  const loop = (tag: string) => Number(tag.slice(tag.lastIndexOf("-") + 1));
  return [
    ...instruments.map((i) => ({ tag: i.id, on: i.measures.id, instrument: i, linked: i.valve ? [i.valve] : [] })),
    ...valves.map((v) => ({ tag: v.id, on: v.stream, valve: v, linked: instruments.filter((i) => i.valve === v.id).map((i) => i.id) })),
  ].sort((a, b) => loop(a.tag) - loop(b.tag) || a.tag.localeCompare(b.tag, "en"));
}

/** Instrument list (T283): what the P&ID holds, with the solved value of instruments on streams. */
export function InstrumentList({ doc, results }: { doc: Flowsheet; results: RunResults | null }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const rows = instrumentRows(doc);
  const service = ({ instrument: i, valve: v }: InstrumentRow) => i ? `${t(`pid.variables.${i.variable}`)} · ${t(`pid.functions.${i.function}`)}` : t(`pid.valves.${v!.type}`);
  const value = ({ instrument: i }: InstrumentRow) => {
    const read = i && reading(i, results?.streams);
    return read ? `${formatNumber(units.toDisplay(read.name, read.value), i18n.resolvedLanguage, units.digits(read.name))} ${units.unit(read.name)}` : "–";
  };
  const columns: { key: string; text: (r: InstrumentRow) => string; num?: boolean }[] = [
    { key: "tag", text: (r) => r.tag },
    { key: "service", text: service },
    { key: "on", text: (r) => r.on },
    { key: "place", text: ({ instrument: i }) => (i ? t(`pid.places.${i.place}`) + (i.shared ? ` · ${t("instrument_list.shared")}` : "") : "–") },
    { key: "linked", text: (r) => r.linked.join(", ") || "–" },
    { key: "fail", text: ({ valve: v }) => (v?.fail ? t(`pid.fails.${v.fail}`) : "–") },
    { key: "value", text: value, num: true },
  ];
  const exportCsv = () => downloadText(tableCsv([{ headers: columns.map((c) => t(`instrument_list.${c.key}`)), rows: rows.map((r) => columns.map((c) => c.text(r))) }],
    i18n.resolvedLanguage), fileName(doc).replace(/\.opd\.json$/, "-instrument-list.csv"));
  return (
    <div className="flex flex-col gap-3">
      <div className="flex justify-end">
        <Button type="button" variant="secondary" size="sm" onClick={exportCsv}><Download aria-hidden />{t("engineering_lists.export")}</Button>
      </div>
      <div className="overflow-x-auto rounded-md border border-border bg-surface">
        <table className="w-full text-sm" aria-label={t("results.sections.instruments.title")}>
          <thead className="border-b border-border text-xs text-muted">
            <tr>{columns.map((c) => <th key={c.key} className={`px-2 py-1.5 font-medium ${c.num ? "text-right" : "text-left"}`}>{t(`instrument_list.${c.key}`)}</th>)}</tr>
          </thead>
          <tbody>{rows.map((r) => (
            <tr key={r.tag} className="border-b border-border last:border-b-0">
              {columns.map((c) => <td key={c.key} className={`px-2 py-1 ${c.num ? "num text-right" : ""}`}>{c.text(r)}</td>)}
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p className="max-w-3xl text-xs text-subtle">{t("pid.note")}</p>
    </div>
  );
}
