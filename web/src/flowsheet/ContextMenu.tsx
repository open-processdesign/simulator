import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { ArrowLeft, ChevronRight, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORIES, UNITS } from "./catalog";
import { Tile } from "./Palette";

export type MenuItem = "separator" | {
  id?: string;
  label: string;
  icon: LucideIcon;
  /** Shortcut shown at the right. */
  keys?: string;
  disabled?: boolean;
  title?: string;
  "aria-description"?: string;
  danger?: boolean;
  /** Either an action, or a choice of unit types that opens in the same menu. */
  onSelect?: () => void;
  onPick?: (unitType: string) => void;
  filter?: PickFilter;
};

export interface MenuState {
  x: number;
  y: number;
  title: string;
  items: MenuItem[];
}

/** Unit types offered by "add"; `through` keeps those with an inlet and an outlet. */
export type PickFilter = "any" | "inlet" | "through";
const fits = (filter: PickFilter, u: { inlets: string[]; outlets: string[] }) =>
  filter === "any" || (u.inlets.length > 0 && (filter === "inlet" || u.outlets.length > 0));

/** Right-click menu of a unit, a stream or the empty flowsheet (T169). */
export function ContextMenu({ menu, onClose }: {
  menu: MenuState;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const root = useRef<HTMLDivElement>(null);
  const [picking, setPicking] = useState<Exclude<MenuItem, "separator"> | null>(null);
  const [at, setAt] = useState({ left: menu.x, top: menu.y });

  // Keep the whole menu inside the window, also after it changes size.
  useLayoutEffect(() => {
    const box = root.current!.getBoundingClientRect();
    setAt({
      left: Math.max(4, Math.min(menu.x, window.innerWidth - box.width - 4)),
      top: Math.max(4, Math.min(menu.y, window.innerHeight - box.height - 4)),
    });
    root.current!.querySelector<HTMLElement>("[data-first], button:enabled")?.focus();
  }, [menu, picking]);

  useEffect(() => {
    const outside = (e: Event) => { if (!root.current?.contains(e.target as Node)) onClose(); };
    document.addEventListener("pointerdown", outside, true);
    window.addEventListener("resize", onClose);
    return () => {
      document.removeEventListener("pointerdown", outside, true);
      window.removeEventListener("resize", onClose);
    };
  }, [onClose]);

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      if (picking) setPicking(null); else onClose();
      return;
    }
    const step = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
    if (!step && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const buttons = [...root.current!.querySelectorAll<HTMLElement>("button:enabled")];
    const index = buttons.indexOf(document.activeElement as HTMLElement);
    buttons[e.key === "Home" ? 0 : e.key === "End" ? buttons.length - 1 : (index + step + buttons.length) % buttons.length]?.focus();
  };

  const choose = (action?: () => void) => { onClose(); action?.(); };
  let body: ReactNode;
  if (picking) {
    const units = UNITS.filter((u) => u.available && fits(picking.filter ?? "any", u));
    body = (
      <>
        <button type="button" onClick={() => setPicking(null)}
          className="flex h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-sm font-medium hover:bg-surface-muted">
          <ArrowLeft aria-hidden className="size-4 text-muted" />{picking.label}
        </button>
        <div className="max-h-80 overflow-y-auto border-t border-border pt-1">
          {CATEGORIES.map((category) => {
            const own = units.filter((u) => u.category === category);
            return own.length > 0 && (
              <section key={category}>
                <h3 className="px-1 pt-1 text-[11px] font-medium text-muted">{t(`flowsheet.categories.${category}`)}</h3>
                <div className="grid grid-cols-3 gap-0.5">
                  {own.map((u) => <Tile key={u.type} unit={u.type} label={t(`units.${u.type}`)} onAdd={(type) => choose(() => picking.onPick!(type))} />)}
                </div>
              </section>
            );
          })}
        </div>
      </>
    );
  } else {
    body = menu.items.map((item, i) => item === "separator"
      ? <div key={i} role="separator" className="my-1 border-t border-border" />
      : (
        <button key={i} type="button" role="menuitem" disabled={item.disabled} data-command={item.id} aria-description={item["aria-description"]} title={item.disabled ? item.title : undefined}
          aria-haspopup={item.onPick ? "menu" : undefined}
          onClick={() => (item.onPick ? setPicking(item) : choose(item.onSelect))}
          className={cn("flex h-7 w-full items-center gap-2 rounded-sm px-2 text-left text-sm focus:bg-accent-soft focus:outline-none disabled:opacity-45 enabled:hover:bg-accent-soft",
            item.danger && "text-error")}>
          <item.icon aria-hidden className={cn("size-4 shrink-0", !item.danger && "text-muted")} />
          <span className="flex-1 truncate">{item.label}</span>
          {item.keys && <kbd className="num pl-4 text-[11px] text-muted">{item.keys}</kbd>}
          {item.onPick && <ChevronRight aria-hidden className="size-3.5 text-muted" />}
        </button>
      ));
  }
  return createPortal(
    // `nokey`: React Flow must not delete the unit when Delete is pressed in here.
    <div ref={root} role="menu" aria-label={menu.title} tabIndex={-1} style={at} onKeyDown={onKeyDown} onContextMenu={(e) => e.preventDefault()}
      className="nokey fixed z-50 w-64 rounded-md border border-border-strong bg-surface p-1 text-text shadow-[var(--opd-shadow)] outline-none">
      {!picking && <p className="num truncate border-b border-border px-2 pb-1 text-xs font-medium text-muted">{menu.title}</p>}
      {body}
    </div>,
    document.body,
  );
}
