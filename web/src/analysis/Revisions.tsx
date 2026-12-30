import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { commands } from "@/lib/commands";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { deleteRevision, editRevision, isPinned, keepRevision, PER_DOCUMENT, REVISION_MIB, TOTAL_REVISIONS, useRevisions, useRevisionStorage, type Revision } from "@/state/revisions";
import { cn } from "@/lib/utils";
import { DifferenceTable, SavedValues, scopeLabel } from "./ProcessComparison";
import { diffProcesses } from "./processDiff";
import { Card } from "./shared";

/** Earlier versions of the open process: keep, compare, restore (T316). */
export function Revisions() {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const desk = useDocuments();
  const document = desk?.book.active;
  const all = useRevisions();
  const readable = useRevisionStorage();
  const versions = document ? all.filter(r => r.document === document) : [];
  const legacy = all.filter(r => !r.document);
  const [note, setNote] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [show, setShow] = useState<string | null>(null);
  const [message, setMessage] = useState<{ text: string; failed?: boolean } | null>(null);
  const when = (r: Revision) => new Date(r.time).toLocaleString(i18n.resolvedLanguage, { dateStyle: "medium", timeStyle: "medium" });
  const status = (r: Revision) => t(r.run?.status === "failed" ? "documents.failed"
    : r.run?.status === "cancelled" ? "run_identity.cancelled" : "analysis.revisions.reason_run");
  const title = (r: Revision) => r.note ?? (r.run ? status(r) : t(`analysis.revisions.reason_${r.reason}`));
  const chosen = versions.find(r => r.id === open) ?? legacy.find(r => r.id === open);
  const historical = versions.find(r => r.id === show && r.results);
  const differences = chosen ? diffProcesses(chosen.doc, doc) : [];

  const storageError = () => setMessage({ text: t("run_history.storage"), failed: true });
  const keep = () => {
    if (keepRevision(doc, "user", note.trim() || undefined, document)) {
      setNote("");
      setMessage({ text: t("analysis.revisions.kept") });
    } else storageError();
  };
  const restore = (r: Revision) => {
    // Nothing is lost: without a copy of the present state there is no restore.
    if (!keepRevision(doc, "restore", undefined, document)) return storageError();
    dispatch({ type: "replace", doc: r.doc });
    setOpen(null);
    setMessage({ text: t("analysis.revisions.restored", { time: when(r) }) });
  };
  const edit = (r: Revision, change: Parameters<typeof editRevision>[1]) => {
    if (editRevision(r.id, change)) setMessage(null);
    else storageError();
  };
  const remove = (r: Revision) => {
    if (!window.confirm(t("run_history.confirm", { name: title(r) }))) return;
    if (deleteRevision(r.id)) setMessage(null);
    else storageError();
  };
  const list = (items: Revision[]) => <ul className="flex flex-col">{items.map(r => (
    <li key={r.id} className="flex flex-col gap-1 border-b border-border py-2 text-sm last:border-b-0">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="num text-muted">{when(r)}</span>
        <span className="min-w-0 break-words font-medium">{title(r)}</span>
        {r.run && <>
          {r.note && <span>{status(r)}</span>}
          <span className="text-muted">#{r.run.request} · {t("run_history.input")} {r.run.revision} · {r.run.method} · {r.run.basis} · {r.run.engineVersion} · {Math.round(r.run.durationMs)} ms</span>
          <span>{scopeLabel(r, t)}</span>
        </>}
        {!r.document && <span>{r.doc.name}</span>}
      </div>
      <div className="flex flex-wrap items-center gap-1">
        {r.results && <Button type="button" size="sm" variant="secondary" aria-expanded={show === r.id}
          onClick={() => setShow(show === r.id ? null : r.id)}>{t("run_history.show")}</Button>}
        <Button type="button" size="sm" variant="secondary" aria-expanded={open === r.id} onClick={() => setOpen(open === r.id ? null : r.id)}>{t("analysis.revisions.compare")}</Button>
        {desk && <Button type="button" size="sm" variant="secondary" onClick={() => desk.open([r.doc])}>{t("analysis.revisions.open")}</Button>}
        <Button type="button" size="sm" variant="secondary" disabled={readOnly || !!doc.assignment} onClick={() => restore(r)}>{t("analysis.revisions.restore")}</Button>
        <Button type="button" size="sm" variant={isPinned(r) ? "primary" : "secondary"} aria-pressed={isPinned(r)}
          onClick={() => edit(r, { pinned: !isPinned(r) })}>{t("run_history.pin")}</Button>
        <Button type="button" size="sm" variant="secondary" onClick={() => {
          const value = window.prompt(t("analysis.revisions.note"), r.note ?? "");
          if (value !== null) edit(r, { note: value.trim().slice(0, 120) || undefined });
        }}>{t("run_history.name")}</Button>
        <Button type="button" size="sm" variant="ghost" onClick={() => remove(r)}>{t("analysis.revisions.delete")}</Button>
      </div>
      {historical === r && <div className="my-2 min-w-0 rounded-md border border-border p-2">
        <p className="mb-2 text-warn-text">{t("run_history.historical")}</p>
        <SavedValues a={r} />
      </div>}
    </li>
  ))}</ul>;
  return (
    <div className="flex max-w-5xl flex-col gap-4">
      {!readable && !message?.failed && <p role="alert" className="text-sm text-error">{t("run_history.storage")}</p>}
      <form className="flex flex-wrap items-center gap-3" onSubmit={(e) => { e.preventDefault(); keep(); }}>
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={120} aria-label={t("analysis.revisions.note")} placeholder={t("analysis.revisions.note")}
          className="h-8 w-80 rounded-sm border border-border-strong bg-surface px-2 text-sm" />
        <Button type="submit">{t("analysis.revisions.keep")}</Button>
        <Button type="button" variant="secondary" onClick={() => commands.compareRuns.run(undefined, undefined)}>{t("run_history.compare")}</Button>
        {message && <span role={message.failed ? "alert" : "status"} className={cn("text-sm", message.failed ? "text-error" : "text-muted")}>{message.text}</span>}
      </form>
      <Card title={t("analysis.revisions.versions")}>
        {versions.length ? list(versions) : <p className="text-sm text-muted">{t("analysis.revisions.none")}</p>}
      </Card>
      {!!legacy.length && <details className="text-sm">
        <summary>{t("run_history.legacy")}</summary>
        {list(legacy)}
      </details>}
      {chosen && (
        <Card title={t("analysis.revisions.differences")}>
          {differences.length ? <DifferenceTable a={chosen.doc} b={doc} names={[`${title(chosen)}, ${when(chosen)}`, t("analysis.revisions.now")]} rows={differences} />
            : <p className="text-sm">{t("analysis.revisions.same")}</p>}
        </Card>
      )}
      <p className="text-xs text-subtle">{t("run_history.policy", { per: PER_DOCUMENT, total: TOTAL_REVISIONS, size: REVISION_MIB })}</p>
    </div>
  );
}
