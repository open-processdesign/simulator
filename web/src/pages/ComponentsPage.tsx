import { useEffect, useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Pencil, Plus, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { COMPONENT_SOURCE, componentByCas, searchComponents, type TurkishNames } from "@/components-db/search";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { OwnComponentForm } from "./OwnComponentForm";
import { useUnits } from "@/units/UnitSetProvider";

/** Step 1: choose the chemical components of the process. */
export function ComponentsPage() {
  const { t, i18n } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const [query, setQuery] = useState("");
  // Fetched with this page, not with the start of the app. Until then, or if it fails, the English names work.
  const [turkish, setTurkish] = useState<TurkishNames>({});
  useEffect(() => {
    let open = true;
    import("@/data/turkish_names.json").then((m) => { if (open) setTurkish(m.default.names); }, () => {});
    return () => { open = false; };
  }, []);
  const results = useMemo(() => searchComponents(query, 12, turkish), [query, turkish]);
  const selectedCas = new Set(doc.components.map((c) => c.cas));
  /** The form for an own component: null closed, "" a new one, otherwise the id being edited. */
  const [form, setForm] = useState<string | null>(null);
  const inputId = useId();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();
  /** The Turkish name in the Turkish interface. Names and ids in the flowsheet stay English. */
  const turkishName = (cas?: string) => (lang === "tr" && cas ? turkish[cas]?.[0] : undefined);

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-6 py-8">
      <h1 className="font-display text-2xl font-medium">{t("pages.components.title")}</h1>

      <section className="flex flex-col gap-2">
        <label htmlFor={inputId} className="text-sm font-medium">
          {t("components.search_label")}
        </label>
        <div className="flex items-center gap-2 rounded-md border border-border-strong bg-surface px-3 focus-within:shadow-[var(--opd-focus)]">
          <Search aria-hidden className="size-4 text-subtle" />
          <input
            id={inputId}
            type="search"
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("components.search_placeholder")}
            className="h-9 w-full bg-transparent text-sm outline-none placeholder:text-subtle focus-visible:shadow-none [&::-webkit-search-cancel-button]:appearance-none"
          />
        </div>
        {query.trim() && (
          <ul aria-label={t("components.search_label")} className="divide-y divide-border overflow-hidden rounded-md border border-border bg-surface">
            {results.length === 0 && <li className="px-3 py-2 text-sm text-muted">{t("components.no_results", { query })}</li>}
            {results.map((c) => {
              const added = selectedCas.has(c.cas);
              const own = turkishName(c.cas);
              return (
                <li key={c.cas} className="flex items-center gap-3 px-3 py-1.5 text-sm">
                  <span className="min-w-0 flex-1">{own ? <>{own} <span lang="en" className="text-muted">{c.name}</span></> : c.name}</span>
                  <span className="num w-24 text-muted">{c.formula}</span>
                  <span className="num w-24 text-muted">{c.cas}</span>
                  {added ? (
                    <span className="w-20 text-right text-xs text-muted">{t("components.added")}</span>
                  ) : (
                    <Button
                      variant="secondary"
                      size="sm"
                      className="w-20"
                      aria-label={t("components.add", { name: own ?? c.name })}
                      onClick={() => dispatch({ type: "add_component", name: c.name, cas: c.cas, formula: c.formula })}
                    >
                      <Plus aria-hidden />
                      {t("actions.add")}
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {form === null
        ? <Button variant="secondary" size="sm" className="self-start" onClick={() => setForm("")}><Plus aria-hidden />{t("components.own.new")}</Button>
        : <OwnComponentForm key={form} component={doc.components.find((c) => c.id === form)} onClose={() => setForm(null)} />}

      <section className="flex flex-col gap-2">
        <h2 className="text-base font-semibold">{t("components.selected", { count: doc.components.length })}</h2>
        {doc.components.length === 0 ? (
          <p className="text-sm text-muted">{t("components.none_selected")}</p>
        ) : (
          <table className="w-full overflow-hidden rounded-md border border-border bg-surface text-sm">
            <thead className="bg-surface-muted text-left text-muted">
              <tr>
                <th className="px-3 py-1.5 font-medium">{t("components.name")}</th>
                <th className="px-3 py-1.5 font-medium">{t("components.formula")}</th>
                <th className="px-3 py-1.5 font-medium">{t("components.cas")}</th>
                <th className="px-3 py-1.5 text-right font-medium">{t("components.mw")} [g/mol]</th>
                <th className="px-3 py-1.5 text-right font-medium">{t("components.tb")} [{units.unit("temperature")}]</th>
                <th className="w-20" />
              </tr>
            </thead>
            <tbody>
              {doc.components.map((c) => {
                const data = c.cas ? componentByCas(c.cas) : undefined;
                const mw = (c.petroleum?.molar_mass_kg_mol ?? c.user?.molar_mass_kg_mol ?? NaN) * 1000 || data?.mw;
                const tb = c.petroleum?.mean_boiling_point_K ?? c.user?.boiling_point_K ?? data?.tb;
                const own = c.name === data?.name ? turkishName(c.cas) : undefined; // not over a name the user chose
                return (
                  <tr key={c.id} className="border-t border-border">
                    <td className="px-3 py-1.5">{own ? <>{own} <span lang="en" className="text-muted">{c.name}</span></> : c.name}</td>
                    <td className="num px-3 py-1.5">{c.formula ?? data?.formula ?? "–"}</td>
                    <td className="num px-3 py-1.5">{c.cas ?? t(c.user ? "components.user_defined" : "components.assay_cut")}</td>
                    <td className="num px-3 py-1.5 text-right">{mw !== undefined ? formatNumber(mw, lang, 2) : "–"}</td>
                    <td className="num px-3 py-1.5 text-right">{tb !== undefined ? formatNumber(units.toDisplay("temperature", tb), lang, 2) : "–"}</td>
                    <td className="whitespace-nowrap px-1 text-right">
                      {c.user && (
                        <Button variant="ghost" size="sm" aria-label={t("components.own.edit", { name: c.name })} onClick={() => setForm(c.id)}><Pencil aria-hidden /></Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={t("components.remove", { name: c.name })}
                        onClick={() => dispatch({ type: "remove_component", id: c.id })}
                      >
                        <X aria-hidden />
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        <p className="text-xs text-subtle">{t("components.source", { source: COMPONENT_SOURCE })}</p>
      </section>
    </div>
  );
}
