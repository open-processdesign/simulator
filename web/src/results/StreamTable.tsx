import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import type { Asked } from "./findStep";
import { useRun, type RunResults } from "@/state/RunProvider";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { StepButton } from "./StepButton";
import { propertyRows } from "./streamProperties";
import { streamAsked, streamTraces } from "./streamSteps";
import { cn } from "@/lib/utils";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";

/** Rows the user can leave out, in table order: state, mole fractions, then the properties the results have. */
export const STATE_ROWS = ["temperature", "pressure", "molar_flow", "vapor_fraction", "mole_fractions"] as const;
export const rowKeys = (results: RunResults, doc: Flowsheet) =>
  [...STATE_ROWS, ...new Set(propertyRows(results.streams, doc.components).map((r) => r.key))];

/**
 * CHEMCAD-style stream table: one column per stream, rows for state and composition.
 * Numbers are monospaced, right-aligned, with units (DESIGN_SYSTEM.md → Numbers).
 */
export function StreamTable({ results, doc, compact = false }: { results: RunResults; doc: Flowsheet; compact?: boolean }) {
  const { t, i18n } = useTranslation();
  const { selection, setSelection } = useSelection();
  const lang = i18n.resolvedLanguage;
  const ids = doc.streams.map((s) => s.id).filter((id) => results.streams[id]);
  const units = useUnits();
  const fmt = (v: number | undefined, digits: number) => (v === undefined ? "–" : formatNumber(v, lang, digits));
  const q = (name: string, v: number | undefined) => (v === undefined ? "–" : formatNumber(units.toDisplay(name, v), lang, units.digits(name)));

  const { hiddenRows } = useWorkspace();

  const { run, lastSuccess, freshness, runStatus } = useRun();
  const traces = streamTraces(lastSuccess?.results === results ? lastSuccess : run);
  const ask = (name: string, value: (id: string) => number | undefined, component?: string) => () => ids.filter((id) => value(id) !== undefined)
    .map((id) => streamAsked(t, doc, results, traces, id, name, value(id), component));
  const state = (name: "temperature" | "pressure" | "molar_flow" | "vapor_fraction") => ask(name, (id) => results.streams[id][name]?.value);

  const all: { key?: string; label: string; unit?: string; cell: (id: string) => string; ask?: () => Asked[] }[] = [
    { label: t("results.from_to"), cell: (id) => { const s = doc.streams.find((x) => x.id === id)!; return `${s.from.unit} → ${s.to.unit}`; } },
    { key: "temperature", label: t("flowsheet.specs.temperature"), unit: units.unit("temperature"), cell: (id) => q("temperature", results.streams[id].temperature?.value), ask: state("temperature") },
    { key: "pressure", label: t("flowsheet.specs.pressure"), unit: units.unit("pressure"), cell: (id) => q("pressure", results.streams[id].pressure?.value), ask: state("pressure") },
    { key: "molar_flow", label: t("flowsheet.specs.molar_flow"), unit: units.unit("molar_flow"), cell: (id) => q("molar_flow", results.streams[id].molar_flow?.value), ask: state("molar_flow") },
    { key: "vapor_fraction", label: t("flowsheet.specs.vapor_fraction"), unit: "–", cell: (id) => fmt(results.streams[id].vapor_fraction?.value, 4), ask: state("vapor_fraction") },
    ...doc.components.map((c) => ({
      key: "mole_fractions",
      label: `x ${c.name}`,
      unit: "–",
      cell: (id: string) => fmt(results.streams[id].mole_fractions?.[c.id], 4),
      ask: ask("mole_fraction", (id) => results.streams[id].mole_fractions?.[c.id], c.id),
    })),
    // The strip under the canvas stays short; the Results view has every property.
    ...(compact ? [] : propertyRows(results.streams, doc.components).map((r) => ({
      key: r.key,
      label: t(`properties.${r.key}`, { name: r.component?.name }),
      unit: r.quantity ? units.unit(r.quantity) : "–",
      cell: (id: string) => (r.quantity ? q(r.quantity, r.value(id)) : fmt(r.value(id), 4)),
      ask: ask(r.key, r.value),
    }))),
  ];
  const rows = compact ? all : all.filter((r) => !r.key || !hiddenRows.includes(r.key));

  return (
    <table aria-label={t("results.stream_table")} className={cn("w-full text-sm", compact && "text-xs")}>
      <thead className="sticky top-0 bg-surface-muted text-muted">
        <tr>
          <th scope="col" className="px-3 py-1.5 text-left font-medium">{t("flowsheet.stream")}</th>
          <th scope="col" className="px-2 py-1.5 text-left font-medium">{t("results.unit_col")}</th>
          {ids.map((id) => (
            <th key={id} scope="col" className="num px-3 py-1.5 text-right font-medium">
              <button
                type="button"
                onClick={() => { setWorkspace({ sideTab: "results" }); showOnCanvas(setSelection, { kind: "stream", id }); }}
                className={cn("rounded-sm px-1 hover:text-accent-strong", selection?.kind === "stream" && selection.id === id && "bg-accent-soft text-accent-strong")}
              >
                {id}
              </button>
              {runStatus === "partial" && freshness.streams.has(id) && (
                <span className="ml-1 text-xs text-warn-text">{t("run_identity.stale")}</span>
              )}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.label} className="border-t border-border">
            <th scope="row" aria-label={r.label} className="whitespace-nowrap px-3 py-1 text-left font-normal">
              {r.label}
              {r.ask && <StepButton label={r.label} results={r.ask} choose={t("flowsheet.stream")} first={selection?.kind === "stream" ? selection.id : undefined} />}
            </th>
            <td className="num px-2 py-1 text-muted">{r.unit ?? ""}</td>
            {ids.map((id) => (
              <td key={id} className="num whitespace-nowrap px-3 py-1 text-right">{r.cell(id)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
