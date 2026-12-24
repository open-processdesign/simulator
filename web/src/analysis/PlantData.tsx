import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Grid, useShow, useSolved } from "./CostTools";
import { PLANT_QUANTITIES, PLANT_UNITS, type PlantDimension } from "./plantUnits";
import { parsePlantTable, type PlantTable } from "./plantTable";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";

interface Mapped { kind: "stream" | "unit"; id: string; quantity: string; component?: string; unit: string }

const HALF_HOURS = [-570, -210, 210, 270, 330, 345, 390, 570, 630];
const OFFSETS = [...Array.from({ length: 27 }, (_, k) => (k - 12) * 60), ...HALF_HOURS].sort((a, b) => a - b);
const offsetName = (m: number) => `UTC${m < 0 ? "−" : "+"}${String(Math.floor(Math.abs(m) / 60)).padStart(2, "0")}:${String(Math.abs(m) % 60).padStart(2, "0")}`;
/** Differences of temperature and pressure have their own units (no offset, no gauge). */
const spreadKind = (d: PlantDimension) => (d === "temperature" ? "temperature_difference" : d === "pressure" ? "pressure_difference" : d);
const box = "h-7 min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

/** Averages of plant tags from a file beside the results of the last run (T321). Reads only. */
export function PlantData() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked: notSolved } = useSolved();
  const { outcome, run, ready } = useCalculation("plant_data");
  const [table, setTable] = useState<PlantTable | null>(null);
  const [failed, setFailed] = useState(false);
  const [mapping, setMapping] = useState<Record<string, Mapped>>({});
  const here = -new Date().getTimezoneOffset();
  const [choice, setChoice] = useState({ offset: String(OFFSETS.includes(here) ? here : 0), order: "auto" });
  const [window, setWindow] = useState({ start: "", end: "" });
  const [hold, setHold] = useState(false);
  const [shown, setShown] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const load = async (picked: File | undefined) => {
    if (!picked) return;
    const next = parsePlantTable(await picked.text());
    setFailed(!next);
    if (next) { setTable(next); setMapping((old) => Object.fromEntries(Object.entries(old).filter(([tag]) => tag in next.tags))); }
  };
  const target = (tag: string, value: string) => {
    const rest = { ...mapping };
    delete rest[tag];
    if (!value) return setMapping(rest);
    const kind = value.startsWith("stream:") ? "stream" : "unit", id = value.slice(value.indexOf(":") + 1);
    const quantity = mapping[tag]?.kind === kind ? mapping[tag].quantity : kind === "stream" ? "temperature" : "duty";
    setMapping({ ...rest, [tag]: { ...(mapping[tag]?.kind === kind ? mapping[tag] : { unit: PLANT_UNITS[PLANT_QUANTITIES[kind][quantity]][0] }), kind, id, quantity } });
  };
  const change = (tag: string, part: Partial<Mapped>) => setMapping({ ...mapping, [tag]: { ...mapping[tag], ...part } });
  const pickQuantity = (tag: string, quantity: string) => {
    const now = mapping[tag], from = PLANT_QUANTITIES[now.kind][now.quantity], to = PLANT_QUANTITIES[now.kind][quantity];
    change(tag, { quantity, unit: from === to ? now.unit : PLANT_UNITS[to][0], component: quantity === "mole_fraction" ? document.components[0]?.id : undefined });
  };
  const blocked = notSolved ?? (!table ? t("analysis.plant_data.need_file") : !Object.keys(mapping).length ? t("analysis.plant_data.need_mapping") : undefined);
  const request = () => ({
    time: table!.time, tags: Object.fromEntries(Object.keys(mapping).map((tag) => [tag, table!.tags[tag]])),
    mapping: Object.entries(mapping).map(([tag, m]) => ({ tag, ...m })), utc_offset: Number(choice.offset), hold,
    ...(choice.order !== "auto" ? { date_order: choice.order } : {}), ...(window.start ? { start: window.start } : {}), ...(window.end ? { end: window.end } : {}),
  });
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(document, request())}
      inputs={<>
        <div className="flex items-center gap-3">
          <Button type="button" variant="secondary" size="sm" onClick={() => file.current?.click()}>{t("analysis.plant_data.open_file")}</Button>
          <input ref={file} type="file" hidden accept=".csv,.tsv,.txt,text/csv,text/plain" aria-label={t("analysis.plant_data.open_file")}
            onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
          {table && <span className="text-sm text-muted">{t("analysis.plant_data.loaded", { rows: table.time.length, tags: Object.keys(table.tags).length })}</span>}
        </div>
        {failed && <p role="alert" className="text-sm text-error">{t("analysis.plant_data.bad_table")}</p>}
        <p className="text-xs text-subtle">{t("analysis.plant_data.file_help")}</p>
        {table && <fieldset className="flex flex-col gap-3 border-t border-border pt-2">
          <legend className="text-sm font-medium">{t("analysis.plant_data.mapping")}</legend>
          {Object.keys(table.tags).map((tag) => {
            const m = mapping[tag];
            return (
              <div key={tag} className="flex flex-col gap-1.5 text-sm text-muted">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate">{tag}</span>
                  <select aria-label={t("analysis.plant_data.target", { tag })} value={m ? `${m.kind}:${m.id}` : ""} onChange={(e) => target(tag, e.target.value)} className={`${box} w-44`}>
                    <option value="">{t("analysis.plant_data.not_used")}</option>
                    {document.streams.map((s) => <option key={`s${s.id}`} value={`stream:${s.id}`}>{s.id}</option>)}
                    {document.units.filter((u) => u.type !== "feed" && u.type !== "product").map((u) => <option key={`u${u.id}`} value={`unit:${u.id}`}>{u.id}</option>)}
                  </select>
                </div>
                {m && <div className="flex gap-2">
                  <select aria-label={t("analysis.plant_data.quantity", { tag })} value={m.quantity} onChange={(e) => pickQuantity(tag, e.target.value)} className={`${box} flex-1`}>
                    {Object.keys(PLANT_QUANTITIES[m.kind]).map((q) => <option key={q} value={q}>{t(`analysis.plant_data.quantities.${q}`)}</option>)}
                  </select>
                  {m.quantity === "mole_fraction" && <select aria-label={t("analysis.plant_data.component", { tag })} value={m.component} onChange={(e) => change(tag, { component: e.target.value })} className={`${box} flex-1`}>
                    {document.components.map((c) => <option key={c.id} value={c.id}>{c.name ?? c.id}</option>)}
                  </select>}
                  <select aria-label={t("analysis.plant_data.unit", { tag })} value={m.unit} onChange={(e) => change(tag, { unit: e.target.value })} className={`${box} w-20`}>
                    {PLANT_UNITS[PLANT_QUANTITIES[m.kind][m.quantity]].map((u) => <option key={u} value={u}>{{ degC: "°C", degF: "°F", "m3/h": "m³/h", "m3/s": "m³/s", "1": "–" }[u as string] ?? u}</option>)}
                  </select>
                </div>}
              </div>
            );
          })}
        </fieldset>}
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          <Choice label={t("analysis.plant_data.offset")} value={choice.offset} onChange={(offset) => setChoice({ ...choice, offset })} options={OFFSETS.map((m) => ({ value: String(m), label: offsetName(m) }))} />
          <p className="text-xs text-subtle">{t("analysis.plant_data.offset_help")}</p>
          <Choice label={t("analysis.plant_data.date_order")} value={choice.order} onChange={(order) => setChoice({ ...choice, order })}
            options={["auto", "dmy", "mdy"].map((value) => ({ value, label: t(`analysis.plant_data.orders.${value}`) }))} />
          {(["start", "end"] as const).map((key) => (
            <label key={key} className="flex items-center justify-between gap-2 text-sm text-muted">
              {t(`analysis.plant_data.${key}`)}
              <input value={window[key]} placeholder={table ? table.time[key === "start" ? 0 : table.time.length - 1] : undefined} onChange={(e) => setWindow({ ...window, [key]: e.target.value })} className={`${box} num w-44`} />
            </label>
          ))}
          <p className="text-xs text-subtle">{t("analysis.plant_data.window_help")}</p>
          <label className="flex items-center gap-2 text-sm text-muted">
            <input type="checkbox" checked={hold} onChange={(e) => setHold(e.target.checked)} />
            {t("analysis.plant_data.hold")}
          </label>
        </fieldset>
      </>}>
      {(result) => {
        const plant = result.plant!;
        const dimension = (r: (typeof plant.tags)[number]) => PLANT_QUANTITIES[r.kind][r.quantity];
        const cell = (kind: string, v: number | null) => (v === null ? "–" : `${show(kind, v)}${units.unit(kind) === "–" ? "" : ` ${units.unit(kind)}`}`);
        const status = (r: (typeof plant.tags)[number]) => (r.steady === false ? "unsteady" : r.agrees === null ? "no_value" : r.agrees ? "agrees" : "differs");
        const names = Object.keys(plant.series);
        const tag = shown && plant.series[shown] ? shown : names[0];
        const row = plant.tags.find((r) => r.tag === tag);
        const line = tag ? plant.series[tag] : null;
        const kind = row ? dimension(row) : "number";
        const y = (v: number) => units.toDisplay(kind, v);
        const time = (iso: string) => iso.slice(0, 16).replace("T", " ");
        return (
          <>
            <Card title={t("analysis.plant_data.table")}>
              <p className="text-xs text-muted">{t("analysis.plant_data.window", { start: time(plant.start), end: time(plant.end), rows: plant.rows })}</p>
              <Grid headers={["tag", "at", "status", "mean", "model", "difference", "deviation", "drift", "readings"].map((h) => t(`analysis.plant_data.${h}`))}
                rows={plant.tags.map((r) => {
                  const d = dimension(r);
                  return { key: r.tag, cells: [r.tag, `${r.id}: ${t(`analysis.plant_data.quantities.${r.quantity}`)}${r.component ? ` (${r.component})` : ""}`, t(`analysis.plant_data.${status(r)}`),
                    cell(d, r.mean.value), cell(d, r.model.value), cell(spreadKind(d), r.difference.value), cell(spreadKind(d), r.deviation.value), cell(spreadKind(d), r.drift.value),
                    `${r.readings} (${r.bad})`] };
                })} />
              <p className="text-xs text-subtle">{t("analysis.plant_data.note")}</p>
            </Card>
            {line && row && <Card title={t("analysis.plant_data.chart", { tag })}>
              {names.length > 1 && <Choice label={t("analysis.plant_data.show")} value={tag} onChange={setShown} options={names.map((n) => ({ value: n, label: n }))} />}
              <XYChart title={t("analysis.plant_data.chart", { tag })} xLabel={t("analysis.plant_data.hours")}
                yLabel={`${t(`analysis.plant_data.quantities.${row.quantity}`)}${units.unit(kind) === "–" ? "" : ` [${units.unit(kind)}]`}`}
                lines={[
                  { id: "plant", name: t("analysis.plant_data.plant"), color: "var(--opd-series-1)", points: line.time.map((s, k) => [s / 3600, y(line.value[k])]) },
                  ...(row.model.value !== null ? [{ id: "model", name: t("analysis.plant_data.model"), color: "var(--opd-series-2)", dashed: true,
                    points: [line.time[0], line.time[line.time.length - 1]].map((s) => [s / 3600, y(row.model.value!)] as [number, number]) }] : []),
                ]} />
            </Card>}
          </>
        );
      }}
    </ToolLayout>
  );
}
