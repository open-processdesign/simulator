import { describe, expect, it } from "vitest";
import { arrange, halves, overlaps } from "./arrange";
import { EXAMPLES, large } from "./cases";
import { size, type Placed, type Vec3 } from "./model";
import { LEVEL, pipeSolids, route, tidy, touches, type Pipe } from "./pipes";

/** Pieces of pipes that go through equipment. An item's own pipe may touch its place, but not go through its middle behind the nozzle. */
function through(pipes: Pipe[], placed: Placed[], ends: Map<string, string[]>) {
  const found: string[] = [];
  for (const { id, points, radius } of pipes) for (let k = 1; k < points.length; k++) for (const p of placed) {
    const own = id.startsWith(`${p.item.unit}/`) || ends.get(id)?.includes(p.item.unit);
    if (own && (k === 1 || k === points.length - 1)) continue;
    const [x, z] = halves(p).map((v) => v * (own ? 0.5 : 1)), high = own ? p.shape.height * 0.95 : p.shape.height;
    if (touches(points[k - 1], points[k], own ? 0 : radius, { low: [p.at[0] - x, 0, p.at[1] - z], high: [p.at[0] + x, high, p.at[1] + z] })) found.push(`${id} piece ${k} through ${p.item.id}`);
  }
  return found;
}
const endsOf = (doc: (typeof EXAMPLES)[number]["doc"]) => new Map(doc.streams.map((s) => [s.id, [s.from.unit, s.to.unit]]));

describe("pipes (T1546)", () => {
  it.each([...EXAMPLES, large(50), large(200)])("$name: every stream has its pipe, along the axes, and none goes through equipment", ({ doc, items }) => {
    const plant = arrange(items, doc), pipes = route(plant, doc, []);
    expect(pipes.filter((p) => p.stream).map((p) => p.stream)).toEqual(doc.streams.map((s) => s.id));
    for (const { id, points } of pipes) for (let k = 1; k < points.length; k++)
      expect([0, 1, 2].filter((n) => Math.abs(points[k][n] - points[k - 1][n]) > 1e-6).length, `${id} ${k}`).toBe(1);
    expect(pipes.every((p) => p.points.every((v) => v[1] > 0))).toBe(true);
    expect(through(pipes, plant.placed, endsOf(doc))).toEqual([]);
  });

  it("starts and ends at the surface of the equipment, never two at one point", () => {
    const { doc, items } = EXAMPLES.find((e) => e.name === "hda-chemcad-validation")!, plant = arrange(items, doc), pipes = route(plant, doc, []);
    const ends = pipes.flatMap((p) => [p.points[0], p.points[p.points.length - 1]]).map((v) => v.map((n) => n.toFixed(3)).join());
    expect(new Set(ends).size).toBe(ends.length);
    const drum = plant.placed.find((p) => p.item.id === "F-9")!, vapour = pipes.find((p) => p.stream === doc.streams.find((s) => s.from.unit === "F-9" && s.from.port === "vapor")!.id)!;
    expect(vapour.points[0]).toEqual([drum.at[0], drum.shape.height, drum.at[1]]);
    const liquid = pipes.find((p) => p.stream === doc.streams.find((s) => s.from.unit === "F-9" && s.from.port === "liquid")!.id)!;
    expect(Math.hypot(liquid.points[0][0] - drum.at[0], liquid.points[0][2] - drum.at[1])).toBeCloseTo(size(drum.item, "diameter")! / 2, 9);
  });

  it("goes round equipment that the user puts in the way", () => {
    const { doc, items } = EXAMPLES.find((e) => e.name === "hda-chemcad-validation")!, plain = arrange(items, doc);
    // The column goes across the strip of the pipes, wherever it fits.
    const { z } = plain.strips[0], xs = plain.placed.map((p) => p.at[0]);
    const tried = Array.from({ length: 80 }, (_, k) => arrange(items, doc, { "D-15": { x: Math.min(...xs) + 4 + k * 0.25, z } }))
      .filter((p) => overlaps(p.placed.map((x) => ({ ...x, shape: { ...x.shape, footprint: x.item.id === "D-15" ? [x.shape.footprint[0] + 1.6, x.shape.footprint[1] + 1.6] : x.shape.footprint } }))).length === 0); // 0.8 m free around it
    expect(tried.length).toBeGreaterThan(5);
    for (const plant of tried) expect(through(route(plant, doc, []), plant.placed, endsOf(doc))).toEqual([]);
    const plant = arrange(items, doc, { "T-15": { x: Math.max(...xs) + 12, z } });
    expect(through(route(plant, doc, []), plant.placed, endsOf(doc))).toEqual([]);
  });

  it("takes the given diameter, but never one that hides its equipment", () => {
    const { doc, items } = EXAMPLES.find((e) => e.name === "flash-drum")!, plant = arrange(items, doc);
    const line = (value: number) => [{ stream: doc.streams[0].id, diameter: { value, unit: "m", source: "entered" as const, basis: "input" as const } }];
    expect(route(plant, doc, line(0.1))[0].radius).toBe(0.05);
    expect(route(plant, doc, line(3))[0].radius).toBeLessThan(0.4);
  });

  it("joins straight pieces, and draws them with round corners", () => {
    const points = tidy([[0, 1, 0], [0, 1, 0], [2, 1, 0], [5, 1, 0], [5, LEVEL, 0]] as Vec3[]);
    expect(points).toEqual([[0, 1, 0], [5, 1, 0], [5, LEVEL, 0]]);
    expect(pipeSolids({ points, radius: 0.1 }).map((s) => [s.kind, s.axis, s.size[2]])).toEqual([["cylinder", "x", 5], ["dome", undefined, undefined], ["dome", undefined, undefined], ["cylinder", "y", LEVEL - 1]]);
  });
});
