import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { useCompact } from "@/lib/useCompact";
import { RunButton } from "@/results/RunButton";
import { useCanvas } from "@/state/canvas";
import type { Step } from "@/steps";
import { FileMenu } from "./FileMenu";
import { WorkflowNav } from "./WorkflowNav";
import { useRibbonTools, type RibbonGroup, type RibbonTool } from "./ribbonTools";
import { useOutputCommands } from "./useOutputCommands";

function Tool({ tool, menu, onChoose }: { tool: RibbonTool; menu?: boolean; onChoose?: () => void }) {
  const { icon: Icon, label, title, disabled, pressed, code, onClick } = tool;
  return (
    <button type="button" role={menu ? pressed === undefined ? "menuitem" : "menuitemcheckbox" : undefined}
      tabIndex={menu ? -1 : undefined}
      aria-label={label} title={title} aria-description={tool["aria-description"]} data-command={tool.id}
      aria-checked={menu ? pressed : undefined} aria-pressed={menu ? undefined : pressed}
      aria-disabled={disabled || undefined} className="ribbon-tool"
      onClick={() => { if (!disabled) { onChoose?.(); onClick?.(); } }}>
      <Icon aria-hidden className="size-4 shrink-0" />
      <span>{menu ? label : code ?? label}
        {menu && disabled && <small aria-hidden className="block">{tool["aria-description"]}</small>}
      </span>
    </button>
  );
}

function Group({ group, folded }: { group: RibbonGroup; folded: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const [opened, setOpened] = useState<"first" | "last" | null>(null);
  const open = folded && !!opened;
  const items = () => Array.from(menu.current?.querySelectorAll<HTMLButtonElement>("[role^=menuitem]") ?? []);
  const close = (restore: boolean) => {
    setOpened(null);
    if (restore) trigger.current?.focus();
  };

  useLayoutEffect(() => {
    if (!open) return;
    const anchor = trigger.current!.getBoundingClientRect();
    const box = menu.current!;
    const left = document.dir === "rtl" ? anchor.right - box.offsetWidth : anchor.left;
    box.style.left = Math.max(4, Math.min(left, window.innerWidth - box.offsetWidth - 4)) + "px";
    box.style.top = anchor.bottom + 4 + "px";
    items().at(opened === "last" ? -1 : 0)?.focus();
  }, [open, opened]);

  useEffect(() => {
    if (!folded) setOpened(null);
    if (!open) return;
    const outside = (e: PointerEvent) => {
      if (e.target instanceof Element && !root.current?.contains(e.target) && !e.target.closest("[data-symbol-popup]")) close(false);
    };
    const resize = () => close(true);
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", resize);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", resize);
    };
  }, [folded, open]);

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      close(true);
      return;
    }
    const buttons = items();
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const move = { ArrowDown: (index + 1) % buttons.length, ArrowUp: (index - 1 + buttons.length) % buttons.length, Home: 0, End: buttons.length - 1 }[e.key];
    if (move === undefined) return;
    e.preventDefault();
    buttons[move]?.focus();
  };

  return (
    <div ref={root} className="ribbon-group" data-folded={folded}
      onBlur={(e) => {
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget) && !e.relatedTarget.closest?.("[role=dialog]")) close(false);
      }}>
      <div data-ribbon-measure role="group" aria-label={group.label} aria-hidden={folded || undefined} inert={folded} className="ribbon-inline">
        <div>{group.tools.map((item) => <Tool key={item.label} tool={item} />)}{group.symbols && <SymbolMenu />}</div>
        <span aria-hidden>{group.label}</span>
      </div>
      {folded && <button ref={trigger} type="button" aria-haspopup="menu" aria-expanded={open}
        className="ribbon-trigger" title={group.label}
        onClick={() => open ? close(true) : setOpened("first")}
        onKeyDown={(e) => {
          if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
          e.preventDefault();
          setOpened(e.key === "ArrowUp" ? "last" : "first");
        }}>
        <span>{group.label}</span><ChevronDown aria-hidden className="size-4 shrink-0" />
      </button>}
      {open && <div ref={menu} role="menu" aria-label={group.label} className="ribbon-menu" onKeyDown={onKey}>
        {group.tools.map((item) => <Tool key={item.label} tool={item} menu onChoose={() => close(true)} />)}
        {group.symbols && <SymbolMenu menuItem />}
      </div>}
    </div>
  );
}

/** Room for the button of a folded group, px. */
const FOLDED = 190;

/** The active tab owns only the groups. Run and Next Input are outside its panel. */
export function CommandBar({ step, onStepChange }: { step: Step; onStepChange: (step: Step) => void }) {
  const { t, i18n } = useTranslation();
  const compact = useCompact();
  const { focus } = useCanvas();
  const output = useOutputCommands();
  const { pages, next } = useRibbonTools(step, compact, output);
  const [normal, setNormal] = useState("home");
  const [context, setContext] = useState(false);
  const [inline, setInline] = useState(Infinity);
  const tabs = useRef<HTMLDivElement>(null);
  const band = useRef<HTMLDivElement>(null);
  const pinned = useRef<HTMLDivElement>(null);
  const lastFocus = useRef<HTMLElement>(null);
  const hasContext = pages.some(({ id }) => id === "context");
  const active = (context && hasContext ? pages.find(({ id }) => id === "context") : pages.find(({ id }) => id === normal)) ?? pages[0];
  const choose = (id: string) => {
    setContext(id === "context");
    if (id !== "context") setNormal(id);
  };

  useLayoutEffect(() => {
    if (!hasContext && context) setContext(false);
    const previous = lastFocus.current;
    if (previous && document.activeElement === document.body && (!previous.isConnected || previous.closest("[inert]"))) {
      tabs.current?.querySelector<HTMLButtonElement>('[aria-selected="true"]')?.focus({ preventScroll: true });
      lastFocus.current = null;
    }
  });

  // Pages can share a tab and its number of groups but not the groups themselves, so the elements to measure follow the names.
  const groupIds = [active.id, ...active.groups.map(({ id }) => id)].join(" ");
  useLayoutEffect(() => {
    const bar = band.current;
    if (!bar) return;
    const fixed = pinned.current!;
    const groups = [...bar.querySelectorAll<HTMLElement>("[data-ribbon-measure]")];
    const measure = () => {
      const available = bar.clientWidth - fixed.offsetWidth;
      const widths = groups.map((el) => el.offsetWidth + 1);
      // The last groups fold first. Measure the inline tools even when their group is folded.
      const fits = (count: number) => widths.reduce((sum, width, i) => sum + (i < count ? width : FOLDED), 0) <= available;
      let count = widths.length;
      while (bar.clientWidth && count && !fits(count)) count--;
      setInline(compact ? 0 : count);
    };
    const observer = new ResizeObserver(measure);
    [bar, fixed, ...groups].forEach((el) => observer.observe(el));
    measure();
    return () => observer.disconnect();
  }, [groupIds, compact, focus, i18n.resolvedLanguage]);

  const tabKeys = (e: KeyboardEvent<HTMLDivElement>) => {
    const buttons = Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]'));
    const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const forward = document.dir === "rtl" ? "ArrowLeft" : "ArrowRight";
    const backward = forward === "ArrowRight" ? "ArrowLeft" : "ArrowRight";
    const nextIndex = e.key === "Home" ? 0 : e.key === "End" ? buttons.length - 1
      : e.key === forward ? (current + 1) % buttons.length
      : e.key === backward ? (current - 1 + buttons.length) % buttons.length : -1;
    if (current < 0 || nextIndex < 0) return;
    e.preventDefault();
    const nextTab = buttons[nextIndex];
    choose(pages[nextIndex].id);
    nextTab.focus();
  };
  if (focus) return null;

  return (
    <>
      <div className="ribbon-tabs flex h-[30px] shrink-0 bg-chrome" onFocusCapture={(e) => { lastFocus.current = e.target; }}>
        <FileMenu />
        <div className="flex min-w-0 flex-1 items-stretch overflow-x-auto [scrollbar-width:none]">
          {compact && <WorkflowNav current={step} onChange={onStepChange} layout="row" />}
          <div ref={tabs} role="tablist" aria-label={t("command.label")} className="flex" onKeyDown={tabKeys}>
            {pages.map(({ id, label }) => (
              <button key={id} id={`ribbon-tab-${id}`} type="button" role="tab" aria-selected={id === active.id}
                aria-controls={id === active.id ? "ribbon-panel" : undefined} tabIndex={id === active.id ? 0 : -1}
                aria-label={label} title={label} onClick={() => choose(id)}
                className="ribbon-tab" data-context={id === "context"}>
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div ref={band} role="toolbar" aria-label={t("command.label")} className="ribbon-band"
        onFocusCapture={(e) => { lastFocus.current = e.target; }}>
        <div ref={pinned} role="group" aria-label={t("command.solve")} className="ribbon-pinned">
          <RunButton size="sm" tour="run" />
          <Tool tool={{ ...next, title: next.disabled ? next.title : t("command.next_help") }} />
        </div>
        <div id="ribbon-panel" role="tabpanel" aria-labelledby={`ribbon-tab-${active.id}`} className="ribbon-panel">
          {active.groups.map((group, index) => (
            <Group key={`${active.id}-${group.id}`} group={group} folded={compact || index >= inline} />
          ))}
        </div>
      </div>
    </>
  );
}
