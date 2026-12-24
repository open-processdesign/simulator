import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useWorkspace } from "@/state/workspace";
import { ColorField } from "./SymbolMenu";
import { UnitSymbol, mainFamily, subtypesOf } from "./icons";
import { pictureOf } from "./pictures";

export const currentSubtype = (unit: Unit, chosen?: string) => {
  const subtypes = subtypesOf(unit.type);
  return chosen && subtypes.includes(chosen) ? chosen : subtypes[0];
};

/** The drawing of a unit as a section of the side panel that can be unfolded. */
export function SymbolPicker({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const current = currentSubtype(unit, doc.layout?.[unit.id]?.symbol);
  if (!current) return null;
  return (
    <details className="rounded-md border border-border bg-surface">
      <summary className="cursor-pointer px-3 py-2 text-sm">
        {t("symbols.title")} <span className="text-muted">· {t(`symbols.${unit.type}.${current}`)}</span>
      </summary>
      <div className="border-t border-border"><SymbolChoice unit={unit} /></div>
    </details>
  );
}

/** Which equipment is drawn for a unit, and in which colour (D067), with a picture of the real one
 * (T168); pointing at a choice shows its picture. Drawing only: no result changes. */
export function SymbolChoice({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const { colors } = useWorkspace();
  const [pointed, setPointed] = useState<string | null>(null);
  const subtypes = subtypesOf(unit.type);
  if (subtypes.length === 0) return null;
  const look = doc.layout?.[unit.id];
  const current = currentSubtype(unit, look?.symbol);
  const family = mainFamily(unit.type);
  const shown = pointed ?? current;
  const picture = pictureOf(unit.type, shown);
  const name = t(`symbols.${unit.type}.${shown}`);
  return (
    <div className="flex flex-col gap-2 p-2">
      {picture && (
        <figure className="m-0 flex flex-col items-center gap-1">
          <img src={picture} alt={t("symbols.picture", { name })} width={480} height={480} decoding="async" className="h-52 w-full object-contain" />
          <figcaption className="text-center text-xs text-muted"><b className="font-medium text-text">{name}</b><br />{t("symbols.picture_note")}</figcaption>
        </figure>
      )}
      <div role="radiogroup" aria-label={t("symbols.title")} className="grid grid-cols-3 gap-1">
        {subtypes.map((s) => (
          <button key={s} type="button" role="radio" aria-checked={s === current}
            onPointerEnter={(e) => e.pointerType === "mouse" && setPointed(s)} onPointerLeave={() => setPointed(null)}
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
  );
}
