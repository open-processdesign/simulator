import { describe, expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { copyUnits, pasteUnits } from "./clipboard";
import type { FlowsheetAction } from "./flowsheet";
import { historyReducer, startHistory, type History } from "./history";

const doc: Flowsheet = {
  ...emptyFlowsheet("x"),
  components: [{ id: "benzene", name: "benzene" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash", specs: { pressure: { value: 1e5, unit: "Pa" } } }, { id: "PROD-1", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" }, state: { mole_fractions: { benzene: 1 } } },
    { id: "S2", from: { unit: "F-1", port: "vapor" }, to: { unit: "PROD-1", port: "in" } }],
  layout: { "FEED-1": { x: 0, y: 0 }, "F-1": { x: 100, y: 0, symbol: "horizontal" }, "PROD-1": { x: 200, y: 0 } },
};
const edit = (state: History, group: number, ...actions: FlowsheetAction[]) =>
  actions.reduce((s, action) => historyReducer(s, { type: "edit", action, group }), state);

describe("undo and redo (T142A)", () => {
  it("undoes the edits of one event together and redoes them", () => {
    let h = edit(startHistory(doc), 1, { type: "set_name", name: "y" });
    h = edit(h, 2, { type: "remove_stream", id: "S1" }, { type: "remove_stream", id: "S2" }, { type: "remove_unit", id: "F-1" });
    const after = h.doc;
    h = historyReducer(h, { type: "undo" });
    expect(h.doc).toEqual({ ...doc, name: "y" });
    expect(historyReducer(h, { type: "redo" }).doc).toBe(after);
    h = historyReducer(h, { type: "undo" });
    expect(h.doc).toBe(doc);
    expect(historyReducer(h, { type: "undo" })).toBe(h);
  });

  it("drops the later versions after a new edit, ignores empty edits and starts over with another process", () => {
    let h = historyReducer(edit(startHistory(doc), 1, { type: "set_name", name: "y" }), { type: "undo" });
    expect(edit(h, 2, { type: "set_name", name: "x" })).toBe(h);
    h = edit(h, 3, { type: "set_name", name: "z" });
    expect(historyReducer(h, { type: "redo" })).toBe(h);
    h = edit(h, 4, { type: "replace", doc: emptyFlowsheet("other") });
    expect(historyReducer(h, { type: "undo" }).doc.name).toBe("other");
  });
});

describe("copy and paste (T142A)", () => {
  it("copies inputs, drawing and the streams between the copied units", () => {
    const { doc: next, ids } = pasteUnits(doc, copyUnits(doc, ["FEED-1", "F-1"])!, 40);
    expect(ids).toEqual(["FEED-2", "F-2"]);
    expect(next.units[4]).toEqual({ ...doc.units[1], id: "F-2" });
    expect(next.layout!["F-2"]).toEqual({ x: 140, y: 40, symbol: "horizontal" });
    expect(next.streams.slice(2)).toEqual([{ ...doc.streams[0], id: "S3", from: { unit: "FEED-2", port: "out" }, to: { unit: "F-2", port: "in" } }]);
    expect(copyUnits(doc, ["nope"])).toBeNull();
  });

  it("leaves out components that the other process does not have", () => {
    const { doc: next } = pasteUnits(emptyFlowsheet("other"), copyUnits(doc, ["FEED-1", "F-1"])!, 0);
    expect(next.streams[0].state).toEqual({ mole_fractions: {} });
  });
});
