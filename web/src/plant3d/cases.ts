import type { PlantItem } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import fixture from "./examples.fixture.json";
import { drawn } from "./model";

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
