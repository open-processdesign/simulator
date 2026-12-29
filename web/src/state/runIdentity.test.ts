import { expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet, type Stream } from "@/opd/types";
import { freshness, runInput } from "./runIdentity";

const stream = (id: string, from: string, to: string): Stream =>
  ({ id, from: { unit: from, port: "out" }, to: { unit: to, port: "in" } });
const line: Flowsheet = {
  ...emptyFlowsheet("Heat a feed"),
  components: [{ id: "water", name: "Water" }],
  units: [{ id: "F", type: "feed" }, { id: "P", type: "pump" },
    { id: "H", type: "heater", specs: { duty: { value: 100000, unit: "W" } } }, { id: "T", type: "product" }],
  streams: [stream("S1", "F", "P"), stream("S2", "P", "H"), stream("S3", "H", "T")],
};

const heat = (doc: Flowsheet): Flowsheet => ({
  ...doc, units: doc.units.map((u) => u.id === "H" ? { ...u, specs: { duty: { value: 200000, unit: "W" } } } : u),
});

it("marks just the heater and its downstream dependencies on a duty edit (V02)", () => {
  expect(freshness(line, heat(line))).toEqual({ units: new Set(["H", "T"]), streams: new Set(["S3"]), status: "partial" });
});

it("follows a recycle into upstream equipment and preserves the independent inlet", () => {
  const doc = { ...line, streams: [...line.streams, {
    ...stream("R", "H", "P"), from: { unit: "H", port: "return" }, to: { unit: "P", port: "recycle" },
  }] };
  expect(freshness(doc, heat(doc))).toEqual({
    units: new Set(["P", "H", "T"]), streams: new Set(["S2", "S3", "R"]), status: "partial",
  });
});

it("follows a design specification across branches and then follows stream references", () => {
  const doc: Flowsheet = {
    ...line,
    units: [...line.units, { id: "H2", type: "heater" }, { id: "H3", type: "heater", options: { energy_source: "S4" } }],
    streams: [...line.streams, stream("S4", "H2", "T")],
    study: { adjust: [{
      variable: { kind: "unit", id: "H2", field: "duty" }, observe: { kind: "stream", id: "S3", field: "temperature" },
      target: { value: 350, unit: "K" }, lower: 0, upper: 200000,
    }] },
  };
  const marks = freshness(doc, heat(doc));
  expect(marks.units).toEqual(new Set(["H", "T", "H2", "H3"]));
  expect(marks.streams).toEqual(new Set(["S3", "S4"]));
});

it("marks everything after a component or global method edit", () => {
  for (const doc of [{ ...line, components: [] }, { ...line, thermo: { package: "SRK" as const } }]) {
    expect(freshness(line, doc)).toEqual({
      units: new Set(["F", "P", "H", "T"]), streams: new Set(["S1", "S2", "S3"]), status: "stale",
    });
  }
});

it("keeps the same physical input after display and label changes", () => {
  const displayed: Flowsheet = {
    ...line, name: "New title", description: "Notes on the process",
    units: line.units.map((u) => ({ ...u, label: "New unit label" })),
    streams: line.streams.map((s) => ({ ...s, label: "New stream label" })),
    layout: { P: { x: 100, y: 100 } },
    drawing: { notes: [{ id: "N", kind: "note", at: { x: 0, y: 0 }, text: "A note" }], layers: { pipes: { hidden: true } } },
  };
  expect(runInput(displayed)).toBe(runInput(line));
  expect(freshness(line, displayed).status).toBe("solved");
});
