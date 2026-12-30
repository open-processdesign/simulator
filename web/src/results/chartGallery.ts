import type { TFunction } from "i18next";
import type { Flowsheet } from "@/opd/types";
import type { useRun } from "@/state/RunProvider";
import type { RunIdentity } from "@/state/runIdentity";
import { conversion, type UnitSet } from "@/units/units";
import { chartAnalysis, type AnalysisKind } from "./chartAnalysis";
import { nativeField, profileFields, sensitivityFields, tableFields } from "./chartData";
import type { ChartRequest, ChartRun, ChartSource, ChartValues } from "./chartSource";
import { fieldsFor, tableSelection, tableSourceKey, tableView } from "./tableSelection";

type Current = ReturnType<typeof useRun>;
type Entry = { source: ChartSource; label: string; reason?: string };

export const sourceKey = (source: ChartSource) => {
  switch (source.kind) {
    case "table": return "table/" + tableSourceKey(source.view);
    case "profile": return "profile/" + source.unitId;
    case "sensitivity": return "sensitivity";
    default: return source.kind + "/" + source.key;
  }
};

const titles = { pump: "analysis.pump.title", phase: "analysis.phase.title", envelope: "analysis.envelope.title" };

export function sourceLabel(source: ChartSource, t: TFunction) {
  switch (source.kind) {
    case "table": return t("results.sections.tables.title");
    case "profile": return t("profiles.title", { id: source.unitId });
    case "sensitivity": return t("analysis.sensitivity.title");
    case "pump": return t(titles.pump) + (source.key ? " · " + source.key : "");
    case "phase":
    case "envelope": {
      let keys: string[] = [];
      try {
        const parsed: unknown = JSON.parse(source.key);
        if (Array.isArray(parsed)) keys = parsed.filter((item): item is string => typeof item === "string");
      } catch { /* Keep the tool label. */ }
      return [t(titles[source.kind]), ...keys].join(" · ");
    }
  }
}

export function gallery(doc: Flowsheet, current: Current, t: TFunction): Entry[] {
  const view = tableView(doc, current.document);
  const entries: Entry[] = [{
    source: view ? { kind: "table", view } : { kind: "table", view: {
      source: "streams", set: "SI", ids: [], fields: [], basis: "molar", phase: "overall",
      digits: 4, filter: "", transpose: false, sort: "", descending: false,
    } },
    label: t("results.sections.tables.title"),
    reason: !view?.ids.length || !view.fields.length ? "xy_chart.source" : !current.snapshot.objects ? "table_view.stale" : undefined,
  }];
  for (const { id, type } of doc.units) {
    if (!current.snapshot.display?.profiles?.[id] && !/^(distillation_column|stage_column|rate_based_column|reactive_column|absorber|stripper|liquid_liquid_extractor|pfr|cstr|packed_bed_reactor|fluidised_bed_reactor|trickle_bed_reactor|gas_liquid_reactor)$/.test(type)) continue;
    const source = { kind: "profile", unitId: id } as const;
    entries.push({ source, label: sourceLabel(source, t), reason: !current.snapshot.objects?.profiles?.[id] ? "table_view.stale" : undefined });
  }
  const sweep = current.snapshot.full?.results.study?.sensitivity;
  entries.push({ source: { kind: "sensitivity" }, label: sourceLabel({ kind: "sensitivity" }, t),
    reason: !sweep?.rows.some(row => "outputs" in row) ? "analysis.study.need_run" : undefined });
  for (const kind of ["pump", "phase", "envelope"] as const) {
    const data = analysis(current, doc, kind);
    const source = { kind, key: data?.key ?? "" };
    entries.push({ source, label: sourceLabel(source, t), reason: data ? undefined : "analysis.idle" });
  }
  return entries;
}

const analysis = (current: Current, doc: Flowsheet, kind: AnalysisKind) =>
  chartAnalysis(current.document, kind, doc, current.snapshot.objects ? current.identity?.id : undefined);

const provenance = (identity: RunIdentity): ChartRun =>
  ({ id: identity.id, document: identity.document, date: identity.finishedAt ?? identity.startedAt });

export function resolveChart(source: ChartSource | undefined, request: ChartRequest | undefined,
  doc: Flowsheet, current: Current, t: TFunction, units: UnitSet
): { values?: ChartValues; reason?: string; missing?: string } {
  const { snapshot, lastSuccess } = current;
  const noResult = { reason: "table_view.stale" };
  if (!source) return { reason: "xy_chart.source" };
  switch (source.kind) {
    case "table": {
      const active = tableView(doc, current.document);
      const absent = source.view.ids.filter(id => !doc[source.view.source].some(object => object.id === id));
      if (absent.length) return { missing: absent.join(", ") };
      if (active && sourceKey({ kind: "table", view: active }) !== sourceKey(source)) return { missing: sourceLabel(source, t) };
      if (!lastSuccess || !snapshot.objects) return noResult;
      const selected = tableSelection(doc, snapshot.objects, lastSuccess.identity, source.view,
        fieldsFor(doc, lastSuccess.results, source.view, t));
      if (selected.sourceReason === "missing") return { missing: source.view.fields.filter(key => !selected.fields.some(f => f.key === key)).join(", ") };
      if (selected.sourceReason) return { reason: "table_view." + selected.sourceReason };
      // A scoped response can point to inherited values. It does not carry the
      // original completion date, so only publish values from this response.
      if (selected.runId !== lastSuccess.identity.id) return noResult;
      const fields = tableFields(selected, units);
      if (fields.length !== selected.fields.length) return { reason: "xy_chart.units" };
      return { values: { fields, run: provenance(lastSuccess.identity), categories: selected.records.map(record => record.id),
        context: [t("table_view." + source.view.source), ...(source.view.source === "streams"
          ? [t("table_view." + source.view.phase), t("table_view." + source.view.basis)] : [])].join(" · ") } };
    }
    case "profile": {
      if (!doc.units.some(unit => unit.id === source.unitId)) return { missing: source.unitId };
      const profile = snapshot.objects?.profiles?.[source.unitId];
      if (!profile || !lastSuccess || request && "expected" in request && request.expected && profile !== request.expected) return noResult;
      const run = lastSuccess.identity;
      if (run.scope !== "full" && !run.scope.units.includes(source.unitId)) return noResult;
      return { values: { fields: profileFields(profile, doc, t, units), run: provenance(run), context: sourceLabel(source, t) } };
    }
    case "sensitivity": {
      const sweep = snapshot.full?.results.study?.sensitivity;
      if (!sweep || request && "expected" in request && request.expected && request.expected !== sweep) return noResult;
      const fields = sensitivityFields(sweep, t, units);
      return fields.length && snapshot.full ? { values: { fields, run: provenance(snapshot.full.identity), context: sourceLabel(source, t) } }
        : { reason: "xy_chart.points" };
    }
    default: {
      const data = analysis(current, doc, source.kind);
      if (!data) return { reason: "analysis.idle" };
      if (data.key !== source.key) return { missing: sourceLabel(source, t) };
      return { values: analysisFields(data, doc, t, units) };
    }
  }
}

function analysisFields({ input, result, run, parent }: NonNullable<ReturnType<typeof chartAnalysis>>,
  doc: Flowsheet, t: TFunction, set: UnitSet): ChartValues {
  const columns = result.columns ?? {};
  const name = (id: string) => doc.components.find(c => c.id === id)?.name ?? id;
  if (input.kind === "phase") {
    const kind = input.type === "txy" ? "pressure" : "temperature";
    const unit = conversion(kind, set);
    const order = input.pair.map(name).join(" / ");
    const labels: Record<string, string> = {
      x: t("analysis.phase.fraction", { name: name(input.pair[0]) }),
      y: t("analysis.phase.vapor", { name: name(input.pair[0]) }),
      bubble: t("analysis.phase.bubble"), dew: t("analysis.phase.dew"),
    };
    return { run, fields: Object.entries(columns).map(([key, data]) => nativeField(key, labels[key] ?? data.label ?? key, data, set)),
      context: `${t("analysis.phase." + input.type)} · ${t("flowsheet.specs." + kind)} = ${unit.toDisplay(input.constant)} ${unit.unit} · ${order} · ${t("table_view.molar")}` };
  }
  if (input.kind === "envelope") {
    const context = doc.components.filter(c => input.fractions[c.id] > 0).map(c => `${c.name} = ${input.fractions[c.id]}`).join(" / ");
    return { run, fields: Object.entries(columns).map(([key, data]) =>
      nativeField(key, t("flowsheet.specs." + key, { defaultValue: data.label ?? key }), data, set)),
      context: `${context} · ${t("table_view.molar")}` };
  }
  const labels: Record<string, string> = { pump_head: "pump_curve", system_head: "system_curve" };
  return { run, fields: Object.entries(columns).map(([key, data]) =>
    nativeField(key, t("analysis.pump." + (labels[key] ?? key), { defaultValue: data.label ?? key }), data, set)),
    context: [`${t("flowsheet.stream")} ${input.stream}`, parent !== undefined ? t("table_view.run", { id: parent }) : ""].filter(Boolean).join(" · ") };
}
