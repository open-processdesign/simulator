import { expect, it } from "vitest";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import type { Revision } from "@/state/revisions";
import { compareRuns } from "./runComparison";

const doc = flash as unknown as Flowsheet;
const [stream] = doc.streams;
const [unit] = doc.units;
const [first, second] = doc.components;
const time = "2026-12-30T10:00:00Z";
const make = (change: Partial<Revision> = {}): Revision => ({
  id: "run", document: "document", time, reason: "run", doc,
  run: { request: 1, session: "session", revision: 0, scope: "full", method: "PR", basis: "SI",
    engineVersion: "test", startedAt: time, durationMs: 1, status: "succeeded" },
  results: { units: { [unit.id]: { duty: { value: 0, unit: "W" } } }, streams: {
    [stream.id]: { temperature: { value: 300, unit: "K" }, pressure: { value: 100_000, unit: "Pa" },
      vapor_fraction: { value: 0, unit: "1" }, viscosity: { value: 0.002, unit: "Pa*s" }, molar_enthalpy: { value: -100, unit: "J/mol" },
      mole_fractions: { [first.id]: 0.25, [second.id]: 0.75 } },
  } },
  ...change,
});

it("converts reported units before differences and labels zero and degree percentages", () => {
  const a = make();
  const b = make();
  b.results!.units[unit.id].duty = { value: 2, unit: "kW" };
  b.results!.streams[stream.id].temperature = { value: 36.85, unit: "°C" };
  b.results!.streams[stream.id].pressure = { value: 2, unit: "bar" };
  b.results!.streams[stream.id].vapor_fraction = { value: 1, unit: "1" };
  const { rows } = compareRuns(a, b, "METRIC");
  const field = (key: string) => rows.find(r => r.field === key);
  expect(field("temperature")).toMatchObject({ a: { unit: "°C" }, delta: { unit: "K" }, percentReason: "degrees" });
  expect(field("temperature")?.delta?.value).toBeCloseTo(10);
  expect(field("pressure")).toMatchObject({ a: { value: 1, unit: "bar" }, b: { unit: "bar" }, delta: { unit: "bar" } });
  expect(field("pressure")?.b?.value).toBeCloseTo(2);
  expect(field("pressure")?.delta?.value).toBeCloseTo(1);
  expect(field("pressure")?.percent).toBeCloseTo(100);
  expect(field("duty")).toMatchObject({ delta: { value: 2, unit: "kW" }, percentReason: "zero" });
  expect(field("viscosity")).toMatchObject({ reason: "phase" });
  expect(field("viscosity")?.delta).toBeUndefined();
});

it("matches by stable component and equipment IDs, including same-label replacements", () => {
  const a = make();
  const b = make({ doc: { ...doc, components: [...doc.components].reverse(),
    units: [{ ...unit, id: "replacement" }, ...doc.units.slice(1)] } });
  b.results!.units = { replacement: { duty: { value: 42, unit: "W" } } };
  b.results!.streams[stream.id].mole_fractions = { [second.id]: 0.5, [first.id]: 0.5 };
  const { rows, differentComponents } = compareRuns(a, b, "SI");
  expect(differentComponents).toBe(false);
  expect(rows.find(r => r.component === first.id)).toMatchObject({ delta: { value: 0.25 }, percent: 100 });
  expect(rows.find(r => r.component === second.id)?.delta?.value).toBe(-0.25);
  expect(rows.find(r => r.id === unit.id)).toMatchObject({ reason: "only_a", changed: true });
  expect(rows.find(r => r.id === "replacement")).toMatchObject({ reason: "only_b", changed: true });
  expect(rows.find(r => r.field === "pressure")?.changed).toBe(false);
});

it("compares only shared scoped values and withholds incompatible deltas", () => {
  const a = make();
  const b = make({ doc: { ...doc, components: [first] },
    run: { ...make().run!, method: "SRK", scope: { units: [], streams: [stream.id], inlets: [], outlets: [], recycles: [] } } });
  // Deliberately pass an old unit overlay to verify that the comparator also enforces scope.
  const result = compareRuns(a, b, "SI");
  expect(result).toMatchObject({ differentScopes: true, differentMethods: true, differentComponents: true });
  expect(result.rows.find(r => r.id === unit.id)).toMatchObject({ reason: "outside_scope", b: undefined });
  expect(result.rows.find(r => r.field === "temperature")?.delta?.value).toBe(0);
  // Another property method is a reason to compare; only the zero point of enthalpy and entropy is not shared.
  expect(result.rows.find(r => r.component === first.id)?.reason).toBeUndefined();
  expect(result.rows.find(r => r.component === first.id)?.delta).toBeDefined();
  expect(result.rows.find(r => r.field === "molar_enthalpy")).toMatchObject({ reason: "method" });
  b.run!.method = a.run!.method;
  b.results!.streams[stream.id].pressure = { value: 200, unit: "kPag" };
  const sameMethod = compareRuns(a, b, "SI");
  expect(sameMethod.rows.find(r => r.field === "molar_enthalpy")).toMatchObject({ reason: "components" });
  expect(sameMethod.rows.find(r => r.field === "pressure")).toMatchObject({ reason: "quantity" });
});
