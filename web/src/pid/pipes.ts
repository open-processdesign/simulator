import { Position, getSmoothStepPath } from "@xyflow/react";
import { SYMBOL_SIZE, symbolDef, symbolHeight, symbolKey, type Side } from "@/flowsheet/icons";
import type { Flowsheet } from "@/opd/types";
import { corners, type Point } from "./model";

const POSITION: Record<Side, Position> = { left: Position.Left, right: Position.Right, top: Position.Top, bottom: Position.Bottom };

/** The pipes as the canvas draws them, from the places of the units and the ports of their symbols. */
export function pipesOf(doc: Flowsheet, place: (unit: string) => Point): Point[][] {
  const end = (unit: string, port: string) => {
    const u = doc.units.find((e) => e.id === unit);
    const key = u && symbolKey(u, undefined, doc.layout?.[unit]?.symbol);
    const at = key ? symbolDef(key)?.ports[port] : undefined;
    if (!key || !at) return null;
    const [side, x, y] = at;
    const { x: left, y: top } = place(unit);
    return {
      position: POSITION[side],
      x: left + 16 + (side === "left" ? 0 : side === "right" ? SYMBOL_SIZE : x),
      y: top + (side === "top" ? 0 : side === "bottom" ? symbolHeight(key) : y),
    };
  };
  return doc.streams.flatMap((s) => {
    const [a, b] = [end(s.from.unit, s.from.port), end(s.to.unit, s.to.port)];
    return a && b ? [corners(getSmoothStepPath({
      sourceX: a.x, sourceY: a.y, sourcePosition: a.position, targetX: b.x, targetY: b.y, targetPosition: b.position, borderRadius: 0,
    })[0])] : [];
  });
}
