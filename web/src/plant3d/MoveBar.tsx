import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, RotateCw, Undo2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { Own } from "./arrange";
import type { Placed } from "./model";
import { STEP } from "./viewer";

/** Where the unit itself stands now; its parts follow it. */
const placeOf = (placed: Placed[], unit: string): Own | null => {
  const main = placed.find((p) => p.item.id === unit);
  return main ? { x: main.at[0], z: main.at[1], turn: main.turn } : null;
};

export function useMove(placed: Placed[]) {
  const { dispatch } = useFlowsheet();
  const put = (unit: string, change: (now: Own) => Own) => {
    const now = placeOf(placed, unit);
    if (!now) return;
    const { x, z, turn = 0 } = change(now), round = (v: number) => Math.round(v * 1000) / 1000;
    dispatch({ type: "set_place", id: unit, place: { x: round(x), z: round(z), ...(turn ? { turn } : {}) } });
  };
  return {
    by: (unit: string, [x, z]: [number, number]) => put(unit, (now) => ({ ...now, x: now.x + x, z: now.z + z })),
    turn: (unit: string) => put(unit, (now) => ({ ...now, turn: ((now.turn ?? 0) + Math.PI / 2) % (2 * Math.PI) })),
    back: (unit: string | null) => dispatch({ type: "set_place", id: unit, place: null }),
  };
}

/** Moves equipment without a pointer: choose it, then step by step. */
export function MoveBar({ doc, placed }: { doc: Flowsheet; placed: Placed[] }) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState("");
  const move = useMove(placed);
  const unit = doc.units.some((u) => u.id === chosen) ? chosen : (doc.units[0]?.id ?? "");
  const moved = doc.units.some((u) => doc.layout?.[u.id]?.plant);
  const steps = [["left", ArrowLeft, [-STEP, 0]], ["right", ArrowRight, [STEP, 0]], ["away", ArrowUp, [0, -STEP]], ["near", ArrowDown, [0, STEP]]] as const;
  return (
    <div role="group" aria-label={t("plant3d.move.title")} className="flex flex-wrap items-center gap-1.5 rounded-md border border-border bg-surface px-2 py-1.5 text-sm">
      <select aria-label={t("plant3d.columns.item")} value={unit} onChange={(e) => setChosen(e.target.value)} className="h-7 rounded-sm border border-border-strong bg-surface px-1.5">
        {doc.units.map((u) => <option key={u.id} value={u.id}>{u.id}</option>)}
      </select>
      {steps.map(([key, Icon, by]) => (
        <Button key={key} type="button" size="sm" variant="secondary" aria-label={t(`plant3d.move.${key}`)} title={t(`plant3d.move.${key}`)} onClick={() => move.by(unit, [by[0], by[1]])}><Icon aria-hidden /></Button>
      ))}
      <Button type="button" size="sm" variant="secondary" onClick={() => move.turn(unit)}><RotateCw aria-hidden />{t("plant3d.move.turn")}</Button>
      <Button type="button" size="sm" variant="ghost" disabled={!moved} onClick={() => move.back(null)}><Undo2 aria-hidden />{t("plant3d.move.back")}</Button>
    </div>
  );
}
