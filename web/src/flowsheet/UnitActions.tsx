import { useLayoutEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { CopyPlus, SlidersHorizontal, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

export type Anchor = { id: string; x: number; y: number };

export function UnitActions({ label, anchor, close, inspect, duplicate, remove, readOnly }: {
  label: string;
  anchor: Anchor | null;
  close: () => void;
  inspect: () => void;
  duplicate: () => void;
  remove: () => void;
  readOnly: boolean;
}) {
  const { t } = useTranslation();
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const box = ref.current;
    if (!anchor || !box) return;
    const previous = document.activeElement;
    box.style.left = Math.max(6, Math.min(anchor.x, innerWidth - box.offsetWidth - 6)) + "px";
    box.style.top = Math.max(6, Math.min(anchor.y, innerHeight - box.offsetHeight - 6)) + "px";
    box.querySelector("button")?.focus();
    const outside = (e: Event) => {
      if (!box.contains(e.target as Node)) close();
    };
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("focusin", outside);
    window.addEventListener("resize", close);
    document.addEventListener("scroll", outside, true);
    return () => {
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("focusin", outside);
      window.removeEventListener("resize", close);
      document.removeEventListener("scroll", outside, true);
      if (box.contains(document.activeElement) && previous instanceof HTMLElement) previous.focus({ preventScroll: true });
    };
  }, [anchor, close]);

  const items = [
    { icon: SlidersHorizontal, name: t("equipmentActions.settings"), run: inspect },
    ...readOnly ? [] : [
      { icon: CopyPlus, name: t("equipmentActions.duplicate"), run: duplicate },
      { icon: Trash2, name: t("flowsheet.delete_unit"), run: remove },
    ],
  ];
  const content = <div ref={ref} role={anchor ? "menu" : "group"} aria-label={label}
    onKeyDown={e => {
      if (!anchor) return;
      e.stopPropagation();
      if (e.key === "Escape") close();
      const buttons = Array.from(e.currentTarget.querySelectorAll("button"));
      const i = buttons.indexOf(document.activeElement as HTMLButtonElement);
      if (["ArrowUp", "ArrowDown", "Home", "End"].includes(e.key)) {
        e.preventDefault();
        buttons[e.key === "Home" ? 0 : e.key === "End" ? buttons.length - 1 :
          (i + (e.key === "ArrowUp" ? -1 : 1) + buttons.length) % buttons.length].focus();
      }
    }}
    className={anchor
      ? "fixed z-[100] flex max-h-[95vh] w-56 flex-col overflow-auto rounded-lg border border-border bg-surface p-1 shadow-lg"
      : "flex w-full items-center gap-1 overflow-x-auto"}>
    <strong className="mr-auto truncate border-border px-2 py-1 text-xs text-muted" title={label}>{label}</strong>
    {items.map(({ icon: Icon, name, run }) =>
      <button key={name} type="button" role={anchor ? "menuitem" : undefined}
        aria-label={anchor ? name : name + " · " + label}
        onClick={() => { close(); run(); }}
        className="flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-2 py-1.5 text-xs hover:bg-surface-muted focus-visible:bg-surface-muted">
        <Icon size={15} aria-hidden className={run === remove ? "text-error" : "text-accent"} /><span>{name}</span>
      </button>)}
  </div>;
  return anchor ? createPortal(content, document.body) : content;
}
