import { useTranslation } from "react-i18next";
import { InputBlock, InputRow, InputTable } from "@/components/InputTable";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, Quantity } from "@/opd/types";
import { StepButton } from "@/results/StepButton";
import { streamAsked, streamTraces } from "@/results/streamSteps";
import { resultName, unitSteps } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

const STREAM = ["temperature", "pressure", "molar_flow", "vapor_fraction", "molar_enthalpy", "mass_flow", "volumetric_flow"] as const;
const PUMP = ["pressure", "mass_flow", "volumetric_flow"] as const;
/** Values shown right below the inputs; the section *Results* has all of them. */
const MAIN = 5;

export type Shown = [name: string, value: Quantity, stream?: string];

/** Solved values of a unit, of a stream, or of the stream that a feed or a product stands for. */
export function solvedValues(doc: Flowsheet, results: RunResults | null, unitId?: string, streamId?: string): Shown[] {
  const own = (unitId && results?.units[unitId]) || {};
  const pumped = !streamId && doc.units.some((u) => u.id === unitId && u.type === "pump") ? doc.streams.find((s) => s.from.unit === unitId)?.id : undefined;
  const source = streamId ?? pumped;
  const state = source ? results?.streams[source] : undefined;
  return [...Object.entries(own) as [string, Quantity][],
    ...(streamId ? STREAM : PUMP).flatMap((key): Shown[] => (state?.[key] && !own[key] ? [[key, state[key]!, source]] : []))];
}

const useNames = () => {
  const { t } = useTranslation();
  return (name: string) => t([`flowsheet.specs.${name}`, `properties.${name}`], { defaultValue: resultName(t, name) });
};

export function ResultRows({ results, streamId, unitId }: { results: RunResults | null; streamId?: string; unitId?: string }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const units = useUnits();
  const nameOf = useNames();
  const values = solvedValues(doc, results, unitId, streamId);
  const state = streamId ? results?.streams[streamId] : undefined;
  const steps = unitSteps(doc, results, unitId ?? "");
  return <InputTable label={t("panel.results")}>
    {state && unitId && <InputBlock><h3 className="num font-semibold">{streamId}</h3></InputBlock>}
    {!values.length && <InputBlock><p className="text-muted">{stale ? t("results.stale") : t("equipment_window.after_run")}</p></InputBlock>}
    {values.map(([name, q, source]) => {
      const label = nameOf(name);
      return <InputRow key={name} label={label}>
        <div className="flex items-center justify-end gap-1 text-muted">
          <output className="num break-all text-end">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))} {units.unit(name)}</output>
          <StepButton label={label} results={() => [{ id: name, label, ...(source && results
            ? streamAsked(t, doc, results, streamTraces(run), source, name, q.value)
            : steps(name, q.value)) }]} />
        </div>
      </InputRow>;
    })}
    {state && doc.components.map((c) => <InputRow key={c.id} label={`x ${c.name}`}>
      <output className="num block text-end text-muted">{state.mole_fractions?.[c.id] === undefined ? "–" : formatNumber(state.mole_fractions[c.id], i18n.resolvedLanguage, 4)}</output>
    </InputRow>)}
  </InputTable>;
}

/** The first calculated values, right below the inputs; grey, since they cannot be typed. */
export function MainResults({ values }: { values: Shown[] }) {
  const { t, i18n } = useTranslation();
  const { stale } = useRun();
  const units = useUnits();
  const nameOf = useNames();
  if (!values.length && !stale) return null;
  return (
    <section aria-label={t("equipment_window.calculated")} className="rounded-md border border-border px-3 py-2 text-sm text-muted">
      <h3 className="font-semibold">{t("equipment_window.calculated")}</h3>
      {values.length === 0 ? <p className="text-xs">{t("results.stale")}</p> : (
        <dl className="grid grid-cols-[1fr_auto_auto] items-baseline gap-x-2">
          {values.slice(0, MAIN).map(([name, q]) => (
            <div key={name} className="contents">
              <dt>{nameOf(name)}</dt>
              <dd className="num text-right">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))}</dd>
              <dd className="num min-w-12 text-xs">{units.unit(name)}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
