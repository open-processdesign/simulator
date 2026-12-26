import type { Flowsheet } from "@/opd/types";

/** Breadth-first ranks from sources. Seed another rank for disconnected cycles. */
export function arrange(doc: Flowsheet) {
  const outputs = new Map(doc.units.map(u => [u.id, new Set<string>()]));
  const incoming = new Set<string>();
  for (const s of doc.streams) {
    outputs.get(s.from.unit)?.add(s.to.unit);
    incoming.add(s.to.unit);
  }
  const remaining = new Set(outputs.keys());
  let layer = [...remaining].filter(id => !incoming.has(id));
  const positions: { id: string; x: number; y: number }[] = [];
  for (let x = 64; remaining.size; x += 240) {
    if (!layer.length) layer = [remaining.values().next().value!];
    const next = new Set<string>();
    layer.forEach((id, row) => {
      remaining.delete(id);
      positions.push({ id, x, y: 64 + row * 192 });
      outputs.get(id)?.forEach(target => next.add(target));
    });
    layer = [...next].filter(id => remaining.has(id));
  }
  return positions;
}

const COLUMN = 144, ROW = 128;

/** The free place for a new unit next to `at`: to the right, to the left, then in the rows below and above. */
export function besideOthers(at: { x: number; y: number }, taken: { x: number; y: number }[]) {
  const free = (x: number, y: number) => taken.every((t) => Math.abs(t.x - x) >= COLUMN - 16 || Math.abs(t.y - y) >= ROW - 16);
  for (let ring = 0; ; ring++)
    for (const row of ring ? [ring, -ring] : [0])
      for (const column of [0, 1, 2, -1, -2])
        if (free(at.x + column * COLUMN, at.y + row * ROW)) return { x: at.x + column * COLUMN, y: at.y + row * ROW };
}
