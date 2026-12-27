import { expect, it } from "vitest";
import { EXAMPLES } from "@/examples";
import type { RunResults } from "@/state/RunProvider";
import { keyOf, outputOptions } from "./study";

it("offers calculated totals and outlet-specific choices only on solved outlets", () => {
  const doc = EXAMPLES.find(e => e.file === "flash-drum.opd.json")!.doc;
  const outlet = doc.streams.find(s => doc.units.some(u => u.type === "product" && u.id === s.to.unit))!;
  const results = { streams: { [outlet.id]: {} }, units: {} } as RunResults;
  const keys = outputOptions(doc, results).map(o => keyOf(o.variable));
  expect(keys).toContain("plant|economics|npv");
  expect(keys).toContain("plant|utilities|power");
  expect(keys).toContain("plant|footprint|product_mass");
  expect(keys.filter(k => k.endsWith("|waste_mass"))).toEqual([`stream|${outlet.id}|waste_mass`]);
  expect(keys.filter(k => k.includes("|recovery."))).toEqual(doc.components.map(c => `stream|${outlet.id}|recovery.${c.id}`));
});
