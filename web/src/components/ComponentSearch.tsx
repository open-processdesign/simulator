import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { fold, searchComponents, type ComponentEntry, type TurkishNames } from "@/components-db/search";
import type { Component } from "@/opd/types";
import { tableInput } from "./InputTable";

export type ComponentChoice = { id: string } | ComponentEntry;

export function useComponentNames() {
  const { i18n } = useTranslation();
  const [names, setNames] = useState<TurkishNames>({});
  useEffect(() => {
    let active = true;
    void import("@/data/turkish_names.json").then((m) => { if (active) setNames(m.default.names); }, () => {});
    return () => { active = false; };
  }, []);
  const displayName = (c: { name: string; cas?: string }) =>
    (i18n.resolvedLanguage === "tr" && c.cas ? names[c.cas]?.[0] : undefined) ?? c.name;
  return { names, displayName };
}

export function ComponentSearch({ label, components, excluded, onPick, names, displayName }: {
  label: string;
  components: Component[];
  excluded: ReadonlySet<string>;
  onPick: (choice: ComponentChoice) => void;
} & ReturnType<typeof useComponentNames>) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const choices = useMemo(() => {
    const q = fold(query.trim());
    if (!q) return [];
    const known = new Map(components.filter((c) => c.cas).map((c) => [c.cas, c]));
    const own = components.filter((c) => !c.cas && !excluded.has(c.id) && fold(c.name).includes(q));
    const database = searchComponents(q, 8 + excluded.size, names).flatMap((c) => {
      const existing = known.get(c.cas);
      return existing && excluded.has(existing.id) ? [] : [{ choice: existing ?? c, entry: c }];
    });
    return [...own.map((c) => ({ choice: c, entry: c })), ...database].slice(0, 8);
  }, [components, excluded, names, query]);
  const list = useRef<HTMLUListElement>(null);
  // The search is the last row, so its answers would open below the edge of the window.
  useEffect(() => { list.current?.scrollIntoView?.({ block: "nearest" }); }, [choices]);
  const pick = (choice: ComponentChoice) => {
    onPick(choice);
    setQuery("");
    input.current?.focus();
  };
  return <div>
    <input ref={input} type="search" autoComplete="off" aria-label={label} data-field="add_component"
      className={tableInput} value={query} onChange={(e) => setQuery(e.target.value)}
      onKeyDown={(e) => {
        if (e.key !== "Enter" || !query.trim()) return;
        e.preventDefault();
        if (choices[0]) pick(choices[0].choice);
      }} />
    {query.trim() && (choices.length ? <ul ref={list} aria-label={label} className="mt-1 divide-y divide-border border border-border">
      {choices.map(({ choice, entry }) => <li key={"id" in choice ? choice.id : choice.cas}>
        <button type="button" className="w-full px-2 py-1.5 text-start hover:bg-accent-soft" onClick={() => pick(choice)}>
          {displayName(entry)} <span className="text-xs text-muted">{entry.formula}</span>
        </button>
      </li>)}
    </ul> : <p role="status" className="mt-1 text-muted">{t("components.no_results", { query })}</p>)}
  </div>;
}
