import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Library, X, ChevronLeft, ChevronRight } from "lucide-react";
import type { EXAMPLES } from "@/examples";
import { UnitSymbol } from "@/flowsheet/icons";
import type { Flowsheet } from "@/opd/types";

const pageSize = 6;

export function ExampleLibrary({ open }: { open: (items: Flowsheet[]) => void }) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, search] = useState("");
  const [method, filter] = useState("");
  const [limit, setLimit] = useState<number>();
  const [examples, setExamples] = useState<typeof EXAMPLES>([]);
  const packages = [...new Set(examples.map(e => e.doc.thermo.package))].sort();
  const maxUnits = Math.max(1, ...examples.map(e => e.doc.units.length));
  const [page, go] = useState(0);
  const [selected, choose] = useState<string[]>([]);
  const matches = examples.filter(({ doc, file }) =>
    (!method || doc.thermo.package === method) && doc.units.length <= (limit ?? maxUnits) &&
    [doc.name, file, doc.description, ...doc.components.map(c => c.name)].join(" ").toLowerCase().includes(query.toLowerCase().trim()));
  const pages = Math.max(1, Math.ceil(matches.length / pageSize));
  const start = page * pageSize;
  return <>
    <button type="button" aria-label={t("library.title")} title={t("library.title")} onClick={() => {
      dialog.current?.showModal();
      if (!examples.length) void import("@/examples").then(({ EXAMPLES }) => setExamples(EXAMPLES), () => {});
    }}>
      <Library size={16} />
    </button>
    <dialog ref={dialog} className="quick-find example-library" aria-label={t("library.title")}>
      <header className="flex items-center justify-between border-b border-border p-3">
        <h2 className="font-semibold">{t("library.title")} · {matches.length}</h2>
        <button aria-label={t("studio.close")} onClick={() => dialog.current?.close()}><X size={18} /></button>
      </header>
      <div className="flex flex-wrap items-center gap-2 bg-surface-muted p-3">
        <input type="search" autoFocus placeholder={t("library.search")} aria-label={t("library.search")} value={query}
          onChange={e => { search(e.target.value); go(0); }} className="min-w-0 flex-1 rounded-md border border-border bg-surface px-2 py-1" />
        <select value={method} aria-label={t("library.method")} className="rounded-md border border-border bg-surface p-1"
          onChange={e => { filter(e.target.value); go(0); }}>
          <option value="">{t("library.method")}</option>
          {packages.map(pkg => <option key={pkg}>{pkg}</option>)}
        </select>
        <label className="flex items-center gap-2 text-xs">{t("library.limit")} {limit}
          <input type="range" min={1} max={maxUnits} value={limit ?? maxUnits} className="w-20 accent-accent"
            onChange={e => { setLimit(+e.target.value); go(0); }} />
        </label>
      </div>
      <div className="grid gap-2 overflow-y-auto p-3 sm:grid-cols-2">
        {!matches.length && <p>{t("library.empty")}</p>}
        {matches.slice(start, start + pageSize).map(({ doc, file }) => {
          const checked = selected.includes(file);
          return <label key={file} className="flex cursor-pointer flex-col gap-2 rounded-lg border border-border p-3 hover:border-accent has-checked:bg-accent-soft">
            <span className="flex items-start gap-2 font-medium">
              <input type="checkbox" checked={checked} className="mt-1 accent-accent" onChange={() =>
                choose(checked ? selected.filter(x => x !== file) : [...selected, file])} />
              {doc.name}
            </span>
            <span className="flex gap-1" aria-hidden>
              {[...new Set(doc.units.map(u => u.type))].slice(0, 7).map(type => <UnitSymbol type={type} key={type} className="size-7" />)}
            </span>
            <span className="text-xs text-muted">{doc.thermo.package} · {t("status_bar.size", { units: doc.units.length, streams: doc.streams.length })}</span>
          </label>;
        })}
      </div>
      <footer className="flex items-center gap-1 border-t border-border p-2">
        <button aria-label={t("library.previous")} disabled={!page} onClick={() => go(page - 1)}><ChevronLeft size={16} /></button>
        <span className="num text-xs">{page + 1} / {pages}</span>
        <button aria-label={t("library.next")} disabled={page + 1 >= pages} onClick={() => go(page + 1)}><ChevronRight size={16} /></button>
        <button className="ml-auto rounded-md bg-accent-strong" disabled={!selected.length} onClick={() => {
          dialog.current?.close();
          open(examples.filter(e => selected.includes(e.file)).map(e => structuredClone(e.doc)));
        }}>{t("library.open", { count: selected.length })}</button>
      </footer>
    </dialog>
  </>;
}
