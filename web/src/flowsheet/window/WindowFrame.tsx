import { useState, type PointerEvent, type ReactNode, type Ref } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { advanceInput } from "@/components/InputTable";
import { cn } from "@/lib/utils";
import { usePhone } from "@/lib/useCompact";

const WIDTH = 540;

/**
 * Frame of every input window (T1454): title, sections and a bar at the bottom. It does not block the
 * flowsheet, is moved by its title, takes another size by its lower right corner and closes with
 * Escape. On a phone it fills the screen.
 */
export function WindowFrame({ label, title, subtitle, tabs, bar, onClose, ref, children }: {
  label: string; title: string; subtitle: ReactNode; tabs?: ReactNode; bar: ReactNode; onClose: () => void; ref?: Ref<HTMLDivElement>; children: ReactNode;
}) {
  const { t } = useTranslation();
  const phone = usePhone();
  const [at, setAt] = useState(() => ({ left: Math.max(8, (window.innerWidth - WIDTH) / 2), top: Math.max(8, window.innerHeight * 0.08) }));

  const drag = (e: PointerEvent<HTMLElement>) => {
    if ((e.target as Element).closest("button")) return;
    e.preventDefault();
    const from = { x: e.clientX - at.left, y: e.clientY - at.top };
    const move = (m: globalThis.PointerEvent) => setAt({
      left: Math.min(window.innerWidth - 80, Math.max(80 - WIDTH, m.clientX - from.x)),
      top: Math.min(window.innerHeight - 40, Math.max(0, m.clientY - from.y)),
    });
    const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
  };

  return createPortal(
    <div ref={ref} role="dialog" aria-label={label} tabIndex={-1} onKeyDown={(e) => { if (e.key === "Escape") onClose(); else advanceInput(e); }}
      // The browser writes the size that the user drags into the same style; React leaves it, as the width given here stays the same.
      style={phone ? { inset: 0 } : { ...at, width: `min(${WIDTH}px, calc(100vw - 16px))`, resize: "both" }}
      className={cn("nokey settings-window fixed z-40 flex flex-col overflow-hidden bg-surface-muted text-text outline-none",
        !phone && "max-h-[88vh] min-h-64 min-w-80 max-w-[calc(100vw-16px)] rounded-md border border-border-strong shadow-[var(--opd-shadow)]")}>
      <header onPointerDown={phone ? undefined : drag} className="flex shrink-0 cursor-move touch-none select-none items-center gap-3 bg-chrome px-3 py-2 text-chrome-text">
        <h2 className="num text-base font-semibold leading-5">{title}</h2>
        <p className="min-w-0 flex-1 truncate text-sm text-chrome-muted">{subtitle}</p>
        <button type="button" aria-label={t("settings.close")} title={t("settings.close")} onClick={onClose}
          className="rounded-sm p-1 text-chrome-muted hover:bg-chrome-raised hover:text-chrome-text"><X aria-hidden className="size-4" /></button>
      </header>
      {tabs}
      <div className="min-h-0 flex-1 overflow-y-auto p-4">{children}</div>
      <footer className={cn("flex shrink-0 items-center justify-between gap-3 border-t border-border bg-surface py-2 pl-3", phone ? "pr-3" : "pr-5")}>
        <div className="min-w-0 flex-1">{bar}</div>
        <button type="button" onClick={onClose} className="h-7 shrink-0 rounded-sm border border-border-strong bg-surface px-3 text-sm hover:bg-surface-muted">{t("settings.close")}</button>
      </footer>
    </div>,
    document.body,
  );
}

/** At most three sections of a window; the arrow keys go from one to the next. */
export function Sections<K extends string>({ of, shown, onShow }: { of: { key: K; name: string }[]; shown: K; onShow: (key: K) => void }) {
  const { t } = useTranslation();
  return (
    <div role="tablist" aria-label={t("settings.tabs")} className="flex shrink-0 border-b border-border-strong bg-surface px-2"
      onKeyDown={(e) => {
        const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        const next = (of.findIndex((s) => s.key === shown) + step + of.length) % of.length;
        onShow(of[next].key);
        (e.currentTarget.children[next] as HTMLElement).focus();
      }}>
      {of.map(({ key, name }) => (
        <button key={key} type="button" role="tab" aria-selected={key === shown} tabIndex={key === shown ? 0 : -1} onClick={() => onShow(key)}
          className={cn("-mb-px border-b-2 px-3 py-1.5 text-sm", key === shown ? "border-accent font-medium" : "border-transparent text-muted hover:text-text")}>
          {name}
        </button>
      ))}
    </div>
  );
}
