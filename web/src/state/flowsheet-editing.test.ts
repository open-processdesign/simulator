import { describe, expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { canConnect, flowsheetReducer as r, nextId } from "./flowsheet";
import { copyUnits, pasteUnits } from "./clipboard";
import { detachedFeedState } from "./feedState";
import { historyReducer, startHistory } from "./history";
import { freshness, runInput } from "./runIdentity";

function build(): Flowsheet {
  let doc = emptyFlowsheet("x");
  doc = r(doc, { type: "add_unit", unitType: "feed", x: 0, y: 0 });
  doc = r(doc, { type: "add_unit", unitType: "flash", x: 200, y: 0 });
  doc = r(doc, { type: "add_unit", unitType: "product", x: 400, y: -50 });
  doc = r(doc, { type: "add_unit", unitType: "product", x: 400, y: 50 });
  return doc;
}

describe("flowsheet editing", () => {
  it("reconnects the same stream, invalidates affected results, and undoes the whole edit", () => {
    const doc: Flowsheet = {
      ...emptyFlowsheet("Reconnect"),
      units: [{ id: "Feed", type: "feed" }, ...["Old", "New", "Other"].map(id => ({ id, type: "product" })),
        { id: "Other feed", type: "feed" }],
      streams: [
        { id: "S1", from: { unit: "Feed", port: "out" }, to: { unit: "Old", port: "in" }, label: "Material" },
        { id: "S2", from: { unit: "Other feed", port: "out" }, to: { unit: "Other", port: "in" } },
      ],
    };
    const reconnect = (unit: string, port: string) => ({ type: "reconnect", id: "S1", end: "to", port: { unit, port } } as const);
    expect(r(doc, reconnect("New", "out"))).toBe(doc);
    expect(r(doc, reconnect("Other", "in"))).toBe(doc);
    const changed = historyReducer(startHistory(doc), { type: "edit", group: 1, action: reconnect("New", "in") });
    expect(changed.doc.streams).toEqual([{ ...doc.streams[0], to: { unit: "New", port: "in" } }, doc.streams[1]]);
    expect(changed.doc.streams[1]).toBe(doc.streams[1]);
    expect(freshness(doc, changed.doc).streams).toEqual(new Set(["S1"]));
    expect(freshness(doc, changed.doc).units).toEqual(new Set(["Feed", "Old", "New"]));
    expect(historyReducer(changed, { type: "undo" }).doc).toBe(doc);
    expect(runInput(r(doc, { type: "move_unit", id: "Feed", x: 1, y: 2 }))).toEqual(runInput(doc));
  });
  it("moves a saved feed state with the line and restores it on deletion, undo and redo", () => {
    const from = { unit: "FEED-1", port: "out" }, to = { unit: "PROD-1", port: "in" };
    const state = { vapor_fraction: { value: 0, unit: "1" }, mole_fractions: { water: 1 } };
    const before = r(build(), { type: "set_feed_state", id: from.unit, state });
    const reopened = JSON.parse(JSON.stringify(before)) as Flowsheet;
    const history = historyReducer(startHistory(reopened), { type: "edit", group: 0, action: { type: "connect", from, to } });
    expect(history.doc.streams[0].state).toEqual(state);
    expect(detachedFeedState(history.doc.units[0])).toBeUndefined();
    const undone = historyReducer(history, { type: "undo" });
    expect(undone.doc).toEqual(reopened);
    expect(historyReducer(undone, { type: "redo" }).doc).toEqual(history.doc);
    expect(r(history.doc, { type: "remove_stream", id: "S1" })).toEqual(reopened);
    const removed = r(history.doc, { type: "remove_unit", id: to.unit });
    expect(detachedFeedState(removed.units[0])).toEqual(state);
    const added = r(removed, { type: "add_unit", unitType: "product", x: 100, y: 100, after: from });
    expect(added.streams[0].state).toEqual(state);
    expect(detachedFeedState(added.units[0])).toBeUndefined();
  });

  it("copies a connected feed by itself and drops absent components on paste and process removal", () => {
    const water = { id: "water", name: "water", cas: "7732-18-5" };
    const ethanol = { id: "ethanol", name: "ethanol", cas: "64-17-5" };
    const from = { unit: "FEED-1", port: "out" }, to = { unit: "PROD-1", port: "in" };
    const state = { mole_fractions: { ethanol: 0.1, water: 0.9 } };
    const connected = r(r({ ...build(), components: [water, ethanol] }, { type: "connect", from, to }),
      { type: "set_feed_state", id: from.unit, state });
    const destination = { ...emptyFlowsheet("destination"), components: [
      { ...water, id: "h2o" }, { id: "ethanol", name: "methanol", cas: "67-56-1" },
    ] };
    const alone = pasteUnits(destination, copyUnits(connected, [from.unit])!, 0).doc;
    expect(detachedFeedState(alone.units[0])?.mole_fractions).toEqual({ h2o: 0.9 });
    const together = pasteUnits(destination, copyUnits(connected, [from.unit, to.unit])!, 0).doc;
    expect(together.streams[0].state?.mole_fractions).toEqual({ h2o: 0.9 });
    const detached = r(connected, { type: "remove_stream", id: "S1" });
    expect(detachedFeedState(r(detached, { type: "remove_component", id: "ethanol" }).units[0])?.mole_fractions).toEqual({ water: 0.9 });
  });

  it("adds units with readable ids and layout", () => {
    const doc = build();
    expect(doc.units.map((u) => u.id)).toEqual(["FEED-1", "F-1", "PROD-1", "PROD-2"]);
    expect(doc.layout?.["F-1"]).toEqual({ x: 200, y: 0 });
    expect(r(doc, { type: "add_unit", unitType: "nope", x: 0, y: 0 })).toBe(doc);
  });

  it("writes the roughness of commercial steel for a new pipe and leaves a saved one alone (T1262)", () => {
    const saved: Flowsheet = { ...emptyFlowsheet("x"), units: [{ id: "L-1", type: "pipe", specs: { pipe_length: { value: 10, unit: "m" } } }] };
    const doc = r(r(saved, { type: "add_unit", unitType: "pipe", x: 0, y: 0 }), { type: "add_unit", unitType: "line_manifold", x: 0, y: 0 });
    expect(doc.units[0]).toBe(saved.units[0]);
    expect(doc.units[1]).toEqual({ id: "L-2", type: "pipe", specs: { pipe_roughness: { value: 4.6e-5, unit: "m" } } });
    expect(doc.units[2].specs).toEqual({ line_roughness: { value: 4.6e-5, unit: "m" } });
    expect(r(saved, { type: "add_unit", unitType: "pump", x: 0, y: 0 }).units[1]).toEqual({ id: "P-1", type: "pump" });
  });

  it("connects outlet → inlet once per port and names streams S1, S2, …", () => {
    let doc = build();
    doc = r(doc, { type: "connect", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } });
    doc = r(doc, { type: "connect", from: { unit: "F-1", port: "vapor" }, to: { unit: "PROD-1", port: "in" } });
    expect(doc.streams.map((s) => s.id)).toEqual(["S1", "S2"]);
    // Port already used, wrong direction, same unit, unknown port: all refused.
    expect(canConnect(doc, { unit: "F-1", port: "vapor" }, { unit: "PROD-2", port: "in" })).toBe(false);
    expect(canConnect(doc, { unit: "PROD-2", port: "in" }, { unit: "F-1", port: "in" })).toBe(false);
    expect(canConnect(doc, { unit: "F-1", port: "liquid" }, { unit: "F-1", port: "in" })).toBe(false);
    expect(canConnect(doc, { unit: "F-1", port: "bottom" }, { unit: "PROD-2", port: "in" })).toBe(false);
    expect(canConnect(doc, { unit: "F-1", port: "liquid" }, { unit: "PROD-2", port: "in" })).toBe(true);
  });

  it("removing a unit removes its streams and position", () => {
    let doc = build();
    doc = r(doc, { type: "connect", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } });
    doc = r(doc, { type: "remove_unit", id: "F-1" });
    expect(doc.units.map((u) => u.id)).toEqual(["FEED-1", "PROD-1", "PROD-2"]);
    expect(doc.streams).toEqual([]);
    expect(doc.layout?.["F-1"]).toBeUndefined();
  });

  it("keeps the chosen symbol and colour when a unit moves, and clears them", () => {
    let doc = r(build(), { type: "set_look", id: "F-1", symbol: "horizontal", color: "#8040c0" });
    const at = doc.layout!["F-1"];
    doc = r(doc, { type: "move_unit", id: "F-1", x: at.x + 5, y: at.y });
    expect(doc.layout!["F-1"]).toEqual({ x: at.x + 5, y: at.y, symbol: "horizontal", color: "#8040c0" });
    doc = r(doc, { type: "set_look", id: "F-1", symbol: null, color: null });
    expect(doc.layout!["F-1"]).toEqual({ x: at.x + 5, y: at.y });
    expect(r(doc, { type: "set_look", id: "nope", symbol: "x" })).toBe(doc);
    // A unit that was never moved stays where it is drawn.
    const { layout: _none, ...bare } = doc;
    expect(r(bare, { type: "set_look", id: bare.units[1].id, symbol: "x" }).layout).toEqual({ [bare.units[1].id]: { x: 240, y: 120, symbol: "x" } });
  });

  it("sets exclusive specs, labels and feed state", () => {
    let doc = build();
    doc = r(doc, { type: "set_spec", id: "F-1", name: "temperature", quantity: { value: 368.15, unit: "K" } });
    doc = r(doc, { type: "set_spec", id: "F-1", name: "duty", quantity: { value: 0, unit: "W" }, exclusive: ["temperature", "vapor_fraction"] });
    expect(doc.units[1].specs).toEqual({ duty: { value: 0, unit: "W" } });
    doc = r(doc, { type: "set_spec", id: "F-1", name: "duty", quantity: null });
    expect(doc.units[1].specs).toEqual({});
    doc = r(doc, { type: "set_label", id: "F-1", label: "  Flash drum " });
    expect(doc.units[1].label).toBe("Flash drum");
    doc = r(doc, { type: "set_label", id: "F-1", label: "" });
    expect(doc.units[1].label).toBeUndefined();

    doc = r(doc, { type: "connect", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } });
    doc = r(doc, { type: "set_stream_state", id: "S1", field: "temperature", quantity: { value: 350, unit: "K" } });
    doc = r(doc, { type: "set_stream_state", id: "S1", field: "vapor_fraction", quantity: { value: 0, unit: "1" }, exclusive: ["temperature"] });
    doc = r(doc, { type: "set_composition", id: "S1", fractions: { a: 0.5, b: 0.5 } });
    expect(doc.streams[0].state).toEqual({ vapor_fraction: { value: 0, unit: "1" }, mole_fractions: { a: 0.5, b: 0.5 } });
  });

  it("nextId fills gaps", () => {
    expect(nextId("F", ["F-1", "F-3"])).toBe("F-2");
    expect(nextId("S", ["S1"], "")).toBe("S2");
  });
});
