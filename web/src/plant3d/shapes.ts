import { EQUIPMENT } from "./equipment";
import { size, type Drawn, type Shape } from "./model";
import { repeated, VESSELS } from "./vessels";

/** Height above the ground at which lying equipment rests. */
export const SADDLE = 0.8;

/** The bare outline of an item from its dimensions: a cylinder that stands or lies, or a box. For shapes without a drawing of their own. */
export function outline(item: Drawn): Shape {
  const D = size(item, "diameter"), H = size(item, "height"), L = size(item, "length"), W = size(item, "width");
  if (D && H) return { solids: [{ kind: "cylinder", at: [0, H / 2, 0], size: [D / 2, D / 2, H], tone: "body" }], footprint: [D, D], height: H };
  if (D && L) {
    const y = SADDLE + D / 2;
    return { solids: [{ kind: "cylinder", at: [0, y, 0], size: [D / 2, D / 2, L], axis: "x", tone: "body" }], footprint: [L, D], height: y + D / 2 };
  }
  const [x, y, z] = [L ?? W ?? 1.5, H ?? 1.5, W ?? 1.5];
  return { solids: [{ kind: "box", at: [0, y / 2, 0], size: [x, y, z], tone: "body" }], footprint: [x, z], height: y };
}

/** Drawings by the shape that the engine names. */
export const DRAWINGS: Record<string, (item: Drawn) => Shape> = { ...VESSELS, ...EQUIPMENT };

/** Equal items that are drawn side by side at most; the table has the full number. */
export const SIDE_BY_SIDE = 3;

export const copies = (item: Drawn) => Math.min(item.count, SIDE_BY_SIDE);
const one = (item: Drawn) => (DRAWINGS[item.shape] ?? outline)(item);
/** Place on the ground of one of the equal items. */
export const single = (item: Drawn) => one(item).footprint;
export const shapeOf = (item: Drawn): Shape => repeated(one(item), copies(item));
