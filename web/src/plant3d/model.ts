import type { PlantDimension, PlantItem, PlantPart } from "@/engine/bootstrap";

export type Vec3 = [number, number, number];
export type Axis = "x" | "y" | "z";
/** What a surface is made of on the drawing; the palette gives each a colour. */
export type Tone = "body" | "trim" | "frame" | "inside" | "ground";

/**
 * One simple solid of a shape, in metres; y is up and the ground is y = 0. The geometry is our own, made of these alone (T1543).
 * - cylinder: size [radius at the lower end, radius at the upper end, length], around `at`, along `axis`
 * - dome: size [radius, depth], its flat side at `at`, towards +axis or, with `flip`, −axis
 * - box: size [x, y, z] around `at`
 * - ring: size [radius, thickness], around `axis`
 */
export interface Solid { kind: "cylinder" | "dome" | "box" | "ring"; at: Vec3; size: number[]; axis?: Axis; flip?: boolean; tone: Tone }

export interface Shape {
  solids: Solid[];
  /** Free space it needs on the ground, x and z, around its origin. */
  footprint: [number, number];
  height: number;
  /** Equal items side by side: the z of the one that the pipes are drawn to. */
  lane?: number;
}

/** Something to draw: a unit, or a part beside it such as a condenser. */
export interface Drawn { id: string; unit: string; role?: PlantPart["role"]; shape: string; count: number; packed?: boolean; dimensions: Record<string, PlantDimension> }
export interface Placed { item: Drawn; shape: Shape; at: [number, number]; turn: number }

/** Units and their parts, in the order of the flowsheet. */
export const drawn = (items: PlantItem[]): Drawn[] => items.flatMap(({ parts, unit, shape, count, packed, dimensions }) => [
  { id: unit, unit, shape, count, packed, dimensions },
  ...parts.map((p) => ({ id: `${unit}/${p.role}`, unit, role: p.role, shape: p.shape, count: p.count, dimensions: p.dimensions }))]);

export const size = (item: Pick<Drawn, "dimensions">, name: string): number | undefined => item.dimensions[name]?.value;
