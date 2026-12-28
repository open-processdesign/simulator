import { describe, expect, it } from "vitest";
import type { PlantDimension } from "@/engine/bootstrap";
import engine from "../../../engine/opd_engine/plant_dimensions.py?raw";
import { merge } from "./build";
import { EQUIPMENT } from "./equipment";
import type { Drawn } from "./model";
import { DRAWINGS, shapeOf, SIDE_BY_SIDE } from "./shapes";
import { VESSELS } from "./vessels";

const dim = (value: number): PlantDimension => ({ value, unit: "m", source: "calculated", basis: "result" });
export const itemOf = (shape: string, dimensions: Record<string, number>, count = 1): Drawn =>
  ({ id: "X", unit: "X", shape, count, dimensions: Object.fromEntries(Object.entries(dimensions).map(([k, v]) => [k, dim(v)])) });

const STANDING = ["vertical_vessel", "column", "reactor", "tubular_reactor", "bed", "stirred_tank"];
const SIZES: Record<string, number>[] = [{}, { diameter: 0.016, height: 0.15 }, { diameter: 5, height: 4 }, { diameter: 2, height: 45 }, { diameter: 0.4, length: 5 }];
/** The usual proportions of the other equipment, from a laboratory to a large plant. */
const SCALED = [0.03, 1, 5].map((k): Record<string, number> => ({ diameter: 0.8 * k, length: 3 * k, width: 1.2 * k, height: 1.5 * k }));
const CASES = [...Object.keys(VESSELS).flatMap((shape) => SIZES.map((dims) => ({ shape, dims }))), ...Object.keys(EQUIPMENT).flatMap((shape) => [{}, ...SCALED].map((dims) => ({ shape, dims })))];

/** The table of the engine, read from its source: kind of unit and shape. */
const SHAPES = [...engine.slice(engine.indexOf("SHAPES: dict"), engine.indexOf("NEUTRAL =")).matchAll(/\("([a-z_]+)", \{"/g)].map((m) => m[1]);

describe("shapes (T1543, T1544)", () => {
  it("has a drawing for every shape that the engine names; only the multi-stream exchanger is a neutral box", () => {
    expect(SHAPES.length).toBeGreaterThan(25);
    expect([...new Set(SHAPES)].filter((s) => !(s in DRAWINGS))).toEqual(["box"]);
  });

  it.each(["exchanger", "kettle", "drum", "filter", "centrifuge"])("%s: the main body has the dimensions of the table", (shape) => {
    expect(shapeOf(itemOf(shape, { diameter: 0.9, length: 4.4 })).solids.some((s) => s.tone === "body" && s.axis === "x" && s.size[0] === 0.45 && s.size[2] === 4.4)).toBe(true);
  });

  it("shortens a long pipe and leaves a gap", () => {
    const { solids, footprint } = shapeOf(itemOf("pipe", { diameter: 0.2, length: 900 }));
    expect(footprint[0]).toBeLessThan(13);
    expect(solids.filter((s) => s.tone === "body").length).toBe(2);
  });

  it.each(STANDING)("%s: the straight shell has the dimensions of the table", (shape) => {
    const shell = shapeOf(itemOf(shape, { diameter: 1.7, height: 6.3 })).solids.find((s) => s.kind === "cylinder" && s.tone === "body" && s.size[2] === 6.3)!;
    expect(shell.size).toEqual([0.85, 0.85, 6.3]);
  });

  it("a lying vessel keeps diameter and length", () => {
    expect(shapeOf(itemOf("horizontal_vessel", { diameter: 1.7, length: 6.3 })).solids[0]).toMatchObject({ axis: "x", size: [0.85, 0.85, 6.3] });
  });

  it("evaporator and crystalliser are as wide and as high as the table says, without head and legs", () => {
    for (const shape of ["evaporator", "crystallizer"]) {
      const body = shapeOf(itemOf(shape, { diameter: 2, height: 5 })).solids.filter((s) => s.kind === "cylinder" && s.size[2] > 0.2 && s.tone !== "frame");
      const ends = body.flatMap((s) => [s.at[1] - s.size[2] / 2, s.at[1] + s.size[2] / 2]);
      expect(Math.max(...ends) - Math.min(...ends)).toBeCloseTo(5, 9);
      expect(Math.max(...body.flatMap((s) => s.size.slice(0, 2)))).toBe(1);
    }
  });

  it.each(CASES)("$shape $dims stands on the ground and within its place", ({ shape, dims }) => {
    const { solids, footprint, height } = shapeOf(itemOf(shape, dims));
    const { faces, edges, tones } = merge(solids, 16);
    faces.computeBoundingBox();
    const { min, max } = faces.boundingBox!, slack = 1e-6 + 0.02 * Math.max(...footprint);
    expect(min.y).toBeGreaterThan(-1e-6);
    expect(max.y).toBeLessThanOrEqual(height * 1.01 + 1e-6);
    expect(Math.max(max.x, -min.x)).toBeLessThanOrEqual(footprint[0] / 2 + slack);
    expect(Math.max(max.z, -min.z)).toBeLessThanOrEqual(footprint[1] / 2 + slack);
    expect([...faces.getAttribute("position").array].every(Number.isFinite)).toBe(true);
    expect(tones.length).toBe(faces.getAttribute("position").count);
    edges.dispose();
  });

  it("draws equal items side by side, a few at most", () => {
    const one = shapeOf(itemOf("column", { diameter: 1, height: 10 }));
    const many = shapeOf(itemOf("column", { diameter: 1, height: 10 }, 40));
    expect(many.solids.length).toBe(SIDE_BY_SIDE * one.solids.length);
    expect(many.footprint[1]).toBeGreaterThan(SIDE_BY_SIDE * one.footprint[1]);
  });
});
