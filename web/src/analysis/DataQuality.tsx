import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, BinaryParameterRow } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { cn } from "@/lib/utils";
import type { Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { formatNumber } from "@/lib/format";
import { OriginTable, useOriginWords } from "@/evidence/OriginTable";
import type { OriginLine, OriginsAnswer } from "@/evidence/types";
import { Grid } from "./CostTools";
import { Card, KeyFigures } from "./shared";

export interface PropertySource { property: string; kind: "user" | "data" | "estimate" | "missing"; source: string; T_min: number | null; T_max: number | null }
type PairSource = BinaryParameterRow["source"];

/** From the weakest: a pair is as good as its worst parameter. A default (NRTL α) says nothing by itself. */
const WEAKEST: PairSource[] = ["missing", "estimated", "database", "regression", "literature", "user", "default"];

export function pairSources(rows: BinaryParameterRow[]) {
  const pairs = new Map<string, { i: string; j: string; source: PairSource; reference?: string }>();
  for (const r of rows) {
    const key = [r.i, r.j].sort().join("\n"), known = pairs.get(key);
    if (!known || WEAKEST.indexOf(r.source) < WEAKEST.indexOf(known.source)) pairs.set(key, { i: r.i, j: r.j, source: r.source, reference: r.reference });
  }
  return [...pairs.values()];
}

/** Temperatures at which a component stands in the liquid and in the gas of the solved streams. */
export function temperatures(results: RunResults, id: string) {
  const out: Record<"liquid" | "gas", [number, number] | null> = { liquid: null, gas: null };
  for (const s of Object.values(results.streams)) {
    const T = s.temperature?.value, vf = s.vapor_fraction?.value;
    if (T === undefined || vf === undefined || (s.mole_fractions?.[id] ?? 0) < 1e-6) continue;
    for (const [phase, present] of [["liquid", vf < 1], ["gas", vf > 0]] as const)
      if (present) out[phase] = out[phase] ? [Math.min(out[phase][0], T), Math.max(out[phase][1], T)] : [T, T];
  }
  return out;
}

const phaseOf = (property: string) => (property.startsWith("gas_") ? "gas" : "liquid");
/** A gas dissolved in a liquid is above its critical point, where liquid data cannot exist: that is no gap in the data. */
export const isDissolvedGas = (rows: PropertySource[], liquid: [number, number] | null) => {
  const vapour = rows.find((r) => r.property === "vapor_pressure");
  return liquid !== null && vapour?.kind === "data" && vapour.T_max !== null && liquid[0] > vapour.T_max;
};

/** Where every number behind a calculation comes from: measured, entered, estimated or missing (T314). */
export function DataQuality() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const { client, status } = useEngine();
  const [running, setRunning] = useState(false);
  const [found, setFound] = useState<{ doc: Flowsheet; properties: Record<string, PropertySource[]>; pairs: BinaryParameterRow[]; errors: string[] } | null>(null);
  const [origins, setOrigins] = useState<{ results: RunResults; lines: OriginLine[] } | null>(null);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const check = async () => {
    if (!client) return;
    setRunning(true);
    const properties: Record<string, PropertySource[]> = {}, errors: string[] = [];
    let pairs: BinaryParameterRow[] = [];
    try {
      for (const c of doc.components) {
        const answer = (await client.calculate("properties", doc, { component: c.id })) as AnalysisResult & { properties?: PropertySource[] };
        if (answer.ok && answer.properties) properties[c.id] = answer.properties;
        else errors.push(c.name);
      }
      pairs = await client.binaryParameters({ components: doc.components, thermo: doc.thermo });
    } catch (error) {
      errors.push(String(error));
    }
    if (!mounted.current) return;
    setFound({ doc, properties, pairs, errors });
    setRunning(false);
  };
  const results = run.state === "done" && !stale ? run.results : null;
  // Ranges need the solution: they follow when the flowsheet is solved after the check.
  useEffect(() => {
    if (!client || !found || !results) return;
    let current = true;
    client.calculate("evidence_origins", { ...doc, results }, {})
      .then((answer) => { if (current && answer.ok) setOrigins({ results, lines: (answer as unknown as OriginsAnswer).lines }); }, () => {});
    return () => { current = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- a change of the flowsheet makes `results` null
  }, [client, found, results]);
  return (
    <div className="flex max-w-5xl flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" disabled={status.state !== "ready" || running || !doc.components.length} onClick={() => void check()}>{t("analysis.quality.run")}</Button>
        <span role="status" className="text-sm text-muted">
          {running ? t("run.running") : !doc.components.length ? t("analysis.need_components", { count: 1 }) : !found ? t("analysis.quality.idle") : !results && t("analysis.quality.need_run")}
        </span>
      </div>
      {found && <Report {...found} results={results} lines={results && origins?.results === results ? origins.lines : null} />}
    </div>
  );
}

function Report({ doc, properties, pairs, errors, results, lines }: { doc: Flowsheet; properties: Record<string, PropertySource[]>; pairs: BinaryParameterRow[]; errors: string[]; results: RunResults | null; lines: OriginLine[] | null }) {
  const { t, i18n } = useTranslation();
  const words = useOriginWords();
  const units = useUnits();
  const components = doc.components.filter((c) => properties[c.id]);
  const nameOf = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const property = (name: string) => t(`analysis.properties.names.${name}`);
  const sources = pairSources(pairs);
  const spans = Object.fromEntries(components.map((c) => [c.id, results ? temperatures(results, c.id) : { liquid: null, gas: null }]));
  const cells = components.flatMap((c) => properties[c.id].map((row) => {
    const phase = phaseOf(row.property), dissolved = phase === "liquid" && isDissolvedGas(properties[c.id], spans[c.id].liquid);
    return { c, row, dissolved, out: !!lines?.some((x) => x.kind === "property" && x.name === row.property && x.components[0] === c.id && x.beyond) };
  }));
  const measured = cells.filter((x) => x.row.kind === "data" || x.row.kind === "user").length + sources.filter((s) => !["missing", "estimated", "default"].includes(s.source)).length;
  const estimated = cells.filter((x) => x.row.kind === "estimate").length + sources.filter((s) => s.source === "estimated").length;
  const missing = cells.filter((x) => x.row.kind === "missing").length + sources.filter((s) => s.source === "missing").length;
  const T = (v: number) => formatNumber(units.toDisplay("temperature", v), i18n.resolvedLanguage, 0);
  const range = (row: PropertySource) => (row.T_min === null || row.T_max === null ? "" : `${T(row.T_min)}–${T(row.T_max)} ${units.unit("temperature")}`);
  const pairName = (s: { i: string; j: string }) => `${nameOf(s.i)}–${nameOf(s.j)}`;
  // The pairs decide a separation most, so they come first.
  const first = [
    ...sources.filter((s) => s.source === "missing").map((s) => t("analysis.quality.pair_missing", { pair: pairName(s) })),
    ...cells.filter((x) => x.row.kind === "missing").map((x) => t("analysis.quality.property_missing", { name: x.c.name, property: property(x.row.property) })),
    // What only the stream table shows comes after what decides the balances.
    ...(lines ?? []).filter((x) => x.beyond).sort((a, b) => Number(a.enters === "stream_table") - Number(b.enters === "stream_table")).map(words.outside),
    ...sources.filter((s) => s.source === "estimated").map((s) => t("analysis.quality.pair_estimated", { pair: pairName(s) }))];
  const [all, setAll] = useState(false);
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.quality.measured"), kind: "number", value: measured, digits: 0 },
        { label: t("analysis.quality.estimated"), kind: "number", value: estimated, digits: 0 },
        { label: t("analysis.quality.missing"), kind: "number", value: missing, digits: 0 },
        { label: t("analysis.quality.outside"), kind: "number", value: lines ? lines.filter((x) => x.beyond).length : null, digits: 0 }]} />
      {errors.length > 0 && <p role="alert" className="text-sm text-error">{t("analysis.quality.failed", { list: errors.join(", ") })}</p>}
      <Card title={t("analysis.quality.look_first")}>
        {first.length === 0 ? <p className="text-sm">{t("analysis.quality.nothing")}</p>
          : <ol className="flex list-decimal flex-col gap-1 pl-5 text-sm">{(all ? first : first.slice(0, 6)).map((text) => <li key={text}>{text}</li>)}</ol>}
        {first.length > 6 && <button type="button" className="self-start text-sm text-accent-strong hover:underline" onClick={() => setAll(!all)}>{all ? t("analysis.quality.less") : t("analysis.quality.more", { count: first.length - 6 })}</button>}
      </Card>
      {lines && lines.length > 0 && <Card title={t("evidence.origins.title")}><OriginTable lines={lines} /></Card>}
      {components.length > 0 && (
        <Card title={t("analysis.quality.properties")}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border text-xs text-muted">
                <tr><th scope="col" className="px-2 py-1.5 text-left font-medium">{t("analysis.properties.property")}</th>
                  {components.map((c) => <th key={c.id} scope="col" className="px-2 py-1.5 text-left font-medium">{c.name}</th>)}</tr>
              </thead>
              <tbody>{properties[components[0].id].map(({ property: name }) => (
                <tr key={name} className="border-b border-border last:border-b-0">
                  <th scope="row" className="whitespace-nowrap px-2 py-1 text-left font-normal">{property(name)}</th>
                  {components.map((c) => {
                    const cell = cells.find((x) => x.c.id === c.id && x.row.property === name);
                    if (!cell) return <td key={c.id} className="px-2 py-1">–</td>;
                    const weak = cell.row.kind === "estimate" || cell.row.kind === "missing" || cell.out;
                    return (
                      <td key={c.id} className={cn("px-2 py-1", weak && "text-accent-strong")} title={[cell.row.source, range(cell.row)].filter(Boolean).join(", ")}>
                        {t(`analysis.properties.kinds.${cell.row.kind}`)}{cell.out && cell.row.kind !== "missing" && `, ${t("analysis.quality.extrapolated")}`}
                        {cell.dissolved && <span className="text-subtle">{`, ${t("analysis.quality.dissolved")}`}</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="text-xs text-subtle">{t("analysis.quality.properties_help")}</p>
        </Card>
      )}
      <Card title={t("analysis.quality.pairs")}>
        {sources.length === 0 ? <p className="text-sm text-muted">{t("analysis.quality.no_pairs")}</p> : (
          <Grid headers={[t("thermo.pair"), t("thermo.source")]} rows={sources.map((s) => ({ key: s.i + s.j, cells: [pairName(s),
            <span key="s" className={s.source === "missing" || s.source === "estimated" ? "text-accent-strong" : ""}>{t(`thermo.sources.${s.source}`)}{s.reference ? ` (${s.reference})` : ""}</span>] }))} />
        )}
      </Card>
    </>
  );
}
