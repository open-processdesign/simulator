import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { Palette as PaletteIcon, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";
import { SYMBOL_STYLES, setWorkspace, useWorkspace } from "@/state/workspace";
import { FAMILIES, UnitSymbol, type Family } from "./icons";

/** The colour a family has in the design tokens, as #rrggbb for the colour input. */
const tokenColor = (family: Family) =>
  getComputedStyle(document.documentElement).getPropertyValue(`--opd-eq-${family}-2`).trim().toLowerCase();

/** Colour input with a way back to the standard colour (`onChange(null)`). */
export function ColorField({ label, family, value, changed, onChange }: {
  label: string; family: Family; value?: string; changed: boolean; onChange: (color: string | null) => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex h-7 items-center gap-2 text-sm">
      <label className="flex flex-1 items-center justify-between gap-2">
        {label}
        <input type="color" value={value ?? tokenColor(family)} onChange={(e) => onChange(e.target.value)}
          className="h-6 w-10 cursor-pointer rounded-sm border border-border-strong bg-surface p-0.5" />
      </label>
      <button type="button" disabled={!changed} onClick={() => onChange(null)}
        aria-label={`${label}: ${t("symbols.reset")}`} title={t("symbols.reset")}
        className="rounded-sm p-1 text-muted enabled:hover:bg-surface-muted disabled:opacity-30">
        <RotateCcw aria-hidden className="size-3.5" />
      </button>
    </div>
  );
}

const SAMPLE = ["pump.centrifugal", "cstr.stirred", "heat_exchanger.u_tubes"];

/** Drawing style and family colours of all equipment. Kept per browser (state/workspace). */
export function SymbolMenu({ menuItem = false }: { menuItem?: boolean } = {}) {
  const { t } = useTranslation();
  const { symbolStyle, colors } = useWorkspace();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<{ left: number; top: number } | null>(null);

  useEffect(() => {
    if (!at) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      const target = e.target as Node;
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !panel.current?.contains(target) && !button.current?.contains(target)) setAt(null);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [at]);

  const toggle = () => {
    const r = button.current!.getBoundingClientRect();
    setAt(at ? null : { left: Math.max(8, Math.min(r.left, window.innerWidth - 328)), top: Math.max(8, Math.min(r.bottom + 4, window.innerHeight - 500)) });
  };

  return (
    <>
      <button ref={button} type="button" role={menuItem ? "menuitem" : undefined} tabIndex={menuItem ? -1 : undefined}
        aria-haspopup="dialog" aria-expanded={!!at} onClick={toggle}
        className={cn("flex h-7 items-center gap-1.5 whitespace-nowrap rounded-sm px-2 text-xs hover:bg-surface-muted", at && "bg-surface-muted")}>
        <PaletteIcon aria-hidden className="size-4 shrink-0 text-muted" />
        {t("symbols.menu")}
      </button>
      {/* In the body: the command bar scrolls sideways and would cut the panel off. */}
      {at && createPortal(
        <div ref={panel} role="dialog" data-symbol-popup aria-label={t("symbols.menu")} style={at}
          className="fixed z-50 flex max-h-[80vh] w-80 flex-col gap-3 overflow-y-auto rounded-md border border-border bg-surface p-3 text-text shadow-[var(--opd-shadow)]">
          <div role="radiogroup" aria-label={t("symbols.style")} className="flex flex-col gap-1">
            {SYMBOL_STYLES.map((s) => (
              <button key={s} type="button" role="radio" aria-checked={s === symbolStyle} onClick={() => setWorkspace({ symbolStyle: s })}
                className={cn("flex items-center gap-2 rounded-sm border px-2 py-1 text-left text-sm",
                  s === symbolStyle ? "border-accent bg-accent-soft" : "border-border hover:bg-bg")}>
                <span className="flex-1">{t(`symbols.styles.${s}`)}</span>
                {SAMPLE.map((type) => <UnitSymbol key={type} type={type} look={s} className="size-9" />)}
              </button>
            ))}
          </div>
          <fieldset className="m-0 border-0 border-t border-border p-0 pt-2">
            <legend className="sr-only">{t("symbols.colors")}</legend>
            {FAMILIES.map((f) => (
              <ColorField key={f} label={t(`symbols.families.${f}`)} family={f} value={colors[f]} changed={!!colors[f]}
                onChange={(color) => {
                  const { [f]: _old, ...rest } = colors;
                  setWorkspace({ colors: color ? { ...rest, [f]: color } : rest });
                }} />
            ))}
          </fieldset>
        </div>,
        document.body,
      )}
    </>
  );
}
