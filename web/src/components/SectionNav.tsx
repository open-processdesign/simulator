import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface SectionGroup { key: string; title: string; items: { key: string; label: string; badge?: ReactNode }[] }

/** Grouped list of tools or sections beside a page; on narrow screens a row that scrolls sideways. */
export function SectionNav({ label, groups, active, onSelect }: { label: string; groups: SectionGroup[]; active: string; onSelect: (key: string) => void }) {
  return (
    <nav aria-label={label} className="flex shrink-0 gap-4 overflow-auto border-b border-border bg-surface p-3 md:w-56 md:flex-col md:border-b-0 md:border-r">
      {groups.map((g) => (
        <div key={g.key} className="flex flex-col gap-0.5">
          <h2 className="px-2 pb-1 text-xs font-medium text-subtle">{g.title}</h2>
          {g.items.map(({ key, label: name, badge }) => (
            <button key={key} type="button" aria-current={key === active ? "page" : undefined} onClick={() => onSelect(key)}
              className={cn("flex items-center justify-between gap-2 whitespace-nowrap rounded-sm px-2 py-1.5 text-left text-sm",
                key === active ? "bg-surface-muted font-medium text-text shadow-[inset_2px_0_0_var(--opd-accent)]" : "text-muted hover:bg-surface-muted hover:text-text")}>
              {name}{badge}
            </button>
          ))}
        </div>
      ))}
    </nav>
  );
}
