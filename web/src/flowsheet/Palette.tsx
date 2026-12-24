import { Fragment, useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORIES, UNITS } from "./catalog";
import { MyBlocks } from "@/subflowsheets/MyBlocks";
import { UnitSymbol, subtypesOf } from "./icons";

export const DRAG_TYPE = "application/opd-unit";

/** One tile: a unit type, or one of its equipment subtypes as `type.subtype`. */
export function Tile({ unit, label, disabled = false, onAdd }: { unit: string; label: string; disabled?: boolean; onAdd: (unitType: string) => void }) {
  return (
    <button
      type="button"
      disabled={disabled}
      draggable={!disabled}
      title={label}
      onDragStart={(e) => {
        e.dataTransfer.setData(DRAG_TYPE, unit);
        e.dataTransfer.effectAllowed = "move";
      }}
      onClick={() => onAdd(unit)}
      className="flex w-full flex-col items-center gap-0.5 rounded-sm border border-transparent px-0.5 py-1 text-center text-[11px] leading-[13px] hover:border-border-strong hover:bg-bg disabled:cursor-not-allowed disabled:opacity-50"
    >
      <UnitSymbol type={unit} scale={1.2} className="size-9 shrink-0" />
      <span className="line-clamp-2">{label}</span>
    </button>
  );
}

/** Unit palette by category (T162): searchable tiles. Drag onto the canvas, or click to add. The arrow
 * on a tile opens the equipment subtypes. */
export function Palette({ onAdd }: { onAdd: (unitType: string) => void }) {
  const { t, i18n } = useTranslation();
  const [category, setCategory] = useState("");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const lang = i18n.resolvedLanguage;
  const wanted = query.trim().toLocaleLowerCase(lang);
  const found = UNITS.filter((u) => (!category || u.category === category) && t(`units.${u.type}`).toLocaleLowerCase(lang).includes(wanted));
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="p-2 pb-1">
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
          aria-label={t("palette.search")} placeholder={t("palette.search")} title={t("flowsheet.drag_hint")}
          className="h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-xs" />
      </div>
      <select className="mx-2 mb-1 rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs"
        aria-label={t("studio.all")} value={category} onChange={e => setCategory(e.target.value)}>
        <option value="">{t("studio.all")}</option>
        {CATEGORIES.map(cat => <option key={cat} value={cat}>{t(`flowsheet.categories.${cat}`)}</option>)}
      </select>
      <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2 pt-1">
        {found.length === 0 && <p className="px-1 text-xs text-muted">{t("palette.none")}</p>}
        {CATEGORIES.map((cat) => {
          const units = found.filter((u) => u.category === cat);
          if (units.length === 0) return null;
          return (
            <details open key={cat}>
              <summary className="cursor-pointer py-1 text-xs font-medium text-muted">{t(`flowsheet.categories.${cat}`)} <span className="num float-right">{units.length}</span></summary>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(4.6rem,1fr))] gap-0.5">
                {units.map((u) => {
                  const subtypes = u.available ? subtypesOf(u.type) : [];
                  const expanded = open === u.type;
                  return (
                    <Fragment key={u.type}>
                      <div className="relative">
                        <Tile unit={u.type} label={t(`units.${u.type}`)} disabled={!u.available} onAdd={onAdd} />
                        {subtypes.length > 1 && (
                          <button type="button" aria-expanded={expanded} aria-label={t("symbols.variants_of", { unit: t(`units.${u.type}`) })}
                            title={t("symbols.variants_of", { unit: t(`units.${u.type}`) })} onClick={() => setOpen(expanded ? null : u.type)}
                            className="absolute right-0 top-0 flex size-6 items-start justify-end rounded-sm p-0.5 text-muted hover:bg-surface-muted hover:text-text">
                            <ChevronDown aria-hidden className={cn("size-3", expanded && "rotate-180")} />
                          </button>
                        )}
                      </div>
                      {expanded && (
                        <div role="group" aria-label={t(`units.${u.type}`)}
                          className="col-span-full grid grid-cols-[repeat(auto-fill,minmax(4.6rem,1fr))] gap-0.5 rounded-sm border border-border bg-surface-muted p-0.5">
                          {subtypes.map((s) => <Tile key={s} unit={`${u.type}.${s}`} label={t(`symbols.${u.type}.${s}`)} onAdd={onAdd} />)}
                        </div>
                      )}
                    </Fragment>
                  );
                })}
              </div>
            </details>
          );
        })}
        {!category && <MyBlocks query={wanted} onAdd={onAdd} />}
      </div>
    </div>
  );
}
