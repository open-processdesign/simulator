import { describe, expect, it } from "vitest";
import type { PlantItem } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { arrange, halves, overlaps, ranks } from "./arrange";
import fixture from "./examples.fixture.json";
import { drawn, type Placed } from "./model";

type Case = { units: Flowsheet["units"]; streams: Flowsheet["streams"]; items: { unit: string; dimensions: Record<string, number>; parts: { dimensions: Record<string, number> }[] }[] };
const marked = (d: Record<string, number>) => Object.fromEntries(Object.entries(d).map(([k, value]) => [k, { value, unit: "m", source: "schematic", basis: "typical" }]));
/** Shapes and dimensions of all examples as the engine gave them, so that these tests need no engine. */
export const EXAMPLES = Object.entries(fixture as unknown as Record<string, Case>).map(([name, { units, streams, items }]) => ({ name, doc: { units, streams },
  items: drawn(items.map((x) => ({ ...x, dimensions: marked(x.dimensions), parts: x.parts.map((p) => ({ ...p, dimensions: marked(p.dimensions) })) })) as unknown as PlantItem[]) }));

/** A chain with branches and recycles, as large as asked for. */
export function large(count: number) {
  const kinds = ["vertical_vessel", "exchanger", "pump", "column", "reactor", "valve", "compressor"];
  const size: Record<string, number>[] = [{ diameter: 1.4, height: 4 }, { diameter: 0.7, length: 3.6 }, { width: 0.5, length: 1.4, height: 0.7 }, { diameter: 1.6, height: 24 }, { diameter: 2, height: 6 }, { diameter: 0.2, length: 0.6 }, { width: 1.4, length: 3.6, height: 1.6 }];
  const units = Array.from({ length: count }, (_, k) => ({ id: `U${k}`, type: "flash" })) as unknown as Flowsheet["units"];
  const join = (a: number, b: number, k: string) => ({ id: `${k}${a}`, from: { unit: `U${a}`, port: "out" }, to: { unit: `U${b}`, port: "in" } });
  const streams = units.flatMap((_, k) => [...(k + 1 < count && k % 5 !== 4 ? [join(k, k + 1, "A")] : []), ...(k + 5 < count && k % 3 === 0 ? [join(k, k + 5, "B")] : []), ...(k > 11 && k % 11 === 0 ? [join(k, k - 9, "R")] : [])]) as Flowsheet["streams"];
  const items = drawn(units.map((u, k) => ({ unit: u.id, type: "flash", shape: kinds[k % 7], count: 1, dimensions: marked(size[k % 7]), parts: k % 7 === 3
    ? [{ role: "condenser", shape: "exchanger", count: 1, dimensions: marked({ diameter: 0.6, length: 3 }) }, { role: "reboiler", shape: "kettle", count: 1, dimensions: marked({ diameter: 0.7, length: 3.4 }) }] : [] })) as unknown as PlantItem[]);
  return { name: `${count} units`, doc: { units, streams }, items };
}

const extent = (placed: Placed[], k: 0 | 1) => {
  const ends = placed.flatMap((p) => [p.at[k] - halves(p)[k], p.at[k] + halves(p)[k]]);
  return Math.max(...ends) - Math.min(...ends);
};

describe("arrangement (T1545)", () => {
  it.each([...EXAMPLES, large(50), large(200)])("$name: nothing overlaps, and the strips of the pipes stay free", ({ doc, items }) => {
    const { placed, strips } = arrange(items, doc);
    expect(placed.map((p) => p.item.id)).toEqual(items.map((i) => i.id));
    expect(overlaps(placed)).toEqual([]);
    for (const p of placed) for (const { z, half } of strips) expect(Math.abs(p.at[1] - z)).toBeGreaterThan(half + halves(p)[1] - 1e-6);
  });

  it("gives the same arrangement again, whatever the flowsheet looks like on the screen", () => {
    const { doc, items } = EXAMPLES.find((e) => e.name === "hda-chemcad-validation")!;
    expect(arrange(items, { ...doc })).toEqual(arrange(structuredClone(items), structuredClone(doc)));
  });

  it("folds a large plant instead of drawing one long line", () => {
    const { doc, items } = large(60), chain = doc.units.slice(1).map((u, k) => ({ id: `S${k}`, from: { unit: doc.units[k].id, port: "out" }, to: { unit: u.id, port: "in" } }));
    const { placed, strips } = arrange(items, { ...doc, streams: chain });
    expect(strips.length).toBeGreaterThan(1);
    expect(extent(placed, 0) / extent(placed, 1)).toBeLessThan(3);
  });

  it("follows the flow; a stream that leads back does not turn it round", () => {
    const join = (a: string, b: string) => ({ from: { unit: a, port: "o" }, to: { unit: b, port: "i" } });
    const units = ["FEED", "MIX", "REACTOR", "DRUM", "LATE", "OUT"];
    const rank = ranks(units, [join("FEED", "MIX"), join("MIX", "REACTOR"), join("REACTOR", "DRUM"), join("DRUM", "MIX"), join("DRUM", "OUT"), join("LATE", "DRUM")]);
    expect(units.map((u) => rank.get(u))).toEqual([0, 1, 2, 3, 2, 4]);
  });

  it("puts what was moved where the user wants it, with its parts, and leaves the others alone", () => {
    const { doc, items } = EXAMPLES.find((e) => e.name === "hda-chemcad-validation")!;
    const plain = arrange(items, doc).placed, moved = arrange(items, doc, { "T-15": { x: 100, z: 50, turn: Math.PI / 2 } }).placed;
    const at = (list: Placed[], id: string) => list.find((p) => p.item.id === id)!;
    expect(at(moved, "T-15").at).toEqual([100, 50]);
    expect(moved.filter((p) => p.item.unit !== "T-15")).toEqual(plain.filter((p) => p.item.unit !== "T-15"));
    const apart = (list: Placed[]) => Math.hypot(at(list, "T-15").at[0] - at(list, "T-15/condenser").at[0], at(list, "T-15").at[1] - at(list, "T-15/condenser").at[1]);
    expect(apart(moved)).toBeCloseTo(apart(plain), 9);
    expect(overlaps(moved)).toEqual([]);
    expect(overlaps(arrange(items, doc, { "F-9": { x: at(plain, "F-13").at[0], z: at(plain, "F-13").at[1] } }).placed)).toEqual([["F-9", "F-13"]]);
  });
});
