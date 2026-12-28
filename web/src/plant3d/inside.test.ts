import { describe, expect, it } from "vitest";
import type { PlantDimension } from "@/engine/bootstrap";
import { merge } from "./build";
import { bundle, insideOf } from "./inside";
import type { Drawn } from "./model";
import { shapeOf } from "./shapes";

const dim = (value: number, source: PlantDimension["source"] = "calculated", unit = "m"): PlantDimension => ({ value, unit, source, basis: "result" });
const column = (more: Record<string, PlantDimension>, packed = false): Drawn => ({ id: "T", unit: "T", shape: "column", count: 1, packed, dimensions: { diameter: dim(1.4), height: dim(13), active_height: dim(9), ...more } });
const exchanger = (tubes: PlantDimension): Drawn => ({ id: "E", unit: "E", shape: "exchanger", count: 1, dimensions: { diameter: dim(0.489), length: dim(4.88), tubes } });
const discs = (item: Drawn) => insideOf(item)!.solids.filter((s) => s.kind === "cylinder");

describe("inside (T1549)", () => {
  it("draws the calculated trays, within the active height", () => {
    const item = column({ trays: dim(15, "calculated", "1") }), inside = insideOf(item)!, shell = shapeOf(item).solids.find((s) => s.size[2] === 13)!;
    expect(inside).toMatchObject({ what: "trays", count: 15, drawn: 15, source: "calculated" });
    expect(discs(item).length).toBe(15);
    for (const s of inside.solids) expect(Math.abs(s.at[1] - shell.at[1])).toBeLessThan(4.6);
  });

  it("marks stages and assumed trays as schematic, and packs a packed column", () => {
    expect(insideOf(column({ stages: dim(10, "entered", "1") }))).toMatchObject({ count: 10, source: "schematic" });
    expect(insideOf(column({}))).toMatchObject({ count: 15, source: "schematic" });
    expect(insideOf(column({ stages: dim(10, "entered", "1") }, true))).toEqual({ solids: expect.any(Array) });
    expect(discs(column({}, true)).length).toBe(2);
  });

  it("draws every tube of the geometry inside the shell, and says when there are too many", () => {
    const item = exchanger(dim(160, "entered", "1")), inside = insideOf(item)!, [shell] = shapeOf(item).solids;
    expect(inside).toMatchObject({ what: "tubes", count: 160, drawn: 160, source: "entered" });
    for (const s of inside.solids) expect(Math.hypot(s.at[1] - shell.at[1], s.at[2]) + s.size[0]).toBeLessThan(0.489 / 2);
    expect(insideOf(exchanger(dim(5000, "schematic", "1")), 100)).toMatchObject({ count: 5000, drawn: 100, source: "schematic" });
    expect(new Set(bundle(500, 1).at.map(String)).size).toBe(500);
  });

  it("cuts the front half off a shell", () => {
    const { faces, edges } = merge(shapeOf(column({})).solids.filter((s) => s.tone === "body"), 32, true);
    faces.computeBoundingBox();
    expect(faces.boundingBox!.max.z).toBeLessThan(1e-6);
    expect(faces.boundingBox!.min.z).toBeCloseTo(-0.7, 2);
    edges.dispose();
  });

  it("has nothing to show in a pump", () => expect(insideOf({ ...exchanger(dim(1)), shape: "pump" })).toBeNull());
});
