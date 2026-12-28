import { size, type Axis, type Drawn, type Shape, type Solid, type Tone } from "./model";
import { clamp } from "./vessels";

/**
 * Exchangers, machines, solids equipment and pipe fittings (T1544). As with the vessels, the main body has the dimensions of the table;
 * saddles, flanges, motors, legs and stacks are added in proportion.
 */
const tube = (axis: Axis, x: number, y: number, z: number, r: number, l: number, tone: Tone, r2 = r): Solid => ({ kind: "cylinder", at: [x, y, z], size: [r, r2, l], axis, tone });
const box = (x: number, y: number, z: number, w: number, h: number, d: number, tone: Tone): Solid => ({ kind: "box", at: [x, y, z], size: [w, h, d], tone });
const dims = (item: Drawn, ...names: [string, number][]) => names.map(([name, otherwise]) => size(item, name) ?? otherwise);
const corners = (w: number, d: number) => [[-w, -d], [-w, d], [w, -d], [w, d]].map(([x, z]) => [x / 2, z / 2] as const);
const posts = (w: number, d: number, h: number, thick: number): Solid[] => corners(w - thick, d - thick).map(([x, z]) => box(x, h / 2, z, thick, h, thick, "frame"));

function exchanger(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 0.6], ["length", 3]), r = D / 2, y = r + clamp(D * 0.7, 0.03, 0.9), end = clamp(D * 0.45, 0.01, 0.8), flange = clamp(D * 0.08, 0.004, 0.12);
  return { solids: [
    tube("x", 0, y, 0, r, L, "body"), tube("x", -L / 2 - end / 2, y, 0, r, end, "body"), tube("x", -L / 2 - end - flange / 2, y, 0, r * 1.14, flange, "trim"),
    tube("x", -L / 2, y, 0, r * 1.14, flange, "trim"), tube("x", L / 2, y, 0, r * 1.14, flange, "trim"),
    { kind: "dome", at: [L / 2 + flange / 2, y, 0], size: [r, r * 0.5], axis: "x", tone: "body" },
    ...[-0.28, 0.28].map((k) => box(k * L, (y - r * 0.6) / 2, 0, clamp(D * 0.3, 0.006, 0.3), y - r * 0.6, D * 0.8, "frame")),
  ], footprint: [L + 2 * (end + flange), D * 1.2], height: y + r * 1.14 };
}

/** The shell with its vapour space, and the channel of the tubes in front. */
function kettle(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 0.8], ["length", 3]), r = D / 2, y = r + clamp(D * 0.6, 0.03, 0.9), neck = D * 0.4, channel = D * 0.45, low = y - r * 0.35;
  return { solids: [
    tube("x", 0, y, 0, r, L, "body"), { kind: "dome", at: [L / 2, y, 0], size: [r, r * 0.5], axis: "x", tone: "body" },
    tube("x", -L / 2 - neck / 2, low, 0, r * 0.62, neck, "body"), tube("x", -L / 2 - neck, low, 0, r * 0.74, D * 0.09, "trim"),
    tube("x", -L / 2 - neck - channel / 2, low, 0, r * 0.62, channel, "body"), tube("x", -L / 2, y, 0, r * 1.04, D * 0.06, "trim"),
    ...[-0.3, 0.3].map((k) => box(k * L, (y - r * 0.6) / 2, 0, clamp(D * 0.25, 0.006, 0.3), y - r * 0.6, D * 0.8, "frame")),
  ], footprint: [L + 2 * (neck + channel), D * 1.1], height: y + r * 1.04 };
}

function plate(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 0.6], ["length", 1.2], ["height", 1.6]), n = 12, pack = L * 0.6, y = H * 0.54;
  return { solids: [
    box(-L / 2 + L * 0.03, H / 2, 0, L * 0.06, H, W, "body"), box(L * 0.24, y, 0, L * 0.05, H * 0.84, W, "body"), box(L / 2 - L * 0.02, H / 2, 0, L * 0.04, H, W * 0.3, "frame"),
    ...Array.from({ length: n }, (_, k) => box(-L * 0.42 + (pack * (k + 0.5)) / n, y, 0, (pack / n) * 0.55, H * 0.78, W * 0.86, "trim")),
    tube("x", 0, H * 0.96, 0, W * 0.05, L * 0.96, "frame"), tube("x", 0, H * 0.1, 0, W * 0.05, L * 0.96, "frame"),
  ], footprint: [L, W * 1.1], height: H };
}

/** Tubes in a flat box over fans that blow upwards. */
function airCooler(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 3], ["length", 6], ["height", 3.5]), deck = clamp(H * 0.12, 0, 0.5), fans = Math.max(1, Math.min(4, Math.round(L / W))), r = Math.min(W, L / fans) * 0.4;
  return { solids: [
    box(0, H - deck / 2, 0, L, deck, W, "body"), box(-L / 2 + deck / 4, H - deck / 2, 0, deck / 2, deck * 1.3, W * 1.01, "trim"), box(L / 2 - deck / 4, H - deck / 2, 0, deck / 2, deck * 1.3, W * 1.01, "trim"),
    ...posts(L, W, H - deck, clamp(W * 0.06, 0.01, 0.2)),
    ...Array.from({ length: fans }, (_, k) => (-0.5 + (k + 0.5) / fans) * L).flatMap((x) => [tube("y", x, H - deck * 2.1, 0, r * 0.94, deck * 2.2, "trim", r), tube("y", x, H - deck * 3.6, 0, r * 0.2, deck, "frame")]),
  ], footprint: [L * 1.02, W * 1.05], height: H + deck * 0.2 };
}

/** The height is that of the furnace; its stack stands on top. */
function firedHeater(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 3], ["length", 5], ["height", 6]), foot = H * 0.12, stack = H * 0.9, r = Math.min(W, L) * 0.13;
  return { solids: [
    ...posts(L * 0.96, W * 0.96, foot, W * 0.07), box(0, foot + H * 0.3, 0, L, H * 0.6, W, "body"), box(0, foot + H * 0.6, 0, L * 1.03, H * 0.03, W * 1.03, "trim"),
    box(0, H * 0.86, 0, L * 0.7, H * 0.28, W * 0.55, "body"), box(0, H * 0.99, 0, L * 0.74, H * 0.02, W * 0.6, "trim"),
    tube("y", 0, H + stack / 2, 0, r, stack, "body", r * 0.8), tube("y", 0, H + stack, 0, r * 0.95, H * 0.03, "trim"),
  ], footprint: [L * 1.03, W * 1.03], height: H + stack * 1.02 };
}

function pump(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 0.5], ["length", 1.4], ["height", 0.7]), y = H * 0.55, r = H * 0.3;
  return { solids: [
    box(0, H * 0.09, 0, L, H * 0.18, W, "frame"), tube("x", L * 0.2, y, 0, r, L * 0.46, "trim"), tube("x", L * 0.45, y, 0, r * 0.9, L * 0.05, "frame"), tube("x", -L * 0.12, y, 0, r * 0.28, L * 0.24, "frame"),
    tube("x", -L * 0.3, y, 0, r * 1.05, L * 0.16, "body"), tube("x", -L * 0.43, y, 0, r * 0.45, L * 0.14, "body"), tube("y", -L * 0.3, H * 0.87, 0, r * 0.36, H * 0.26, "body"),
    box(L * 0.2, H * 0.28, 0, L * 0.36, H * 0.22, W * 0.55, "frame"), box(-L * 0.3, H * 0.26, 0, L * 0.1, H * 0.2, W * 0.4, "frame"),
  ], footprint: [L, W], height: H };
}

const train = (casing: (L: number, H: number, y: number) => Solid[]) => (item: Drawn): Shape => {
  const [W, L, H] = dims(item, ["width", 1.4], ["length", 3.6], ["height", 1.6]), y = H * 0.56;
  return { solids: [
    box(0, H * 0.08, 0, L, H * 0.16, W, "frame"), box(L * 0.27, y - H * 0.02, 0, L * 0.38, H * 0.72, W * 0.66, "trim"), box(L * 0.27, H * 0.95, 0, L * 0.26, H * 0.1, W * 0.44, "body"),
    tube("x", 0, y, 0, H * 0.07, L * 0.24, "frame"), box(-L * 0.27, H * 0.24, 0, L * 0.3, H * 0.2, W * 0.5, "frame"), ...casing(L, H, y),
  ], footprint: [L, W], height: H };
};
const compressor = train((L, H, y) => [
  tube("x", -L * 0.27, y, 0, H * 0.34, L * 0.3, "body"), tube("x", -L * 0.43, y, 0, H * 0.38, L * 0.025, "trim"), tube("x", -L * 0.11, y, 0, H * 0.38, L * 0.025, "trim"),
  tube("y", -L * 0.36, H * 0.9, 0, H * 0.11, H * 0.2, "body"), tube("y", -L * 0.18, H * 0.9, 0, H * 0.08, H * 0.2, "body")]);
const turbine = train((L, H, y) => [
  tube("x", -L * 0.27, y, 0, H * 0.36, L * 0.34, "body", H * 0.2), tube("x", -L * 0.45, y, 0, H * 0.4, L * 0.03, "trim"),
  tube("y", -L * 0.38, H * 0.9, 0, H * 0.13, H * 0.2, "body"), tube("y", -L * 0.14, H * 0.86, 0, H * 0.07, H * 0.28, "body")]);

function filter(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 1.5], ["length", 2.5]), r = D / 2, y = r + D * 0.25;
  return { solids: [tube("x", 0, y, 0, r, L, "body"), tube("x", 0, y, 0, r * 0.12, L * 1.24, "frame"), box(0, y - r * 0.72, 0, L * 1.06, r * 0.9, D * 1.14, "trim"),
    ...[-1, 1].map((k) => box(k * L * 0.58, y / 2, 0, L * 0.05, y, D * 0.5, "frame"))], footprint: [L * 1.25, D * 1.15], height: y + r };
}

function cyclone(item: Drawn): Shape {
  const [D, H] = dims(item, ["diameter", 0.8], ["height", 3.2]), r = D / 2, y = clamp(D * 0.8, 0.03, 1.5), cone = H * 0.62;
  return { solids: [
    tube("y", 0, y + cone / 2, 0, r * 0.25, cone, "body", r), tube("y", 0, y + cone + (H - cone) / 2, 0, r, H - cone, "body"), tube("y", 0, y + H + D * 0.15, 0, r * 0.5, D * 0.3, "body"),
    tube("y", 0, y + cone, 0, r * 1.08, D * 0.06, "trim"), tube("y", 0, y - D * 0.1, 0, r * 0.3, D * 0.2, "trim"), ...posts(D * 1.05, D * 1.05, y + cone, clamp(D * 0.07, 0.003, 0.14)),
  ], footprint: [D * 1.2, D * 1.2], height: y + H + D * 0.3 };
}

function dustFilter(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 2.5], ["length", 3.5], ["height", 5]), low = H * 0.42, hoppers = 2;
  return { solids: [
    box(0, low + (H - low) / 2, 0, L, H - low, W, "body"), box(0, H * 0.99, 0, L * 1.03, H * 0.02, W * 1.03, "trim"), box(0, low, 0, L * 1.02, H * 0.02, W * 1.02, "trim"),
    ...Array.from({ length: hoppers }, (_, k) => (-0.5 + (k + 0.5) / hoppers) * L).map((x) => tube("y", x, low - H * 0.13, 0, W * 0.06, H * 0.26, "body", Math.min(W, L / hoppers) * 0.49)),
    ...posts(L, W, low, W * 0.06), box(L * 0.5 + W * 0.09, H * 0.8, 0, W * 0.18, H * 0.16, W * 0.4, "trim"),
  ], footprint: [L * 1.03 + W * 0.36, W * 1.03], height: H };
}

function centrifuge(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 0.8], ["length", 2]), r = D / 2, y = r + D * 0.45;
  return { solids: [tube("x", 0, y, 0, r, L, "body"), tube("x", L / 2 + D * 0.2, y, 0, r, D * 0.4, "body", r * 0.5), tube("x", -L / 2 - D * 0.35, y, 0, r * 0.45, D * 0.6, "trim"),
    tube("x", -L / 2, y, 0, r * 1.08, D * 0.07, "trim"), box(0, D * 0.12, 0, L + D * 1.3, D * 0.24, D * 0.9, "frame"), ...[-0.3, 0.3].map((k) => box(k * L, y * 0.42, 0, D * 0.2, y * 0.5, D * 0.7, "frame"))],
    footprint: [L + D * 1.3, D * 1.1], height: y + r * 1.08 };
}

function thickener(item: Drawn): Shape {
  const [D, H] = dims(item, ["diameter", 6], ["height", 2.5]), r = D / 2, thin = clamp(D * 0.012, 0, 0.15);
  return { solids: [tube("y", 0, H / 2, 0, r, H, "body"), tube("y", 0, H - thin, 0, r * 1.03, thin * 2, "trim"), box(0, H + thin * 2, 0, D * 1.02, thin * 2, D * 0.07, "frame"),
    tube("y", 0, H + D * 0.05, 0, D * 0.035, D * 0.08, "trim")], footprint: [D * 1.05, D * 1.05], height: H + D * 0.09 };
}

/** A rack of tubes; how many there are is not known here. */
function membrane(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 1.2], ["length", 3.5], ["height", 2]), rows = 4, across = 3, r = Math.min(H / rows, W / across) * 0.32;
  return { solids: [
    ...Array.from({ length: rows * across }, (_, k) => tube("x", 0, H * 0.1 + (H * 0.9 * (Math.floor(k / across) + 0.5)) / rows, (-0.5 + ((k % across) + 0.5) / across) * W, r, L * 0.94, "body")),
    ...[-0.38, 0, 0.38].flatMap((k) => posts(W * 0.05, W, H, W * 0.05).slice(0, 2).map((p): Solid => ({ ...p, at: [k * L, p.at[1], p.at[2]] }))),
    ...[-0.47, 0.47].map((k) => tube("y", k * L, H / 2, 0, r * 0.6, H, "trim")), box(0, H * 0.04, 0, L, H * 0.05, W, "frame"),
  ], footprint: [L, W], height: H };
}

function crusher(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 1.8], ["length", 2.2], ["height", 2.4]);
  return { solids: [box(0, H * 0.08, 0, L, H * 0.16, W, "frame"), box(-L * 0.12, H * 0.38, 0, L * 0.6, H * 0.46, W * 0.8, "body"), tube("y", -L * 0.12, H * 0.8, 0, Math.min(L, W) * 0.24, H * 0.4, "body", Math.min(L, W) * 0.38),
    tube("z", L * 0.3, H * 0.4, 0, H * 0.2, W * 0.12, "trim"), box(L * 0.36, H * 0.3, 0, L * 0.24, H * 0.26, W * 0.4, "trim")], footprint: [L, W], height: H };
}

function drum(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 1.6], ["length", 6]), r = D / 2, y = r * 1.12 + clamp(D * 0.35, 0.02, 1.2);
  return { solids: [tube("x", 0, y, 0, r, L, "body"), ...[-0.3, 0.3].flatMap((k) => [tube("x", k * L, y, 0, r * 1.1, clamp(D * 0.12, 0.004, 0.3), "trim"), box(k * L, (y - r * 0.9) / 2, 0, D * 0.3, y - r * 0.9, D * 0.9, "frame")]),
    tube("x", 0.06 * L, y, 0, r * 1.14, D * 0.07, "frame"), tube("x", -L / 2, y, 0, r * 0.5, L * 0.06, "trim"), tube("x", L / 2, y, 0, r * 1.05, L * 0.04, "trim")], footprint: [L * 1.06, D * 1.15], height: y + r * 1.14 };
}

function screen(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 1.5], ["length", 3], ["height", 1.8]), steps = 3;
  return { solids: [...posts(L * 0.9, W * 0.9, H * 0.5, W * 0.06), ...Array.from({ length: steps }, (_, k) => box((-0.5 + (k + 0.5) / steps) * L, H * (0.9 - k * 0.16), 0, (L / steps) * 1.06, H * 0.2, W, k % 2 ? "trim" : "body")),
    tube("y", 0, H * 0.4, 0, W * 0.12, H * 0.3, "trim", W * 0.4)], footprint: [L * 1.03, W], height: H };
}

function tunnel(item: Drawn): Shape {
  const [W, L, H] = dims(item, ["width", 2], ["length", 9], ["height", 2.4]), doors = Math.max(2, Math.round(L / 1.6));
  return { solids: [box(0, H * 0.48, 0, L, H * 0.88, W, "body"), box(0, H * 0.02, 0, L * 1.02, H * 0.04, W * 1.03, "frame"), box(0, H * 0.96, 0, L * 0.94, H * 0.08, W * 0.5, "trim"),
    ...Array.from({ length: doors - 1 }, (_, k) => box((-0.5 + (k + 1) / doors) * L, H * 0.48, 0, 0.05, H * 0.9, W * 1.02, "trim"))], footprint: [L * 1.02, W * 1.03], height: H };
}

/** Height of the middle of a pipe fitting. */
const LINE = 0.9;
const stand = (y: number, r: number): Solid[] => [tube("y", 0, (y - r) / 2, 0, r * 0.35, y - r, "frame"), tube("y", 0, 0.02, 0, r * 1.2, 0.04, "frame")];

function tee(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 0.3], ["length", 0.9]), r = D / 2, y = Math.max(LINE, r * 1.5);
  return { solids: [tube("x", 0, y, 0, r, L, "body"), tube("z", 0, y, 0, r, L, "body"), ...[-1, 1].flatMap((k) => [tube("x", (k * L) / 2, y, 0, r * 1.35, D * 0.14, "trim"), tube("z", 0, y, (k * L) / 2, r * 1.35, D * 0.14, "trim")]), ...stand(y, r)],
    footprint: [L * 1.15, L * 1.15], height: y + r * 1.35 };
}

function valve(item: Drawn): Shape {
  const [D, L] = dims(item, ["diameter", 0.2], ["length", 0.6]), r = D / 2, y = Math.max(LINE, r * 1.5);
  return { solids: [tube("x", -L / 4, y, 0, r * 1.2, L / 2, "body", r * 0.35), tube("x", L / 4, y, 0, r * 0.35, L / 2, "body", r * 1.2), ...[-1, 1].map((k) => tube("x", (k * L) / 2, y, 0, r * 1.5, D * 0.16, "trim")),
    tube("y", 0, y + D * 0.8, 0, r * 0.22, D * 1.6, "frame"), tube("y", 0, y + D * 1.7, 0, r * 1.5, D * 0.3, "trim"), { kind: "dome", at: [0, y + D * 1.85, 0], size: [r * 1.5, D * 0.4], tone: "trim" }, ...stand(y, r)],
    footprint: [L * 1.2, D * 1.6], height: y + D * 2.3 };
}

/** A long pipe is drawn in two pieces with a gap; the table has its real length. */
export const LONGEST_PIPE = 12;
function pipe(item: Drawn): Shape {
  const [D, real] = dims(item, ["diameter", 0.2], ["length", 3]), r = D / 2, L = Math.min(real, LONGEST_PIPE), y = Math.max(LINE, r * 1.5), cut = real > L;
  const bodies = cut ? [-1, 1].map((k) => tube("x", k * L * 0.265, y, 0, r, L * 0.47, "body")) : [tube("x", 0, y, 0, r, L, "body")];
  return { solids: [...bodies, ...[-1, 1].map((k) => tube("x", (k * L) / 2, y, 0, r * 1.35, D * 0.14, "trim")), ...[-0.3, 0.3].flatMap((k) => stand(y, r).map((s): Solid => ({ ...s, at: [k * L, s.at[1], 0] })))],
    footprint: [L * 1.02, D * 1.4], height: y + r * 1.35 };
}

/** Where a stream enters or leaves the plant: a stub on a post. */
function terminal(item: Drawn): Shape {
  const [D, H] = dims(item, ["diameter", 0.3], ["height", 1.2]), r = D / 2;
  return { solids: [tube("y", 0, H / 2, 0, r, H, "trim"), tube("y", 0, H, 0, r * 1.35, D * 0.16, "body"), tube("y", 0, D * 0.06, 0, r * 1.6, D * 0.12, "frame")], footprint: [D * 1.7, D * 1.7], height: H + D * 0.1 };
}

export const EQUIPMENT: Record<string, (item: Drawn) => Shape> = {
  exchanger, kettle, plate, air_cooler: airCooler, fired_heater: firedHeater, pump, compressor, turbine, filter, cyclone, dust_filter: dustFilter, centrifuge, thickener,
  membrane, crusher, drum, screen, tunnel, tee, valve, pipe, terminal,
};
