import { size, type Drawn, type Shape, type Solid, type Vec3 } from "./model";

/**
 * Vessels, columns and reactors (T1543). Diameter and height of the table are those of the straight shell. Heads, skirts, legs, platforms and
 * flanges are drawn in addition, in proportion to it; they are no dimensions and appear in no table.
 */
export const clamp = (v: number, low: number, high: number) => Math.min(high, Math.max(low, v));
/** Depth of an elliptical head of 2 : 1. */
const head = (D: number) => D / 4;
const upright = (y: number, r: number, h: number, tone: Solid["tone"], top = r): Solid => ({ kind: "cylinder", at: [0, y + h / 2, 0], size: [r, top, h], tone });

/** Shell between two heads, its straight part from `y` on. */
const shell = (D: number, H: number, y: number): Solid[] => [
  upright(y, D / 2, H, "body"),
  { kind: "dome", at: [0, y + H, 0], size: [D / 2, head(D)], tone: "body" },
  { kind: "dome", at: [0, y, 0], size: [D / 2, head(D)], flip: true, tone: "body" },
];

/** Four legs that hold a shell whose straight part begins at `y`. */
function legs(D: number, y: number): Solid[] {
  const thick = clamp(D * 0.07, 0.004, 0.16), r = D / 2, up = y + D * 0.12;
  return ([[1, 1], [1, -1], [-1, 1], [-1, -1]] as const).map(([i, k]): Solid => ({ kind: "box", at: [i * r * 0.72, up / 2, k * r * 0.72], size: [thick, up, thick], tone: "frame" }));
}

const band = (D: number, y: number, wide = 1.06, thick = clamp(D * 0.05, 0.003, 0.12)): Solid => upright(y - thick / 2, (D / 2) * wide, thick, "trim");

const standing = (solids: Solid[], D: number, height: number, around = D * 1.1): Shape => ({ solids, footprint: [around, around], height });

/** Where the straight shell of a vessel on legs begins. */
const legged = (D: number) => head(D) + clamp(D * 0.6, 0.05, 1.4);
/** The same for a column on its skirt. */
const skirted = (D: number) => head(D) + clamp(D * 0.9, 0.05, 2.5);

const both = (item: Drawn, otherwise: [number, number]): [number, number] => [size(item, "diameter") ?? otherwise[0], size(item, "height") ?? otherwise[1]];

function verticalVessel(item: Drawn): Shape {
  const [D, H] = both(item, [1.2, 3.6]), y = legged(D);
  return standing([...shell(D, H, y), ...legs(D, y)], D, y + H + head(D));
}

function horizontalVessel(item: Drawn): Shape {
  const D = size(item, "diameter") ?? 1.2, L = size(item, "length") ?? size(item, "height") ?? 3.6, y = D / 2 + clamp(D * 0.5, 0.05, 1);
  const end = (flip: boolean): Solid => ({ kind: "dome", at: [flip ? -L / 2 : L / 2, y, 0], size: [D / 2, head(D)], axis: "x", flip, tone: "body" });
  const saddle = (x: number): Solid => ({ kind: "box", at: [x, y * 0.36, 0], size: [clamp(D * 0.18, 0.01, 0.35), y * 0.72, D * 0.8], tone: "frame" });
  return { solids: [{ kind: "cylinder", at: [0, y, 0], size: [D / 2, D / 2, L], axis: "x", tone: "body" }, end(false), end(true), saddle(-L * 0.3), saddle(L * 0.3)],
    footprint: [L + 2 * head(D), D * 1.1], height: y + D / 2 };
}

/** Platforms about every six metres, and one ladder. */
function platforms(D: number, H: number, y: number): Solid[] {
  if (H < 5) return [];
  const count = Math.max(1, Math.floor(H / 6)), out = D / 2 + 0.75;
  const levels = Array.from({ length: count }, (_, k) => y + (H * (k + 1)) / (count + 0.35));
  return [...levels.flatMap((level): Solid[] => [
    { kind: "cylinder", at: [0, level, 0], size: [out, out, 0.07], tone: "trim" },
    { kind: "ring", at: [0, level + 1.05, 0], size: [out, 0.025], tone: "frame" },
  ]), { kind: "box", at: [0, (levels.at(-1)! + 1) / 2, -(D / 2 + 0.3)], size: [0.42, levels.at(-1)! + 1, 0.06], tone: "frame" }];
}

function column(item: Drawn): Shape {
  const [D, H] = both(item, [1.2, 10]), y = skirted(D);
  const solids = [upright(0, (D / 2) * 1.12, y, "frame", (D / 2) * 0.99), ...shell(D, H, y), ...platforms(D, H, y)];
  return standing(solids, D, y + H + head(D), H < 5 ? D * 1.25 : D + 1.6);
}

function reactor(item: Drawn): Shape {
  const [D, H] = both(item, [1.5, 4.5]), y = skirted(D);
  return standing([upright(0, (D / 2) * 1.1, y, "frame", (D / 2) * 0.99), ...shell(D, H, y), band(D, y + H * 0.04), band(D, y + H * 0.96)], D, y + H + head(D), D * 1.2);
}

/** Flanges near the ends, where the bed is filled and emptied. */
function bed(item: Drawn): Shape {
  const plain = reactor(item), [D, H] = both(item, [1.5, 4.5]), y = skirted(D);
  return { ...plain, solids: [...plain.solids, band(D, y + H * 0.88, 1.12), band(D, y + H * 0.12, 1.12)] };
}

function stirredTank(item: Drawn): Shape {
  const [D, H] = both(item, [1.5, 4.5]), y = legged(D), top = y + H + head(D);
  const motor = clamp(D * 0.5, 0.03, 1.1), r = clamp(D * 0.12, 0.005, 0.28);
  return standing([...shell(D, H, y), ...legs(D, y), band(D, y + H), upright(top - 0.02 * D, r * 0.6, motor * 0.35, "frame"), upright(top + motor * 0.3, r, motor * 0.7, "trim")],
    D, top + motor);
}

/** Heating tubes below, the wider vapour space above. */
function evaporator(item: Drawn): Shape {
  const [D, H] = both(item, [1.5, 4.5]), y = legged(D), low = H * 0.45, r = D / 2;
  return standing([
    upright(y, r * 0.66, low, "trim"), { kind: "dome", at: [0, y, 0], size: [r * 0.66, head(D) * 0.66], flip: true, tone: "body" },
    upright(y + low, r * 0.66, H * 0.1, "body", r), upright(y + H * 0.55, r, H * 0.45, "body"),
    { kind: "dome", at: [0, y + H, 0], size: [r, head(D)], tone: "body" }, ...legs(D, y + H * 0.5),
  ], D, y + H + head(D));
}

/** The height counts the conical bottom. */
function crystallizer(item: Drawn): Shape {
  const [D, H] = both(item, [1.5, 4.5]), y = clamp(D * 0.5, 0.05, 1), cone = Math.min(H * 0.4, D * 0.8);
  return standing([
    upright(y, D * 0.08, cone, "body", D / 2), upright(y + cone, D / 2, H - cone, "body"),
    { kind: "dome", at: [0, y + H, 0], size: [D / 2, head(D)], tone: "body" }, ...legs(D, y + cone), band(D, y + cone),
  ], D, y + H + head(D));
}

export const VESSELS: Record<string, (item: Drawn) => Shape> = {
  vertical_vessel: verticalVessel, horizontal_vessel: horizontalVessel, column, reactor, tubular_reactor: reactor, bed, stirred_tank: stirredTank, evaporator, crystallizer,
};

/** The same item several times side by side, across the flow. */
export function repeated({ solids, footprint: [x, z], height }: Shape, count: number): Shape {
  if (count < 2) return { solids, footprint: [x, z], height };
  const step = z + clamp(z * 0.35, 0.02, 1);
  const moved = (at: Vec3, k: number): Vec3 => [at[0], at[1], at[2] + (k - (count - 1) / 2) * step];
  return { solids: Array.from({ length: count }, (_, k) => solids.map((s) => ({ ...s, at: moved(s.at, k) }))).flat(), footprint: [x, z + (count - 1) * step], height, lane: (Math.floor((count - 1) / 2) - (count - 1) / 2) * step };
}
