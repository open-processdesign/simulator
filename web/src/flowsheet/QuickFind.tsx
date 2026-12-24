import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { useTranslation } from "react-i18next";

export type Command = { label: string; run: () => void };

export function QuickFind({ commands, label }: { commands: Command[]; label?: string }) {
  const { t, i18n } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const open = () => { setQuery(""); dialog.current?.showModal(); };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        open();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const normalize = (s: string) => s.toLocaleLowerCase(i18n.resolvedLanguage);
  const matches = commands.filter(c => normalize(c.label).includes(normalize(query.trim())));
  const execute = (command: Command) => { dialog.current?.close(); command.run(); };
  return <>
    <button type="button" title={t("studio.find") + " (Ctrl+K)"} aria-label={label ?? `${t("studio.find")} Ctrl K`} onClick={open}>
      {label ? <><Search size={20} /><span>{label}</span></> : <><Search size={16} /><kbd>Ctrl K</kbd></>}
    </button>
    <dialog ref={dialog} aria-label={t("studio.find")} className="quick-find" onClick={e => {
      if (e.target === dialog.current) dialog.current.close();
    }}>
      <div onKeyDown={e => {
        if (!["ArrowDown", "ArrowUp"].includes(e.key)) return;
        e.preventDefault();
        const list = Array.from(e.currentTarget.querySelectorAll<HTMLElement>("input, [data-command]"));
        list[(list.indexOf(document.activeElement as HTMLElement) + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length]?.focus();
      }}>
        <div className="flex items-center gap-2 border-b border-border p-3">
          <Search size={18} />
          <input autoFocus type="search" aria-label={t("studio.find")} placeholder={t("studio.find")} value={query}
            className="min-w-0 flex-1 p-1" onChange={e => setQuery(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && matches.length) execute(matches[0]); }} />
          <button aria-label={t("studio.close")} onClick={() => dialog.current?.close()}><X size={18} /></button>
        </div>
        <div className="max-h-[50dvh] overflow-auto p-2">
          {!matches.length && <p className="p-3 text-muted">{t("studio.none")}</p>}
          {matches.map((item, i) => <button key={i} data-command className="block w-full rounded-md px-3 py-2 text-left hover:bg-surface-muted focus:bg-accent-soft"
            onClick={() => execute(item)}>{item.label}</button>)}
        </div>
      </div>
    </dialog>
  </>;
}
