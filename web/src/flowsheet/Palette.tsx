import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CATEGORIES, UNITS } from "./catalog";
import { UnitSymbol } from "./icons";

export const DRAG_TYPE = "application/opd-unit";

/** Unit palette by category (T162): searchable tiles. Drag onto the canvas, or click to add. */
export function Palette({ onAdd }: { onAdd: (unitType: string) => void }) {
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const lang = i18n.resolvedLanguage;
  const wanted = query.trim().toLocaleLowerCase(lang);
  const found = UNITS.filter((u) => t(`units.${u.type}`).toLocaleLowerCase(lang).includes(wanted));
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="p-2 pb-1">
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
          aria-label={t("palette.search")} placeholder={t("palette.search")} title={t("flowsheet.drag_hint")}
          className="h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-xs" />
      </div>
      <div className="flex flex-1 flex-col gap-2 overflow-y-auto p-2 pt-1">
        {found.length === 0 && <p className="px-1 text-xs text-muted">{t("palette.none")}</p>}
        {CATEGORIES.map((cat) => {
          const units = found.filter((u) => u.category === cat);
          if (units.length === 0) return null;
          return (
            <section key={cat}>
              <h3 className="px-1 pb-0.5 text-[11px] font-medium text-muted">{t(`flowsheet.categories.${cat}`)}</h3>
              <div className="grid grid-cols-3 gap-0.5">
                {units.map((u) => (
                  <button
                    key={u.type}
                    type="button"
                    disabled={!u.available}
                    draggable={u.available}
                    title={t(`units.${u.type}`)}
                    onDragStart={(e) => {
                      e.dataTransfer.setData(DRAG_TYPE, u.type);
                      e.dataTransfer.effectAllowed = "move";
                    }}
                    onClick={() => onAdd(u.type)}
                    className="flex flex-col items-center gap-0.5 rounded-sm border border-transparent px-0.5 py-1 text-center text-[11px] leading-[13px] hover:border-border-strong hover:bg-bg disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <UnitSymbol type={u.type} strokeWidth={1.1} className="opd-symbol-small size-9 shrink-0" />
                    <span className="line-clamp-2">{t(`units.${u.type}`)}</span>
                  </button>
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
