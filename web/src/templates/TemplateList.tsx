import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";

type Variable = { id: string; field: string; unit: string;
  limits: { lower: number; upper: number; source: string } | null };
type Metadata = { example: string; source: string; category: string; variables: Variable[];
  validation: "unverified" | "reference_cases"; cases: string[]; evidence?: { scope: string; gaps: string[] } };

const extra = import.meta.glob("../../../examples/templates/*.opd.json", { eager: true, import: "default" }) as Record<string, Flowsheet>;
const files = import.meta.glob("../../../examples/**/*.template.json", { eager: true, import: "default" }) as Record<string, Metadata>;
const catalog = Object.values(files).map(meta => ({
  ...meta, doc: extra[`../../../examples/templates/${meta.example}`] ?? EXAMPLES.find(e => e.file === meta.example)!.doc, key: meta.example.replace(".opd.json", ""),
}));
const categories = [...new Set(catalog.map(row => row.category))].sort();

export default function TemplateList({ open }: { open: (doc: Flowsheet) => void }) {
  const { t, i18n } = useTranslation();
  const [category, setCategory] = useState("");
  const [query, setQuery] = useState("");
  const normalize = (s: string) => s.toLocaleLowerCase(i18n.language).normalize("NFD").replace(/\p{M}/gu, "");
  const name = (row: typeof catalog[number]) => t("templateLibrary.names." + row.key, { defaultValue: row.doc.name });
  const localDetail = (template: string, field: string, fallback: string | undefined) => {
    const key = `templateLibrary.detailsByTemplate.${template}.${field}`;
    return <p lang={i18n.exists(key) ? i18n.resolvedLanguage : "en"}>{t(key, { defaultValue: fallback ?? "" })}</p>;
  };
  const matches = catalog.filter(row => (!category || row.category === category)
    && normalize([name(row), row.doc.name, row.example, row.doc.thermo.package,
      ...row.doc.components.map(c => c.name)].join(" ")).includes(normalize(query.trim())));
  return <>
    <div className="my-2 grid gap-2 sm:grid-cols-2">
      <label>{t("templateLibrary.search")}
        <input type="search" value={query} onChange={e => setQuery(e.target.value)}
          className="block w-full rounded border border-border bg-surface p-2" />
      </label>
      <label>{t("templateLibrary.category")}
        <select className="block w-full rounded border border-border bg-surface p-2"
          value={category} onChange={e => setCategory(e.target.value)}>
          <option value="">{t("templateLibrary.all")}</option>
          {categories.map(k => <option key={k} value={k}>{t("templateLibrary." + k)}</option>)}
        </select>
      </label>
    </div>
    <p role="status">{matches.length ? t("templateLibrary.count", { total: matches.length }) : t("templateLibrary.empty")}</p>
    <ul className="divide-y divide-border">
      {matches.map(row => <li key={row.example} className="space-y-1 py-2 [overflow-wrap:anywhere]">
        <h3 className="font-medium text-text">{name(row)}</h3>
        <p>{t("templateLibrary." + row.category)} · {row.doc.thermo.package}</p>
        <p>{t("templateLibrary." + row.validation)}</p>
        <details>
          <summary className="cursor-pointer text-accent-strong">{t("templateLibrary.details")}</summary>
          <p>{t("templateLibrary.source")} · {row.source}</p>
          {localDetail(row.key, "description", row.doc.description)}
          {row.cases.map(path => <p key={path}>{path}</p>)}
          {row.evidence && <div className="my-1 border-l-2 border-border pl-2">
            {localDetail(row.key, "scope", row.evidence.scope)}
            {row.evidence.gaps.map((gap, index) => <div key={gap}>{localDetail(row.key, `gap${index}`, gap)}</div>)}
          </div>}
          <p>{t("templateLibrary.limits")}</p>
          {row.variables.map(v => <p key={v.id+"."+v.field}>
            {v.id} · {t("templateLibrary.fields." + v.field, { defaultValue: v.field })} · {v.limits ? <>{v.limits.lower} – {v.limits.upper} {v.unit} ({v.limits.source})</> : t("templateLibrary.saved")}
          </p>)}
        </details>
        <Button size="sm" variant="secondary" aria-label={t("templateLibrary.open") + " " + name(row)}
          onClick={() => open(structuredClone(row.doc))}>{t("templateLibrary.open")}</Button>
      </li>)}
    </ul>
  </>;
}
