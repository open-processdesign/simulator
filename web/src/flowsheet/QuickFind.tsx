import { useEffect, useState, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import { analysisTexts } from "@/i18n/analysisTexts";
import { searchEntries, type SearchEntry } from "@/lib/commandSearch";

export interface FindItem extends SearchEntry {
  label: string;
  name: string;
  shortcut?: string;
  reason?: string;
  run: () => void;
}

export function QuickFind({ items, dialog, close }: {
  items: FindItem[]; dialog: RefObject<HTMLDialogElement | null>; close: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [catalogs, setCatalogs] = useState<"loading" | "ready" | "failed">("loading");
  useEffect(() => {
    let active = true;
    void i18n.loadLanguages(["en", "tr"]).then(() => Promise.all([analysisTexts("en"), analysisTexts("tr")])).then(
      () => { if (active) setCatalogs("ready"); },
      () => { if (active) setCatalogs("failed"); },
    );
    return () => { active = false; };
  }, [i18n]);
  const indexed = items.map(item => ({
    ...item, names: [...item.names, ...["en", "tr"].map(lng => i18n.t(item.name, { lng, defaultValue: item.label }))],
  }));
  const matches = searchEntries(indexed, query) as FindItem[];
  const execute = (item: FindItem) => {
    if (item.reason) return;
    dialog.current?.close();
    close();
    item.run();
  };
  return <div onKeyDown={e => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key) ||
      (e.target instanceof HTMLInputElement && ["Home", "End"].includes(e.key))) return;
    e.preventDefault();
    const list = Array.from(e.currentTarget.querySelectorAll<HTMLElement>("input, [data-command]"));
    const at = list.indexOf(document.activeElement as HTMLElement);
    const direction = e.key === "ArrowDown" ? 1 : -1;
    list[e.key === "Home" ? 0 : e.key === "End" ? list.length - 1 : (at + direction + list.length) % list.length]?.focus();
  }}>
    <input autoFocus type="search" aria-label={t("studio.find")} placeholder={t("studio.find")} value={query}
      className="w-full border-b border-border p-3" onChange={e => setQuery(e.target.value)}
      onKeyDown={e => {
        if (e.key === "Enter" && !e.nativeEvent.isComposing && matches[0]) {
          e.preventDefault();
          execute(matches[0]);
        }
      }} />
    <div className="max-h-[50dvh] overflow-auto p-2">
      {catalogs === "failed" && <p role="status" className="p-2 text-muted">{t("workspace_cmd.search_error")}</p>}
      {!matches.length && <p role="status" className="p-3 text-muted">{t(catalogs === "loading" ? "run.opening" : "studio.none")}</p>}
      {matches.map(item => <button key={`${item.kind}:${item.id}`} data-command={item.id} type="button"
        aria-disabled={item.reason ? true : undefined} className="block w-full rounded-md px-3 py-2 text-start hover:bg-surface-muted focus:bg-accent-soft"
        onClick={() => execute(item)}>
        <span className="flex justify-between gap-2">
          <span>{item.label}</span>{item.shortcut && <kbd className="shrink-0 text-xs">{item.shortcut}</kbd>}
        </span>
        <small className="block text-muted">{item.place}{item.reason ? ` · ${item.reason}` : ""}</small>
      </button>)}
    </div>
  </div>;
}
