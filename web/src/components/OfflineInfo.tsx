import { useTranslation } from "react-i18next";
import { CloudOff, CircleCheck, MonitorDown } from "lucide-react";
import { useOffline } from "@/sw/offline";

const APPLE_TOUCH = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

/** Installing the app, and whether it works without a network (T173). Empty where neither applies. */
export function OfflineInfo({ onAction }: { onAction?: () => void }) {
  const { t } = useTranslation();
  const { ready, online, installed, install } = useOffline();
  const hint = APPLE_TOUCH && !installed;
  if (!ready && online && !install && !hint) return null;
  return (
    <div className="flex flex-col gap-2 text-xs text-muted">
      {install && (
        <button type="button" onClick={() => { onAction?.(); install(); }}
          className="flex min-h-9 items-center gap-2 rounded-md border border-border-strong px-3 text-left text-sm text-text hover:bg-surface-muted">
          <MonitorDown aria-hidden className="size-[18px] shrink-0 text-accent-strong" />{t("offline.install")}
        </button>
      )}
      {hint && <p>{t("offline.install_apple")}</p>}
      {(ready || !online) && (
        <p className="flex items-center gap-2">
          {ready ? <CircleCheck aria-hidden className="size-4 shrink-0 text-ok" /> : <CloudOff aria-hidden className="size-4 shrink-0 text-warn-text" />}
          {t(ready ? "offline.ready" : "offline.not_ready")}
        </p>
      )}
    </div>
  );
}
