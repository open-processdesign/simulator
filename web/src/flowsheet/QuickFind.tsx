import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { commands as workspaceCommands, executeCommand, OPEN_FIND } from "@/lib/commands";
import { matchesCommandKey } from "@/lib/shortcuts";

type FindItem = { label: string; run: () => void };

export function QuickFind({ commands, label }: { commands: FindItem[]; label?: string }) {
  const { t, i18n } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const open = () => { setQuery(""); dialog.current?.showModal(); };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (matchesCommandKey(workspaceCommands.find, e, true)) {
        e.preventDefault();
        executeCommand(workspaceCommands.find, open, undefined);
      }
    };
    window.addEventListener("keydown", key);
    window.addEventListener(OPEN_FIND, open);
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener(OPEN_FIND, open);
    };
  }, []);
  const keys = workspaceCommands.find.keys[0];
  const normalize = (s: string) => s.toLocaleLowerCase(i18n.resolvedLanguage);
  const matches = commands.filter(c => normalize(c.label).includes(normalize(query.trim())));
  const execute = (command: FindItem) => { dialog.current?.close(); command.run(); };
  return <>
    <button type="button" title={t("studio.find") + ` (${keys})`} aria-label={label ?? `${t("studio.find")} ${keys.replace("+", " ")}`} onClick={() => executeCommand(workspaceCommands.find, open, undefined)}>
      {label ? <><Search size={20} /><span>{label}</span></> : <><Search size={16} /><kbd>{keys.replace("+", " ")}</kbd></>}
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
