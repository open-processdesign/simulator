import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { deleteRevision, keepRevision, useRevisions, type Revision } from "@/state/revisions";
import { cn } from "@/lib/utils";
import { DifferenceTable } from "./ProcessComparison";
import { diffProcesses } from "./processDiff";
import { Card } from "./shared";

/** Earlier versions of the open process: keep, compare, restore (T316). */
export function Revisions() {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const desk = useDocuments();
  const versions = useRevisions().filter((r) => r.doc.name === doc.name);
  const [note, setNote] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [message, setMessage] = useState<{ text: string; failed?: boolean } | null>(null);
  const when = (r: Revision) => new Date(r.time).toLocaleString(i18n.resolvedLanguage, { dateStyle: "medium", timeStyle: "short" });
  const title = (r: Revision) => r.note ?? t(`analysis.revisions.reason_${r.reason}`);
  const chosen = versions.find((r) => r.id === open);
  const differences = chosen ? diffProcesses(chosen.doc, doc) : [];

  const keep = () => {
    if (keepRevision(doc, "user", note.trim() || undefined)) {
      setNote("");
      setMessage({ text: t("analysis.revisions.kept") });
    } else setMessage({ text: t("analysis.revisions.full"), failed: true });
  };
  const restore = (r: Revision) => {
    // Nothing is lost: without a copy of the present state there is no restore.
    if (!keepRevision(doc, "restore")) return setMessage({ text: t("analysis.revisions.full"), failed: true });
    dispatch({ type: "replace", doc: r.doc });
    setOpen(null);
    setMessage({ text: t("analysis.revisions.restored", { time: when(r) }) });
  };
  return (
    <div className="flex max-w-5xl flex-col gap-4">
      <form className="flex flex-wrap items-center gap-3" onSubmit={(e) => { e.preventDefault(); keep(); }}>
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={120} aria-label={t("analysis.revisions.note")} placeholder={t("analysis.revisions.note")}
          className="h-8 w-80 rounded-sm border border-border-strong bg-surface px-2 text-sm" />
        <Button type="submit">{t("analysis.revisions.keep")}</Button>
        {message && <span role={message.failed ? "alert" : "status"} className={cn("text-sm", message.failed ? "text-error" : "text-muted")}>{message.text}</span>}
      </form>
      <Card title={t("analysis.revisions.versions")}>
        {!versions.length ? <p className="text-sm text-muted">{t("analysis.revisions.none")}</p> : (
          <ul className="flex flex-col">
            {versions.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-border py-1.5 text-sm last:border-b-0">
                <span className="num w-44 shrink-0 text-muted">{when(r)}</span>
                <span className={cn("min-w-0 flex-1 truncate", r.reason === "user" ? "font-medium" : "text-muted")}>{title(r)}</span>
                <Button type="button" size="sm" variant={open === r.id ? "primary" : "secondary"} aria-expanded={open === r.id} onClick={() => setOpen(open === r.id ? null : r.id)}>{t("analysis.revisions.compare")}</Button>
                {desk && <Button type="button" size="sm" variant="secondary" onClick={() => desk.open([r.doc])}>{t("analysis.revisions.open")}</Button>}
                <Button type="button" size="sm" variant="secondary" disabled={readOnly || !!doc.assignment} onClick={() => restore(r)}>{t("analysis.revisions.restore")}</Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => deleteRevision(r.id)}>{t("analysis.revisions.delete")}</Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
      {chosen && (
        <Card title={t("analysis.revisions.differences")}>
          {differences.length ? <DifferenceTable a={chosen.doc} b={doc} names={[`${title(chosen)}, ${when(chosen)}`, t("analysis.revisions.now")]} rows={differences} />
            : <p className="text-sm">{t("analysis.revisions.same")}</p>}
        </Card>
      )}
      <p className="text-xs text-subtle">{t("analysis.revisions.help")}</p>
    </div>
  );
}
