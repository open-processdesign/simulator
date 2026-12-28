import type { Drawn, Placed } from "./model";
import { shapeOf } from "./shapes";

const GAP = 2.5;

/** Rows in the order of the flowsheet, about as deep as wide. */
export function arrange(items: Drawn[]): Placed[] {
  const all = items.map((item) => ({ item, shape: shapeOf(item) }));
  const area = all.reduce((sum, { shape: { footprint: [x, z] } }) => sum + (x + GAP) * (z + GAP), 0);
  const width = Math.max(Math.sqrt(area) * 1.4, ...all.map(({ shape }) => shape.footprint[0]));
  let x = 0, z = 0, depth = 0;
  return all.map(({ item, shape }) => {
    const [w, d] = shape.footprint;
    if (x > 0 && x + w > width) [x, z, depth] = [0, z + depth + GAP, 0];
    const at: [number, number] = [x + w / 2, z + d / 2];
    [x, depth] = [x + w + GAP, Math.max(depth, d)];
    return { item, shape, at, turn: 0 };
  });
}
