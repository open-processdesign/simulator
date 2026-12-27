import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, EquipmentCost } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { CalculationSteps } from "@/results/TraceView";
import { rowLabel } from "@/results/traceValue";
import type { EconomicsInputs } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

const HOUR = 3600;
const select = "h-7 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

export function useSolved() {
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const { t } = useTranslation();
  const results = run.state === "done" && !stale ? run.results : null;
  return { document: { ...doc, results }, blocked: results ? undefined : t("analysis.hydraulics.need_run") };
}

/** Writes an answer to the economics inputs of the flowsheet. */
export function UseInEconomics({ input, label }: { input: Partial<EconomicsInputs>; label: string }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  if (readOnly || doc.assignment) return null;
  const saved = Object.entries(input).every(([k, v]) => doc.economics?.[k as keyof EconomicsInputs] === v);
  return (
    <div className="flex items-center gap-3">
      <Button type="button" size="sm" disabled={saved} onClick={() => dispatch({ type: "set_economics", input })}>{label}</Button>
      <span role="status" className="text-sm text-muted">{saved && t("analysis.costs.saved")}</span>
    </div>
  );
}

export function Grid({ headers, rows }: { headers: string[]; rows: { key: string; cells: ReactNode[] }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{headers.map((h, k) => <th key={h} className={`px-2 py-1.5 font-medium ${k < 2 ? "text-left" : "text-right"}`}>{h}</th>)}</tr>
        </thead>
        <tbody>{rows.map(({ key, cells }) => (
          <tr key={key} className="border-b border-border last:border-b-0">
            {cells.map((c, k) => <td key={k} className={`px-2 py-1 ${k < 2 ? "text-left" : "num text-right"}`}>{c}</td>)}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export function useShow() {
  const { i18n } = useTranslation();
  const units = useUnits();
  return (kind: string, value: number | undefined, digits?: number) =>
    value === undefined ? "–" : formatNumber(units.toDisplay(kind, value), i18n.resolvedLanguage, digits ?? units.digits(kind));
}

/** Utilities for every duty and power, with their yearly cost and CO₂ (T153B). */
export function Utilities() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("utilities");
  const [settings, setSettings] = useState<Record<string, number>>({ approach: 10, operating_time: 8000 * HOUR, motor_efficiency: 0.95 });
  const [prices, setPrices] = useState<Record<string, number>>({});
  const [assignments, setAssignments] = useState<Record<string, string>>({});
  const [catalogue, setCatalogue] = useState<AnalysisResult["catalogue"]>();

  const calculate = async (chosen = assignments) => {
    // A choice for a load that is no longer on the flowsheet would be refused.
    const present = Object.fromEntries(Object.entries(chosen).filter(([id]) => document.units.some((u) => id.startsWith(`${u.id}/`))));
    const result = await run(document, { ...settings, assignments: present,
      utilities: Object.fromEntries(Object.entries(prices).map(([id, price]) => [id, { price }])) });
    if (result?.catalogue) setCatalogue(result.catalogue);
    // A changed flowsheet can turn a chosen utility into a wrong one; the next calculation starts from the automatic choice.
    if (result && !result.ok) setAssignments({});
  };
  const assign = (load: string, utility: string) => {
    const { [load]: _old, ...rest } = assignments;
    const next = utility ? { ...rest, [load]: utility } : rest;
    setAssignments(next);
    void calculate(next);
  };
  const name = (id: string) => t(`analysis.utilities.names.${id}`);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void calculate()}
      inputs={<>
        <QuantityField label={t("analysis.utilities.hours")} name="number" value={settings.operating_time / HOUR}
          onCommit={(v) => v && setSettings({ ...settings, operating_time: v * HOUR })} />
        <QuantityField label={t("analysis.utilities.approach")} name="temperature_difference" value={settings.approach} onCommit={(v) => v && setSettings({ ...settings, approach: v })} />
        <QuantityField label={t("analysis.utilities.motor_efficiency")} name="fraction" value={settings.motor_efficiency} onCommit={(v) => v && setSettings({ ...settings, motor_efficiency: v })} />
        <details className="text-sm">
          <summary className="cursor-pointer text-muted">{t("analysis.utilities.prices")}</summary>
          <div className="mt-2 flex flex-col gap-2">
            {catalogue ? Object.entries(catalogue).map(([id, u]) => (
              <QuantityField key={id} label={name(id)} name="energy_price" value={prices[id] ?? u.price.value}
                onCommit={(v) => v !== null && setPrices({ ...prices, [id]: v })} />
            )) : <p className="text-xs text-subtle">{t("analysis.utilities.prices_later")}</p>}
          </div>
        </details>
        <p className="text-xs text-subtle">{t("analysis.utilities.help")}</p>
      </>}>
      {(result) => (
        <>
          <KeyFigures items={[
            { label: t("analysis.utilities.annual_cost"), kind: "money", value: result.totals!.annual_cost.value },
            { label: t("analysis.utilities.annual_co2"), kind: "emission", value: result.totals!.annual_co2.value }]} />
          <Card title={t("analysis.utilities.loads")}>
            <Grid headers={[t("analysis.utilities.load"), t("analysis.utilities.utility"), `${t("flowsheet.specs.duty")} [${units.unit("power")}]`,
              `${t("analysis.utilities.range")} [${units.unit("temperature")}]`, `${t("analysis.utilities.flow")} [${units.unit("mass_flow")}]`,
              `${t("analysis.utilities.cost")} [${units.unit("money")}]`, `CO₂ [${units.unit("emission")}]`]}
              rows={result.loads!.map((load) => ({ key: load.id, cells: [
                `${load.unit} · ${t(`flowsheet.specs.${load.result}`)}`,
                load.kind === "heating" || load.kind === "cooling" ? (
                  <select aria-label={`${t("analysis.utilities.utility")} ${load.id}`} className={select} value={assignments[load.id] ?? ""} onChange={(e) => assign(load.id, e.target.value)}>
                    <option value="">{t("analysis.utilities.automatic", { name: assignments[load.id] || !load.utility ? "" : `: ${name(load.utility)}` })}</option>
                    {Object.entries(result.catalogue!).filter(([, u]) => u.kind === load.kind).map(([id]) => <option key={id} value={id}>{name(id)}</option>)}
                  </select>
                ) : load.utility ? name(load.utility) : t(`analysis.utilities.${load.kind}`),
                show("power", load.duty.value),
                load.low_temperature ? [load.low_temperature, load.high_temperature!].map((T) => show("temperature", T.value, 0)).filter((v, k, all) => !k || v !== all[0]).join(" … ") : "–",
                show("mass_flow", load.mass_flow?.value), show("money", load.annual_cost?.value), show("emission", load.annual_co2?.value)] }))} />
            <UseInEconomics label={t("analysis.utilities.use")} input={{ annual_opex: Math.round(result.totals!.annual_cost.value) }} />
          </Card>
          <CalculationSteps traces={result.traces} label={(id) => {
            const [unit, name] = id.split("/");
            return id === "total" ? t("trace.total") : `${unit} · ${t(`flowsheet.specs.${name}`)}`;
          }} />
        </>
      )}
    </ToolLayout>
  );
}

/** Cost of every item of equipment and the capital it adds up to (T154B). */
export function EquipmentCosts() {
  const { t } = useTranslation();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("costing");
  const [settings, setSettings] = useState<Record<string, number>>(() => ({
    cepci: document.economics?.estimate_cepci ?? 397, heat_transfer_coefficient: 500, column_extra_height: 4 }));
  const [materials, setMaterials] = useState<Record<string, string>>({});
  const calculate = (chosen = materials) => run(document, { ...settings,
    materials: Object.fromEntries(Object.entries(chosen).filter(([id]) => document.units.some((u) => u.id === id))) });
  const field = (key: string, kind: string) => (
    <QuantityField label={t(`analysis.costs.${key}`)} name={kind} value={settings[key]} onCommit={(v) => v && setSettings({ ...settings, [key]: v })} />
  );
  const size = (row: EquipmentCost) => `${show("number", row.size.value)} ${row.size.unit.replace(/(\D)2$/, "$1²").replace(/(\D)3$/, "$1³")}`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void calculate()}
      inputs={<>
        {field("cepci", "number")}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.costs.cepci_help")}</p>
        {field("heat_transfer_coefficient", "htc")}
        {field("column_extra_height", "length")}
        <p className="text-xs text-subtle">{t("analysis.costs.help")}</p>
      </>}>
      {(result) => {
        const totals = result.totals!, purchase = totals.purchase_cost.value;
        return (
          <>
            <KeyFigures items={["purchase_cost", "bare_module_cost", "total_module_cost", "grassroots_cost"].map((key) => (
              { label: t(`analysis.costs.${key}`), kind: "money", value: totals[key].value }))} />
            <Card title={t("analysis.costs.table")}>
              <Grid headers={[t("flowsheet.unit"), t("analysis.costs.item"), t("analysis.costs.count"), t("analysis.costs.size"), t("analysis.costs.material"),
                `${t("analysis.costs.purchase")} [USD]`, `${t("analysis.costs.installed")} [USD]`]}
                rows={result.equipment!.map((row, k) => ({ key: String(k), cells: [row.unit, t(`analysis.costs.names.${row.equipment}`), row.items, size(row),
                  result.equipment!.findIndex((r) => r.unit === row.unit) === k ? (
                    <select aria-label={`${t("analysis.costs.material")} ${row.unit}`} className={select} value={materials[row.unit] ?? "CS"}
                      onChange={(e) => { const next = { ...materials, [row.unit]: e.target.value }; setMaterials(next); void calculate(next); }}>
                      {["CS", "SS"].map((m) => <option key={m} value={m}>{t(`analysis.costs.${m}`)}</option>)}
                    </select>
                  ) : t(`analysis.costs.${row.material}`),
                  show("money", row.purchase_cost.value), show("money", row.bare_module_cost.value)] }))} />
              {purchase > 0 && (
                <>
                  <p className="text-xs text-subtle">{t("analysis.costs.use_help")}</p>
                  <UseInEconomics label={t("analysis.costs.use")} input={{ equipment_cost_source: "quoted", currency: "USD", reference_purchase_cost: Math.round(purchase),
                    reference_cepci: result.cepci, estimate_cepci: result.cepci, installation_factor: Number((totals.total_module_cost.value / purchase).toFixed(4)) }} />
                </>
              )}
            </Card>
            <CalculationSteps traces={result.traces} label={(id) => (id === "total" ? t("trace.total") : rowLabel(t, "equipment", id))} />
          </>
        );
      }}
    </ToolLayout>
  );
}
