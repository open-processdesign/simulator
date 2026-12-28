import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { Button } from "@/components/ui/button";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { downloadText } from "@/results/csv";
import { Grid, UseInEconomics, useSolved } from "./CostTools";
import { parseCosts, parseIndex, parseRates, readRecords, writeRecords, type PriceFile, type PriceInput } from "./priceRows";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

const box = "h-7 min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";
const PER = ["kg", "t", "lb", "kmol", "m3"];

/** Feed and product prices with currency, date and source, and a cost index the user enters (T245, T247). */
export function PriceRecords() {
  const { t, i18n } = useTranslation();
  const { document, blocked: notSolved } = useSolved();
  const { outcome, run, ready } = useCalculation("price_records");
  const [f, setF] = useState<PriceFile>(() => ({ currency: document.economics?.currency || "USD", date: String(new Date().getFullYear()), hours: 8000, prices: {}, costs: "", rates: "", indexName: "", index: "" }));
  const [failed, setFailed] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const text = (key: string, options: Record<string, unknown> = {}) => t(`analysis.price_records.${key}`, options);
  const types = Object.fromEntries(document.units.map((u) => [u.id, u.type]));
  const boundary = document.streams.flatMap((s) => (types[s.from.unit] === "feed" ? [{ id: s.id, role: "feed" }] : types[s.to.unit] === "product" ? [{ id: s.id, role: "product" }] : []));
  const costs = parseCosts(f.costs), rates = parseRates(f.rates), index = parseIndex(f.index);
  const bad = ([["costs", costs], ["rates", rates], ["index", index]] as const).find(([, r]) => r.bad !== null);
  const blocked = notSolved ?? (bad ? text("bad_row", { row: bad[1].bad, table: text(bad[0]) }) : undefined);
  const set = (part: Partial<PriceFile>) => setF({ ...f, ...part });
  const entry = (id: string): PriceInput => f.prices[id] ?? { price: null, currency: f.currency, per: "kg", date: f.date, source: "" };
  const price = (id: string, part: Partial<PriceInput>) => set({ prices: { ...f.prices, [id]: { ...entry(id), ...part } } });
  const request = () => ({
    target: { currency: f.currency, date: f.date }, operating_hours: f.hours,
    prices: boundary.flatMap(({ id }) => { const p = f.prices[id]; return p && p.price !== null ? [{ stream: id, ...p }] : []; }),
    costs: costs.rows, rates: rates.rows, ...(index.rows.length ? { index: { name: f.indexName || text("index"), points: index.rows } } : {}),
  });
  const load = async (picked: File | undefined) => {
    if (!picked) return;
    const records = readRecords(await picked.text());
    setFailed(!records);
    if (records) setF(records);
  };
  const line = (label: string, value: string, onChange: (v: string) => void, width = "w-28") => (
    <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}<input value={value} onChange={(e) => onChange(e.target.value)} className={`${box} ${width}`} /></label>
  );
  const area = (key: "costs" | "rates" | "index", label: string, rows: number) => (
    <>
      <label className="flex flex-col gap-1 text-sm text-muted">{label}
        <textarea value={f[key]} onChange={(e) => set({ [key]: e.target.value })} rows={rows} spellCheck={false} className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
      </label>
      <NumberReadings text={f[key]} />
      <p className="text-xs text-subtle">{text(`${key}_help`)}</p>
    </>
  );
  const show = (v: number, digits = 0) => formatNumber(v, i18n.resolvedLanguage, digits);
  /** Four significant digits, for prices and factors. */
  const near = (v: number) => (v === 0 ? "0" : show(v, Math.min(8, Math.max(0, 3 - Math.floor(Math.log10(Math.abs(v)))))));
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(document, request())}
      inputs={<>
        <div className="flex gap-2">
          <Button type="button" variant="secondary" size="sm" onClick={() => file.current?.click()}>{text("open")}</Button>
          <Button type="button" variant="secondary" size="sm" onClick={() => downloadText(writeRecords(f), "price-records.json", "application/json")}>{text("save")}</Button>
          <input ref={file} type="file" hidden accept=".json,application/json" aria-label={text("open")} onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
        {failed && <p role="alert" className="text-sm text-error">{text("bad_file")}</p>}
        <p className="text-xs text-subtle">{text("records_help")}</p>
        {line(text("target_currency"), f.currency, (currency) => set({ currency }))}
        {line(text("target_date"), f.date, (date) => set({ date }))}
        <p className="text-xs text-subtle">{text("date_help")}</p>
        <QuantityField label={text("hours")} name="number" value={f.hours} onCommit={(v) => v !== null && v > 0 && set({ hours: v })} />
        <fieldset className="flex flex-col gap-3 border-t border-border pt-2">
          <legend className="text-sm font-medium">{text("prices")}</legend>
          {boundary.map(({ id, role }) => {
            const p = entry(id);
            return (
              <div key={id} className="flex flex-col gap-1.5 text-sm text-muted">
                <span>{id} · {text(role)}</span>
                <div className="grid grid-cols-[1fr_4rem_4.25rem_6rem] gap-1.5">
                  <NumberCell label={text("price", { id })} value={p.price} onCommit={(v) => price(id, { price: v })} />
                  <input aria-label={text("currency", { id })} value={p.currency} onChange={(e) => price(id, { currency: e.target.value })} className={box} />
                  <select aria-label={text("per", { id })} value={p.per} onChange={(e) => price(id, { per: e.target.value })} className={box}>
                    {PER.map((u) => <option key={u} value={u}>/{u === "m3" ? "m³" : u}</option>)}
                  </select>
                  <input aria-label={text("date", { id })} value={p.date} onChange={(e) => price(id, { date: e.target.value })} className={`${box} num`} />
                </div>
                <input aria-label={text("source", { id })} placeholder={text("source_hint")} value={p.source} onChange={(e) => price(id, { source: e.target.value })} className={box} />
              </div>
            );
          })}
        </fieldset>
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          {area("rates", text("rates"), 3)}
        </fieldset>
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          {line(text("index_name"), f.indexName, (indexName) => set({ indexName }), "w-40")}
          {area("index", text("index_rows"), 4)}
        </fieldset>
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          {area("costs", text("costs"), 3)}
        </fieldset>
      </>}>
      {(result) => {
        const r = result.price_records!, v = result.values!;
        const money = (key: string) => ({ label: `${text(key)} [${r.currency}]`, kind: "number", value: v[key].value, digits: 0 });
        const factors = (p: { exchange_rate: number; index_factor: number }) => `${near(p.exchange_rate)} × ${near(p.index_factor)}`;
        return (
          <>
            {!!r.prices.length && <>
              <KeyFigures items={[money("revenue"), money("material_cost"), money("margin")]} />
              <Card title={text("yearly", { currency: r.currency, date: r.date })}>
                <Grid headers={[text("stream"), text("role"), text("origin"), text("factors"), text("converted"), text("quantity"), text("amount")]}
                  rows={r.prices.map((p) => { const per = p.per === "m3" ? "m³" : p.per; return { key: p.stream, cells: [p.stream, text(p.role), `${near(p.amount)} ${p.currency}/${per} (${p.date})`, factors(p),
                    `${near(p.converted)} /${per}`, `${show(p.yearly_quantity)} ${per}`, show(p.yearly_amount)] }; })} />
                {v.revenue.value > 0 && <UseInEconomics label={text("use")} input={{ currency: r.currency, annual_revenue: Math.round(v.revenue.value) }} />}
              </Card>
            </>}
            {!!r.costs.length && <Card title={text("escalated", { currency: r.currency, date: r.date })}>
              <Grid headers={[text("name"), text("original"), text("factors"), text("result")]}
                rows={r.costs.map((c, k) => ({ key: `${k}`, cells: [c.name, `${show(c.amount)} ${c.currency} (${c.date})`, factors(c), show(c.converted)] }))} />
            </Card>}
            {r.index && <p className="text-xs text-muted">{text("index_used", { name: r.index })}</p>}
            <p className="text-xs text-subtle">{text("note")}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
