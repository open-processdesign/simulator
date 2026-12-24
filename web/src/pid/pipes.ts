import { Position, getSmoothStepPath } from "@xyflow/react";
import { SYMBOL_SIZE, symbolDef, symbolHeight, symbolKey, type Side } from "@/flowsheet/icons";
import type { Flowsheet } from "@/opd/types";
import { corners, elbow, type Instrument, type Point } from "./model";
import { BUBBLE } from "./symbols";

const POSITION: Record<Side, Position> = { left: Position.Left, right: Position.Right, top: Position.Top, bottom: Position.Bottom };

export interface Pipe { id: string; path: string; points: Point[]; label: Point }

/** The pipes as the canvas draws them, from the places of the units and the ports of their symbols. */
export function pipesOf(doc: Flowsheet, place: (unit: string) => Point): Pipe[] {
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
    if (!a || !b) return [];
    const [path, x, y] = getSmoothStepPath({
      sourceX: a.x, sourceY: a.y, sourcePosition: a.position, targetX: b.x, targetY: b.y, targetPosition: b.position, borderRadius: 0,
    });
    return [{ id: s.id, path, points: corners(path), label: { x, y } }];
  });
}

/** Lines from the instruments of units to the edge of the unit's symbol; `at` is the centre of the instrument. */
export function tapsOfUnits(items: { instrument: Instrument; at: Point }[], unit: (id: string) => (Point & { height: number }) | null): { id: string; d: string }[] {
  return items.flatMap(({ instrument: i, at }) => {
    const found = i.measures.kind === "unit" ? unit(i.measures.id) : null;
    if (!found) return [];
    const box = { x: found.x + 16, y: found.y, height: found.height };
    // A little inside the box, because round symbols do not fill its corners, and above the name beside it.
    const to = { x: Math.min(box.x + 50, Math.max(box.x + 14, at.x)), y: Math.min(box.y + box.height - 28, Math.max(box.y + 14, at.y)) };
    // Each instrument has a connection of its own: one further out on the same side joins further from the end.
    const beside = items.filter(({ instrument: o, at: p }) => o.id !== i.id && o.measures.kind === "unit" && o.measures.id === i.measures.id
      && (p.x < box.x + 32) === (at.x < box.x + 32) && (p.y < box.y) === (at.y < box.y)
      && (Math.abs(p.x - box.x - 32) < Math.abs(at.x - box.x - 32) || (p.x === at.x && o.id < i.id))).length;
    const shift = Math.min(beside * 9, Math.max(0, box.height - 42));
    if (at.x < box.x || at.x > box.x + 64) to.y += at.y < box.y ? shift : at.y > box.y + box.height ? -shift : 0;
    return [{ id: i.id, d: elbow(at, to, BUBBLE / 2) }];
  });
}
