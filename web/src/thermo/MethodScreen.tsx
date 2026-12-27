import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { AlertTriangle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { ThermoPackage } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { SOURCES } from "./methods";
import { mixtureOf, searchMethods, stopSearch, useMethodSearch, type Fact, type MethodParameters, type MethodReason, type PairBehaviour, type PublishedCase, type Verdict } from "./methodSearch";

/** The property methods for this mixture side by side: parameters, phase behaviour, and why some are left out (T1416). The user chooses. */
export function MethodScreen({ unit = "" }: { /** The unit whose own method is chosen here. */ unit?: string }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { client, status } = useEngine();
  const { run, stale } = useRun();
  const id = `${useDocuments()?.book.active ?? ""}|${unit}`;
  const search = useMethodSearch(id);
  const texts = useTexts();
  const { name, method } = texts;
  const { judgement } = search;
  const busy = search.state === "running";
  const start = () => { if (client) void searchMethods(id, client, { ...doc, results: run.state === "done" && !stale ? run.results : null }); };
  const own = doc.thermo.package;
  const kij = (doc.thermo.binary_parameters ?? []).some((p) => p.name.toLowerCase() === "kij");

  /** Gases that the method was judged with under Henry's law. */
  const henryOf = (v: Verdict) => v.cautions.find((c) => c.code === "henry")?.components;
  const choose = (v: Verdict) => { const henry = henryOf(v); dispatch({ type: "set_package", package: v.method, ...(henry ? { henry } : {}) }); };
  const table = (rows: Verdict[], label: string) => (
    <table aria-label={label} className="block w-full text-sm md:table md:table-fixed">
      <thead className="sr-only border-b border-border text-left text-xs text-muted md:not-sr-only md:table-header-group">
        <tr className="md:table-row">
          {[["method", "md:w-[18%]"], ["parameters", "md:w-[17%]"], ["behaviour", "md:w-[23%]"], ["reasons", "md:w-[24%]"], ["evidence", ""]].map(([key, width]) => <th key={key} scope="col" className={`px-2 py-1.5 font-medium ${width}`}>{name(key)}</th>)}
        </tr>
      </thead>
      <tbody className="block md:table-row-group">
        {rows.map((v) => {
          const henry = henryOf(v);
          const used = own === v.method && (henry ?? []).every((g) => doc.thermo.henry_components?.includes(g));
          return (
            <tr key={v.method} className="flex flex-col gap-2 border-b border-border py-3 last:border-b-0 md:table-row md:py-0">
              <th scope="row" className="px-2 text-left align-top font-medium md:py-2">
                <span className="flex items-start justify-between gap-2 md:flex-col">
                  <span>{method(v.method)}{henry && <span className="block text-xs font-normal text-muted">{name("with_henry", { names: texts.names(henry) })}</span>}</span>
                  {used ? <span className="rounded-sm bg-accent-soft px-2 py-0.5 text-xs font-normal text-accent-strong">{name("in_use")}</span>
                    : !readOnly && <Button type="button" size="sm" variant="secondary" aria-label={name("use_name", { name: method(v.method) })} onClick={() => choose(v)}>{name("use")}</Button>}
                </span>
              </th>
              <Cell label={name("parameters")}><Parameters found={search.parameters.find((m) => m.method === v.method)} texts={texts} /></Cell>
              <Cell label={name("behaviour")}><Behaviour method={v.method} pairs={search.behaviour.find((m) => m.method === v.method)?.pairs} texts={texts} /></Cell>
              <Cell label={name("reasons")}>
                {v.reasons.length + v.cautions.length === 0 ? "–" : (
                  <ul className="flex flex-col gap-1">
                    {v.reasons.map((r, k) => <Reason key={`r${k}`} reason={r} texts={texts} />)}
                    {v.cautions.filter((r) => r.code !== "henry").map((r, k) => <Reason key={`c${k}`} reason={r} texts={texts} quiet />)}
                  </ul>
                )}
              </Cell>
              <Cell label={name("evidence")}><Evidence cases={search.evidence.filter((c) => c.methods.includes(v.method))} texts={texts} /></Cell>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
  const [remaining, out] = (["remains", "left_out"] as const).map((verdict) => judgement?.methods.filter((m) => m.verdict === verdict) ?? []);

  return (
    <section aria-label={name("title")} className="flex flex-col gap-4 rounded-md border border-border bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{name("title")}</h2>
        {busy ? <Button type="button" size="sm" variant="secondary" disabled={search.stopping} onClick={() => stopSearch(id)}>{name(search.stopping ? "stopping" : "stop")}</Button>
          : <Button type="button" size="sm" disabled={status.state !== "ready" || doc.components.length === 0} onClick={start}>{name(judgement ? "again" : "open")}</Button>}
      </div>
      <p className="max-w-prose text-sm text-muted">{name("intro")}</p>
      {busy && (
        <p role="status" className="flex items-center gap-2 text-sm">
          <Loader2 aria-hidden className="size-4 animate-spin text-accent-strong" />
          {search.total ? name("progress", { done: search.done, total: search.total }) : name("starting")}{search.running && ` · ${name("now", { name: method(search.running) })}`}
        </p>
      )}
      {search.error && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: search.error })}</p>}
      {search.issues.length > 0 && <IssueList issues={search.issues as Parameters<typeof IssueList>[0]["issues"]} />}
      {judgement && (
        <>
          {search.mixture !== mixtureOf(doc) && <Warning>{name("old")}</Warning>}
          {search.stopped && <Warning>{name("stopped", { done: search.done, total: search.total })}</Warning>}
          {judgement.facts.length + judgement.open.length > 0 && (
            <div className="flex flex-col gap-1.5">
              <h3 className="text-sm font-semibold">{name("known")}</h3>
              <ul className="flex flex-col gap-1 text-sm">
                {[...judgement.facts, ...judgement.open].map((f) => (
                  <li key={`${f.i}|${f.j}|${f.pressure}`}>
                    <span className="font-medium">{name("pair_at", { i: texts.component(f.i), j: texts.component(f.j), pressure: texts.show("pressure", f.pressure) })}:</span>{" "}
                    <span className={f.why_open ? "text-muted" : ""}>{texts.fact(f)}</span>
                    {f.methods.length > 0 && <span className="text-xs text-subtle"> ({name("asked", { methods: f.methods.map(method).join(", ") })})</span>}
                  </li>
                ))}
              </ul>
              <p className="text-xs text-subtle">{name("known_help")}</p>
            </div>
          )}
          {judgement.conclusion !== "remaining" ? <Warning>{name(`conclusions.${judgement.conclusion}`, { count: remaining.length })}</Warning>
            : <p className="text-sm">{name("conclusions.remaining", { count: remaining.length })}</p>}
          {judgement.unclassed.length > 0 && <Warning>{name("unclassed", { names: texts.names(judgement.unclassed) })}</Warning>}
          {kij && <p className="text-sm text-muted">{name("user_kij")}</p>}
          <p className="text-xs text-subtle">{name("evidence_help")} <a href="#/analysis" className="text-accent-strong underline">{t("analysis.validation.title")}</a></p>
          {remaining.length > 0 && <div><h3 className="mb-1 text-sm font-semibold">{name("remains")}</h3><Warning>{name("unproven")}</Warning>{table(remaining, name("remains"))}</div>}
          {out.length > 0 && (
            <details>
              <summary className="cursor-pointer text-sm font-semibold">{name("left_out", { count: out.length })}</summary>
              <div className="mt-1">{table(out, name("left_out", { count: out.length }))}</div>
            </details>
          )}
        </>
      )}
    </section>
  );
}

function Cell({ label, children }: { label: string; children: ReactNode }) {
  return (
    <td className="px-2 align-top md:py-2">
      <span aria-hidden className="mb-0.5 block text-xs text-muted md:hidden">{label}</span>
      {children}
    </td>
  );
}

function Warning({ children }: { children: ReactNode }) {
  return <p className="flex max-w-prose items-start gap-2 text-sm"><AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0 text-warn-text" /><span>{children}</span></p>;
}

type Texts = ReturnType<typeof useTexts>;

function useTexts() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { doc } = useFlowsheet();
  const name = (key: string, o: Record<string, unknown> = {}) => t(`method_search.${key}`, o);
  const component = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const show = (kind: "temperature" | "pressure", v: number) => `${formatNumber(units.toDisplay(kind, v), i18n.resolvedLanguage, units.digits(kind))} ${units.unit(kind)}`;
  const fraction = (v: number, digits = 3) => formatNumber(v, i18n.resolvedLanguage, digits);
  /** Two numbers, or one if they read the same. */
  const span = (values: [number, number], text: (v: number) => string) => (text(values[0]) === text(values[1]) ? text(values[0]) : `${text(values[0])} – ${text(values[1])}`);
  const place = (i: string, x: [number, number], T: [number, number]) => `x(${component(i)}) = ${span(x, (v) => fraction(v))}, ${span(T, (v) => show("temperature", v))}`;
  const fact = (f: Fact) => {
    if (f.why_open) return name(`why_open.${f.why_open}`);
    const words = f.split ? "split" : f.azeotrope === null ? "one_liquid" : f.split === null ? (f.azeotrope ? "azeotrope_split_open" : "no_azeotrope_split_open") : f.azeotrope ? "azeotrope" : "none";
    const where = f.x && f.temperature ? `; ${place(f.i, f.x, f.temperature)}` : "";
    const s = f.solubility;
    return `${name(`facts.${words}`)}${where}${s ? `; ${name("facts.solubility", { x: s.x.toExponential(1), name: component(s.component) })}` : ""}`;
  };
  const pair = (i: string, j: string) => `${component(i)} – ${component(j)}`;
  const language: "en" | "tr" = i18n.resolvedLanguage === "tr" ? "tr" : "en";
  return { language, name, component, show, fraction, place, fact, pair, names: (ids: string[]) => ids.map(component).join(", "), method: (m: ThermoPackage) => t(`thermo.packages.${m}.name`) };
}

/** How many pairs have parameters from where, and each pair with its source on request. */
function Parameters({ found, texts: { name, pair, show } }: { found?: MethodParameters; texts: Texts }) {
  if (!found || found.components.length > 0) return <>–</>;
  if (found.pairs.length === 0) return <>{name("no_pairs")}</>;
  const by = new Map<string, number>();
  for (const p of found.pairs) by.set(p.source, (by.get(p.source) ?? 0) + 1);
  const list = [...by].map(([source, count]) => <li key={source} className={source === "missing" ? "text-warn-text" : ""}>{name(`sources.${source}`, { count })}</li>);
  if (by.size === 1 && by.has("not_used")) return <>{name("sources.not_used")}</>;
  return (
    <>
      <ul>{list}</ul>
      <details className="mt-0.5 text-xs text-muted">
        <summary className="cursor-pointer">{name("details")}</summary>
        <ul className="mt-1 flex flex-col gap-1">
          {found.pairs.map((p) => (
            <li key={`${p.i}|${p.j}`} className="break-words">{pair(p.i, p.j)}: {name(`source_names.${p.source}`)}
              {p.reference ? ` (${p.reference})` : p.temperature ? ` (${p.temperature.map((T) => show("temperature", T)).join(" – ")})` : ""}</li>
          ))}
        </ul>
      </details>
    </>
  );
}

/** Azeotropes and second liquids of every pair that has one, or for which the search gave no answer. */
function Behaviour({ method, pairs, texts: { name, component, pair, show, fraction } }: { method: ThermoPackage; pairs?: PairBehaviour[]; texts: Texts }) {
  if (method === "IDEAL") return <>{name("ideal")}</>;
  if (!pairs?.length) return <span className="text-muted">{name("not_searched")}</span>;
  const several = new Set(pairs.map((p) => p.pressure)).size > 1;
  const lines = pairs.flatMap((p) => {
    const boiling = p.liquids.some((l) => l.boiling);
    const found = p.status !== "searched" ? [name(`found.${p.status}`)] : [
      ...p.azeotropes.map((a) => name(boiling ? "found.two_with_azeotrope" : "found.azeotrope", { i: component(p.i), x: fraction(a.x), T: show("temperature", a.temperature) })),
      ...(boiling && !p.azeotropes.length ? [name("found.two_boiling")] : []),
      ...(boiling ? [] : p.liquids.slice(0, 1).map((l) => name("found.two_at", { T: show("temperature", l.temperature) })))];
    return found.length ? [{ key: `${p.i}|${p.j}|${p.pressure}`, title: several ? name("pair_at", { i: component(p.i), j: component(p.j), pressure: show("pressure", p.pressure) }) : pair(p.i, p.j), found }] : [];
  });
  if (!lines.length) return <>{name("nothing_special")}</>;
  return <ul className="flex flex-col gap-1">{lines.map((l) => <li key={l.key}><span className="text-muted">{l.title}:</span> {l.found.join("; ")}</li>)}</ul>;
}

/** Published measurements that the Validation Center compares with this method. */
function Evidence({ cases, texts: { name, language } }: { cases: PublishedCase[]; texts: Texts }) {
  if (!cases.length) return <span className="text-muted">{name("no_evidence")}</span>;
  return (
    <ul className="flex flex-col gap-1">
      {cases.map((c) => (
        <li key={c.case}>{c.title[language]}{!c.whole && <span className="text-muted"> ({name("part_only")})</span>}
          <span className="text-xs text-subtle"> · {c.source.url ? <a href={c.source.url} target="_blank" rel="noreferrer" className="underline">{c.source.text}</a> : c.source.text}</span></li>
      ))}
    </ul>
  );
}

/** Why a method is left out, or what to look out for, with the source on hover and as a link. */
function Reason({ reason: r, texts, quiet }: { reason: MethodReason; texts: Texts; quiet?: boolean }) {
  const { name, component, names, method, pair, place, show } = texts;
  const source = SOURCES[r.source];
  const text = name(`codes.${r.code}`, {
    pair: r.i && r.j ? pair(r.i, r.j) : "", methods: (r.methods ?? []).map(method).join(", "), names: names(r.components ?? []),
    pairs: (r.pairs ?? []).map(([i, j]) => pair(i, j)).join(", "), percent: r.percent,
    missing: (r.missing ?? []).map((m) => `${component(m.component)} (${m.needs.map((n) => name(`needs.${n}`)).join(", ")})`).join("; "),
    own: r.own && r.i ? place(r.i, [r.own.x, r.own.x], [r.own.temperature, r.own.temperature]) : "",
    known: r.x && r.i && Array.isArray(r.temperature) ? place(r.i, r.x, r.temperature) : "",
    pressure: r.pressure ? show("pressure", r.pressure) : "", limit: r.limit ? show("pressure", r.limit) : "",
  });
  return (
    <li className={quiet ? "text-muted" : ""}>
      {text}
      {source && r.source !== "opd_engine" && <span className="text-xs text-subtle"> · {source.url ? <a href={source.url} target="_blank" rel="noreferrer" className="underline">{source.text}</a> : source.text}</span>}
    </li>
  );
}

