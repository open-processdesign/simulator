import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckMessages, useCheck } from "@/analysis/SafetyFields";
import { Button } from "@/components/ui/button";
import type { Component } from "@/opd/types";
import type { RateLaw } from "./RateLawTerms";

interface Published {
  id: string; components: Record<string, string>; stoichiometry: Record<string, number>; phase: "gas" | "liquid"; catalyst: string | null; conditions: string;
  validity: { temperature: [number, number] | null }; reaction: RateLaw; source: { publisher: string; year: number; url: string };
}

/** The law with the ids of the flowsheet in place of CAS numbers, or null when a substance of it is missing. */
export function lawFor(record: Published, components: Component[]): RateLaw | null {
  const ids: Record<string, string> = {};
  for (const c of components) if (c.cas) ids[c.cas] = c.id;
  if (Object.keys(record.components).some((cas) => !ids[cas])) return null;
  const named = (orders: Record<string, number> = {}) => Object.fromEntries(Object.entries(orders).map(([cas, n]) => [ids[cas], n]));
  const { reaction: r } = record;
  return {
    ...r, stoichiometry: named(r.stoichiometry), orders: named(r.orders),
    ...(r.reverse ? { reverse: { ...r.reverse, orders: named(r.reverse.orders) } } : {}),
    ...(r.adsorption ? { adsorption: { ...r.adsorption, terms: r.adsorption.terms.map((term) => ({ ...term, orders: named(term.orders) })) } } : {}),
  };
}

/** Rate laws of the data library whose substances are all in the flowsheet; one click puts a law into the reactor (T220). */
export default function PublishedLaws({ components, onAdd }: { components: Component[]; onAdd: (law: RateLaw, phase: Published["phase"]) => void }) {
  const { t } = useTranslation();
  const [choice, setChoice] = useState("");
  const answer = useCheck("kinetics_library", null, {});
  const records = (answer.result as { records?: Published[] } | undefined)?.records;
  if (!records) return answer.error ? <CheckMessages answer={answer} /> : <p className="text-xs text-muted">{t("flowsheet.published.loading")}</p>;
  const fitting = records.filter((r) => lawFor(r, components));
  if (!fitting.length) return <p className="text-xs text-muted">{t("flowsheet.published.none")}</p>;
  const record = fitting.find((r) => r.id === choice) ?? fitting[0];
  const range = record.validity.temperature;
  return (
    <div className="flex flex-col gap-1.5">
      <select aria-label={t("flowsheet.published.title")} value={record.id} onChange={(e) => setChoice(e.target.value)}
        className="h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
        {fitting.map((r) => <option key={r.id} value={r.id}>{lawTitle(r)}</option>)}
      </select>
      <p className="text-xs text-muted">
        {[record.catalyst, range ? t("flowsheet.published.range", { low: Math.round(range[0]), high: Math.round(range[1]) }) : t("flowsheet.published.no_range")].filter(Boolean).join(", ")}
        {". "}{record.conditions}{" "}
        <a href={record.source.url} target="_blank" rel="noreferrer" className="text-accent-strong underline">{record.source.publisher}, {record.source.year}</a>
      </p>
      <Button variant="secondary" size="sm" onClick={() => onAdd(lawFor(record, components)!, record.phase)}>{t("flowsheet.published.add")}</Button>
    </div>
  );
}

function lawTitle(r: Published): string {
  const side = (sign: number) => Object.entries(r.stoichiometry).filter(([, n]) => n * sign > 0)
    .map(([cas, n]) => (Math.abs(n) === 1 ? "" : `${Math.abs(n)} `) + r.components[cas]).join(" + ");
  return `${side(-1)} → ${side(1)} (${r.source.year})`;
}
