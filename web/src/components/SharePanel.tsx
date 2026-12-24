import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument } from "@/state/persistence";
import { LONG_LINK, shareUrl, type ShareMode } from "@/state/share";
import { Button } from "@/components/ui/button";

/**
 * Share by link (T133): the link holds the whole process (no server, no account). The
 * receiver opens it read-only or as an editable copy; results are not included.
 */
export function SharePanel({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const [mode, setMode] = useState<ShareMode>("view");
  const [url, setUrl] = useState("");
  const [copied, setCopied] = useState(false);
  const name = useId();

  useEffect(() => {
    let alive = true;
    setCopied(false);
    void shareUrl(doc, mode, window.location.href).then((u) => alive && setUrl(u));
    return () => { alive = false; };
  }, [doc, mode]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false); // clipboard blocked: the link stays selectable in the field
    }
  };

  return (
    <section aria-label={t("share.title")} className="absolute left-0 top-9 z-50 flex w-96 flex-col gap-3 rounded-md border border-border bg-surface p-3 text-sm shadow-[var(--opd-shadow)]">
      <h2 className="font-semibold">{t("share.title")}</h2>
      <fieldset className="flex flex-col gap-1">
        <legend className="sr-only">{t("share.mode")}</legend>
        {(["view", "copy"] as const).map((m) => (
          <label key={m} className="flex items-start gap-2">
            <input type="radio" name={name} value={m} checked={mode === m} onChange={() => setMode(m)} className="mt-1 accent-[var(--opd-accent)]" />
            <span><span className="font-medium">{t(`share.modes.${m}`)}</span> <span className="text-muted">{t(`share.modes_help.${m}`)}</span></span>
          </label>
        ))}
      </fieldset>
      <input readOnly aria-label={t("share.link")} value={url} onFocus={(e) => e.target.select()}
        className="num w-full rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs" />
      <p className="text-xs text-muted">{t("share.note", { n: url.length.toLocaleString() })}</p>
      {url.length > LONG_LINK && (
        <p className="text-xs text-warn-text">
          {t("share.long")}{" "}
          <button type="button" className="underline" onClick={() => downloadDocument(doc)}>{t("file.save")}</button>
        </p>
      )}
      <div className="flex items-center justify-end gap-2">
        {copied && <span role="status" className="text-xs text-ok">{t("share.copied")}</span>}
        <Button size="sm" variant="secondary" onClick={onClose}>{t("file.dismiss")}</Button>
        <Button size="sm" onClick={copy} disabled={!url}>{t("share.copy")}</Button>
      </div>
    </section>
  );
}
