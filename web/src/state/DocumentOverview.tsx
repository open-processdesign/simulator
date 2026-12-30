import { useLayoutEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";

interface Row {
  id: string;
  name: string;
  method: string;
  size: string;
  status: string;
  activate: () => void;
  save: () => void;
  close: () => void;
}

export default function DocumentOverview({ rows, close }: { rows: Row[]; close: () => void }) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const root = dialog.current;
    root?.showModal();
    return () => root?.close();
  }, []);
  return <dialog className="quick-find" ref={dialog} aria-label={t("documents.overview")}
    onCancel={e => { e.preventDefault(); close(); }}>
    <div className="flex items-center justify-between border-b border-border px-4 py-3">
      <h2 className="font-semibold">{t("documents.overview")}</h2>
      <button aria-label={t("studio.close")} onClick={close}><X size={18} /></button>
    </div>
    <div className="max-h-[60dvh] overflow-auto p-3">
      {rows.map(row => <div key={row.id} className="flex items-center gap-2 border-b border-border p-2">
        <button className="flex min-w-0 flex-1 flex-col text-start hover:text-accent-strong" onClick={() => { close(); row.activate(); }}>
          <strong dir="auto" className="max-w-full truncate">{row.name}</strong>
          <span className="text-xs text-muted">{row.method} · {row.size} · {row.status}</span>
        </button>
        <button className="text-xs text-accent-strong" onClick={row.save}>{t("file.save")}</button>
        <button className="text-xs text-muted hover:text-text" aria-label={t("documents.close", { name: row.name })}
          onClick={row.close}><X size={16} aria-hidden /></button>
      </div>)}
    </div>
  </dialog>;
}
