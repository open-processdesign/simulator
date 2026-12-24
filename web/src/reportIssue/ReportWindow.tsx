import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ExternalLink, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { resultName } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument } from "@/state/persistence";
import { useRun } from "@/state/RunProvider";
import { OPEN_REPORT } from "./openReport";
import { inputsOf, issueLink, reportable, reportText, reportTitle, type Report } from "./issue";


/** "Report a wrong result" (T1020): prepares a GitHub issue and shows its whole text. This app sends nothing. */
export function ReportWindow() {
  const [about, setAbout] = useState<{ item?: string } | null>(null);
  useEffect(() => {
    const show = (e: Event) => setAbout({ item: (e as CustomEvent<string | undefined>).detail });
    window.addEventListener(OPEN_REPORT, show);
    return () => window.removeEventListener(OPEN_REPORT, show);
  }, []);
  return about ? <Window item={about.item} onClose={() => setAbout(null)} /> : null;
}

const box = "w-full rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text";

function Window({ item: first, onClose }: { item?: string; onClose: () => void }) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const { doc } = useFlowsheet();
  const { run } = useRun();
  const { status } = useEngine();
  const results = run.state === "done" ? run.results : null;
  const items = reportable(doc, results);
  const [id, setId] = useState(first ?? "");
  const [quantity, setQuantity] = useState("");
  const [text, setText] = useState("");
  const [expected, setExpected] = useState("");
  const [include, setInclude] = useState(false);
  const [copied, setCopied] = useState(false);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const item = items.find((i) => i.id === id);
  const value = item?.values[quantity];
  const report: Report = {
    kind: run.state === "failed" ? "error" : "wrong_result", text, expected, method: doc.thermo?.package,
    ...(item && value ? { item: { id: item.id, type: item.type, quantity, value } } : {}),
    ...(run.state === "failed" ? { error: run.error } : {}),
    engine: results?.engine_version ?? (status.state === "ready" ? status.version : undefined),
    ...(include ? { flowsheet: doc } : {}),
  };
  const title = reportTitle(report), body = reportText(report);
  const link = issueLink(title, body);
  const short = issueLink(title, reportText({ ...report, flowsheet: undefined }) + (include ? "\n(The flowsheet file is attached.)\n" : ""));
  const copy = async () => {
    try { await navigator.clipboard.writeText(body); setCopied(true); } catch { setCopied(false); }
  };
  useEffect(() => setCopied(false), [body]);
  const name = (key: string) => {
    if (!key.startsWith("mole_fraction_")) return resultName(t, key);
    const c = doc.components.find((k) => k.id === key.slice(14));
    return `x ${c?.name ?? key.slice(14)}`;
  };

  return (
    <dialog ref={dialog} aria-label={t("report_issue.title")} onClose={onClose}
      className="m-auto max-h-[88dvh] w-[min(44rem,94vw)] flex-col overflow-hidden rounded-md border border-border bg-surface text-sm text-text shadow-[var(--opd-shadow)] open:flex">
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="font-semibold">{t("report_issue.title")}</h2>
        <button type="button" aria-label={t("studio.close")} onClick={() => dialog.current?.close()}><X size={18} /></button>
      </header>
      <div className="flex min-h-0 flex-col gap-3 overflow-auto p-4">
        <p className="text-muted">{t("report_issue.intro")}</p>
        {items.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1">{t("report_issue.item")}
              <select className={box} value={item ? id : ""} onChange={(e) => { setId(e.target.value); setQuantity(""); }}>
                <option value="">{t("report_issue.none")}</option>
                {items.map((i) => <option key={i.id} value={i.id}>{i.id}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1">{t("report_issue.quantity")}
              <select className={box} value={quantity} disabled={!item} onChange={(e) => setQuantity(e.target.value)}>
                <option value="">{t("report_issue.none")}</option>
                {Object.keys(item?.values ?? {}).map((q) => <option key={q} value={q}>{name(q)}</option>)}
              </select>
            </label>
          </div>
        )}
        <label className="flex flex-col gap-1">{t("report_issue.what")}
          <textarea rows={3} className={box} value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1">{t("report_issue.expected")}
          <textarea rows={2} className={box} value={expected} onChange={(e) => setExpected(e.target.value)} />
        </label>
        <label className="flex items-start gap-2">
          <input type="checkbox" className="mt-0.5 accent-[var(--opd-accent)]" checked={include} onChange={(e) => setInclude(e.target.checked)} />
          <span>{t("report_issue.include")} <span className="text-muted">{t("report_issue.include_help")}</span></span>
        </label>
        <div>
          <h3 className="mb-1 font-semibold">{t("report_issue.preview")}</h3>
          <pre tabIndex={0} aria-label={t("report_issue.preview")} className="max-h-56 overflow-auto whitespace-pre-wrap break-words rounded-sm bg-surface-muted p-3 font-mono text-xs">{title + "\n\n" + body}</pre>
        </div>
        {!link && (include && short
          ? <p className="text-warn-text">{t("report_issue.long")} <button type="button" className="underline" onClick={() => downloadDocument(inputsOf(doc))}>{t("report_issue.save_file")}</button></p>
          : <p className="text-warn-text">{t("report_issue.too_long")}</p>)}
      </div>
      <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-border px-4 py-3">
        {copied && <span role="status" className="text-xs text-ok">{t("share.copied")}</span>}
        <Button type="button" size="sm" variant="secondary" onClick={() => void copy()}>{t("report_issue.copy")}</Button>
        {(link ?? short) && text.trim()
          ? <Button size="sm" asChild><a href={(link ?? short)!} target="_blank" rel="noreferrer"><ExternalLink aria-hidden />{t("report_issue.open")}</a></Button>
          : <Button type="button" size="sm" disabled>{t("report_issue.open")}</Button>}
      </footer>
    </dialog>
  );
}
