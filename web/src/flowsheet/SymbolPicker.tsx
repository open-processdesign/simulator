import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useWorkspace } from "@/state/workspace";
import { ColorField } from "./SymbolMenu";
import { UnitSymbol, mainFamily, subtypesOf } from "./icons";

/** Which equipment is drawn for a unit, and in which colour (D067). Drawing only: no result changes. */
export function SymbolPicker({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const { colors } = useWorkspace();
  const subtypes = subtypesOf(unit.type);
  if (subtypes.length === 0) return null;
  const look = doc.layout?.[unit.id];
  const current = subtypes.includes(look?.symbol ?? "") ? look!.symbol! : subtypes[0];
  const family = mainFamily(unit.type);
  return (
    <details className="rounded-md border border-border bg-surface">
      <summary className="cursor-pointer px-3 py-2 text-sm">
        {t("symbols.title")} <span className="text-muted">· {t(`symbols.${unit.type}.${current}`)}</span>
      </summary>
      <div className="flex flex-col gap-2 border-t border-border p-2">
        <div role="radiogroup" aria-label={t("symbols.title")} className="grid grid-cols-3 gap-1">
          {subtypes.map((s) => (
            <button key={s} type="button" role="radio" aria-checked={s === current}
              onClick={() => dispatch({ type: "set_look", id: unit.id, symbol: s === subtypes[0] ? null : s })}
              className={cn("flex flex-col items-center gap-1 rounded-sm border px-1 py-1.5 text-center text-[11px] leading-[13px]",
                s === current ? "border-accent bg-accent-soft" : "border-border hover:border-border-strong hover:bg-bg")}>
              <UnitSymbol type={`${unit.type}.${s}`} color={look?.color} className="h-14 w-full" />
              {t(`symbols.${unit.type}.${s}`)}
            </button>
          ))}
        </div>
        <ColorField label={t("symbols.unit_color")} family={family} value={look?.color ?? colors[family]} changed={!!look?.color}
          onChange={(color) => dispatch({ type: "set_look", id: unit.id, color })} />
        <p className="text-xs text-muted">{t("symbols.drawing_only")}</p>
      </div>
    </details>
  );
}
