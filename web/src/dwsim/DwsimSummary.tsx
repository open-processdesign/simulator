import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { DwsimResult } from "./read";

/** What came over from a DWSIM file and what did not (T1026). */
export function DwsimSummary({ file, result: { doc, notes, energyStreams }, onClose }: { file: string; result: DwsimResult; onClose: () => void }) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const count = (type: string) => doc.units.filter((u) => u.type === type).length;
  const facts = {
    components: doc.components.length, units: doc.units.length - count("feed") - count("product"),
    feeds: count("feed"), products: count("product"), method: doc.thermo.package,
  };
  return (
    <dialog ref={dialog} aria-label={t("dwsim.title")} onClose={onClose}
      className="m-auto max-h-[88dvh] w-[min(42rem,94vw)] flex-col overflow-hidden rounded-md border border-border bg-surface text-sm text-text shadow-[var(--opd-shadow)] open:flex">
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="font-semibold">{t("dwsim.title")}</h2>
        <button type="button" aria-label={t("studio.close")} onClick={() => dialog.current?.close()}><X size={18} /></button>
      </header>
      <div className="flex min-h-0 flex-col gap-3 overflow-auto p-4">
        <p>{t("dwsim.opened", { file })}</p>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-5">
          {(["components", "units", "feeds", "products", "method"] as const).map((k) => (
            <div key={k}><dt className="text-xs text-muted">{t(`dwsim.${k}`)}</dt><dd className="num font-medium">{facts[k]}</dd></div>
          ))}
        </dl>
        <section>
          <h3 className="mb-1 font-semibold">{t("dwsim.look")}</h3>
          {notes.length === 0 ? <p className="text-muted">{t("dwsim.nothing")}</p> : (
            <ul className="flex flex-col gap-1.5">
              {notes.map((n, i) => (
                <li key={i} className="border-l-2 border-warn pl-2">
                  {n.tag && <strong className="font-medium">{n.tag}: </strong>}{t(`dwsim.notes.${n.code}`, { what: n.what, to: n.to })}
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="text-muted">
          <h3 className="mb-1 font-semibold text-text">{t("dwsim.always")}</h3>
          <ul className="list-disc pl-5">
            <li>{t("dwsim.data")}</li>
            {energyStreams > 0 && <li>{t("dwsim.energy")}</li>}
            <li>{t("dwsim.drawing")}</li>
          </ul>
        </section>
      </div>
      <footer className="flex justify-end border-t border-border px-4 py-3">
        <Button type="button" size="sm" onClick={() => dialog.current?.close()}>{t("dwsim.go")}</Button>
      </footer>
    </dialog>
  );
}
