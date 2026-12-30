import { beforeAll, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import type { RunIdentity } from "@/state/runIdentity";
import { cellsFor, fieldsFor, initialView, readView, tableSelection, tableTsv, type TableView } from "./tableSelection";

beforeAll(async () => { await i18n.changeLanguage("en"); });
const doc = { ...emptyFlowsheet("View"), components: [{ id: "water", name: "Water" }],
  units: [{ id: "H", type: "heater" }], streams: ["S1", "S2"].map(id => ({
    id, label: id === "S1" ? "Feed" : "Return", from: { unit: "H", port: "out" }, to: { unit: "P", port: "in" },
  })) };
const state = (value: number, vf: number) => ({
  temperature: { value, unit: "K" }, vapor_fraction: { value: vf, unit: "1" },
  mass_flow: { value: 1, unit: "kg/s" }, molar_flow: { value: 2, unit: "mol/s" },
  mass_fractions: { water: 0.55 }, mole_fractions: { water: 0.4 },
});
const results: RunResults = { engine: "test", engine_version: "1", converged: true,
  units: { H: { duty: { value: -1234.567, unit: "W" } } }, streams: { S1: state(273.15, 0), S2: state(300, 0.5) } };
const run: RunIdentity = { scope: "full", id: 2, document: "d", revision: 0, state: "succeeded", method: "PR", basis: "SI", startedAt: "" };
const view: TableView = { ...initialView("streams", results, "METRIC"), fields: ["temperature", "flow", "fraction/water"],
  ids: ["S2", "S1"], basis: "mass", digits: 2 };
const build = (v: TableView, current: RunResults | null = results, identity = run) =>
  tableSelection(doc, current, identity, v, fieldsFor(doc, results, v, i18n.t));

it("restores order, conversion, basis and precision for exactly the visible headed TSV", () => {
  const restored = readView(JSON.stringify(view))!;
  expect(restored).toEqual(view);
  const table = build(restored);
  expect(table.records.map(r => r.id)).toEqual(["S2", "S1"]);
  expect(table.records[0].values[0]).toBeCloseTo(26.85);
  expect(tableTsv(table, "en", "Stream")).toBe("Stream\tTemperature [°C]\tMass flow [kg/h]\tw Water [–]\nS2\t26.85\t3600.00\t0.55\nS1\t0.00\t3600.00\t0.55");
  expect(cellsFor(build({ ...view, transpose: true, sort: "temperature" }), "tr", "Akım")[1]).toEqual(["Temperature [°C]", "0,00", "26,85"]);
  expect(build({ ...view, filter: "feed", basis: "molar" }).records[0].values).toEqual([0, 7.2, 0.4]);
  expect(readView("null")).toBeNull();
  expect(readView(JSON.stringify({ ...view, digits: 900 }))).toBeNull();
});

it("refuses unavailable phase, stale, missing and mixed sources", () => {
  const partial = { ...results, streams: { S1: results.streams.S1 } };
  const scoped = { ...run, scope: { units: ["H"], inlets: [], streams: ["S2", "S3"], outlets: ["S2", "S3"], recycles: [], runId: 1 } };
  const cases = [build({ ...view, phase: "liquid" }), build(view, partial), build({ ...view, fields: ["pressure"] }),
    build(view, results, scoped), build(view, null)];
  expect(cases.map(t => t.reason)).toEqual(["phaseMissing", "stale", "missing", "mixed", "stale"]);
  expect(cases.map(t => t.sourceReason)).toEqual(["phaseMissing", "stale", null, "mixed", "stale"]);
  for (const table of cases) expect(tableTsv(table, "en", "Stream")).toBeNull();
  expect(build({ ...view, ids: ["S1"], phase: "liquid" }, partial, scoped).runId).toBe(1);
});

it("keeps signed unrounded equipment values for later export", () => {
  const table = build({ ...initialView("units", results, "METRIC"), digits: 2 });
  expect(table.records[0].values).toEqual([-1.234567]);
  expect(tableTsv(table, "en", "Unit")).toBe("Unit\tDuty [kW]\nH\t-1.23");
});

it("keeps the run IDs of earlier scoped values", () => {
  const scoped = {
    ...run, id: 3, scope: {
      units: ["H"], inlets: [], streams: ["S3"], outlets: ["S3"], recycles: [], runId: 1,
      sources: { units: {}, streams: { S2: 2 } },
    },
  };
  expect(build({ ...view, ids: ["S1", "S2"] }, results, scoped).reason).toBe("mixed");
  expect(build({ ...view, ids: ["S2"] }, results, scoped).runId).toBe(2);
});
