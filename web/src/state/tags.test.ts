import { describe, expect, it } from "vitest";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { addInstrument, EMPTY_PID } from "@/pid/model";
import { flowsheetReducer } from "./flowsheet";
import { DEFAULT_SCHEME, mappingProblem, renumber, retag, tagProblem } from "./tags";

const hda = () => structuredClone(EXAMPLES.find((e) => e.file === "hda-benzene-plant-template.opd.json")!.doc) as Flowsheet;

describe("tags (T273)", () => {
  it("renames a unit everywhere it is named", () => {
    const doc = { ...hda(), economics: { costed_unit_ids: ["R-101", "P-101"] },
      study: { formulas: [{ id: "f", expression: "x", variables: { x: { kind: "unit" as const, id: "R-101", field: "duty" } } }] },
      safety: { alarms: { rows: [{ node: { kind: "unit" as const, id: "R-101" }, variable: "duty", unit: "W", limits: {} },
        { node: { kind: "stream" as const, id: "S1" }, variable: "temperature", unit: "K", limits: {} }] } } };
    const next = retag(doc, { "R-101": "R-201" });
    expect(next.units.map((u) => u.id)).toContain("R-201");
    expect(next.units.map((u) => u.id)).not.toContain("R-101");
    expect(next.streams.filter((s) => s.from.unit === "R-201" || s.to.unit === "R-201")).toHaveLength(
      doc.streams.filter((s) => s.from.unit === "R-101" || s.to.unit === "R-101").length);
    expect(next.layout!["R-201"]).toEqual(doc.layout!["R-101"]);
    expect(next.layout!["R-101"]).toBeUndefined();
    expect(next.economics!.costed_unit_ids).toEqual(["R-201", "P-101"]);
    expect(next.study!.formulas![0].variables!.x.id).toBe("R-201");
    expect(next.safety!.alarms!.rows.map((row) => row.node.id)).toEqual(["R-201", "S1"]);
  });

  it("swaps two tags at once and refuses collisions and bad ids", () => {
    const doc = hda();
    const swapped = retag(doc, { "P-101": "R-101", "R-101": "P-101" });
    expect(swapped.units.find((u) => u.id === "P-101")!.type).toBe(doc.units.find((u) => u.id === "R-101")!.type);
    expect(retag(doc, { "P-101": "R-101" })).toBe(doc);
    expect(mappingProblem(doc, { "P-101": "R-101" })).toBe("taken");
    expect(tagProblem(doc, "P-101", "1-bad")).toBe("invalid");
    expect(tagProblem(doc, "P-101", "R-101")).toBe("taken");
    expect(tagProblem(doc, "P-101", "P-101")).toBeNull();
    expect(tagProblem({ ...doc, assignment: { title: "a", inputs: [], targets: [] } }, "P-101", "P-9")).toBe("locked");
  });

  it("keeps the instruments of a renamed unit", () => {
    const { units: [unit], ...rest } = hda();
    const { pid } = addInstrument(EMPTY_PID, { kind: "unit", id: unit.id }, "P", "I");
    const doc = { ...rest, units: [unit, ...hda().units.slice(1)], pid };
    const next = flowsheetReducer(doc, { type: "retag", mapping: { [unit.id]: "X-900" } });
    expect(next.pid!.instruments[0].measures).toEqual({ kind: "unit", id: "X-900" });
  });

  it("renumbers by prefix in drawing order, keeping chosen types", () => {
    const doc = hda();
    const mapping = renumber(doc, { ...DEFAULT_SCHEME, start: 101, keep: ["feed", "product"] });
    expect(mappingProblem(doc, mapping)).toBeNull();
    const next = flowsheetReducer(doc, { type: "retag", mapping });
    const feeds = doc.units.filter((u) => u.type === "feed").map((u) => u.id);
    expect(next.units.filter((u) => u.type === "feed").map((u) => u.id)).toEqual(feeds);
    const mixers = next.units.filter((u) => u.type === "mixer").map((u) => u.id);
    expect([...mixers].sort()).toEqual(mixers.map((_, k) => `M-${101 + k}`).sort());
    // The left-most mixer on the drawing gets the first number.
    const byX = doc.units.filter((u) => u.type === "mixer").sort((a, b) => doc.layout![a.id].x - doc.layout![b.id].x);
    expect(mapping[byX[0].id]).toBe("M-101");
    expect(new Set(next.units.map((u) => u.id)).size).toBe(doc.units.length);
  });

  it("pads numbers and takes own prefixes", () => {
    const doc = hda();
    const mapping = renumber(doc, { ...DEFAULT_SCHEME, digits: 3, separator: "", prefixes: { mixer: "MX" }, order: "file" });
    const first = doc.units.find((u) => u.type === "mixer")!;
    expect(mapping[first.id]).toBe("MX001");
  });
});
