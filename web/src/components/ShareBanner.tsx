import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Button } from "@/components/ui/button";

/** Shown under the top bar while a shared process is open read-only, or a link was damaged (T133). */
export function ShareBanner() {
  const { t } = useTranslation();
  const { readOnly, makeCopy, shareError, dismissShareError } = useFlowsheet();
  if (shareError) {
    return (
      <div role="alert" className="flex items-center gap-3 border-b border-error bg-surface px-4 py-1.5 text-sm text-error">
        <span className="flex-1">{t("share.error")}</span>
        <button type="button" className="underline" onClick={dismissShareError}>{t("file.dismiss")}</button>
      </div>
    );
  }
  if (!readOnly) return null;
  return (
    <div role="status" className="flex items-center gap-3 border-b border-border bg-accent-soft px-4 py-1.5 text-sm">
      <span className="flex-1">{t("share.read_only")}</span>
      <Button size="sm" variant="secondary" onClick={makeCopy}>{t("share.make_copy")}</Button>
    </div>
  );
}
