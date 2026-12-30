import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { App } from "@/App";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { setCanvas } from "@/state/canvas";
import { copyUnits, pasteUnits } from "@/state/clipboard";
import { flowsheetReducer } from "@/state/flowsheet";
import { runInput } from "@/state/RunProvider";
import { retag } from "@/state/tags";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { renderWithApp } from "@/test/render";
import { loadContextMenu } from "@/views";
import { BLOCKS_KEY, asBlock, blockOf, blocks } from "./blocks";
import { dissolveSub, freePorts, makeSub, pathTo, portsOf, pruneSubs, sheetFor, sheetView, subOf } from "./model";

beforeAll(async () => { await loadContextMenu(); });

const at = (id: string, x: number) => [id, { x, y: 100 }];
const doc: Flowsheet = {
  ...emptyFlowsheet("Nested"),
  units: [{ id: "FEED-1", type: "feed" }, { id: "H-1", type: "heater" }, { id: "F-1", type: "flash" }, { id: "P-1", type: "pump" }, { id: "PROD-1", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "H-1", port: "in" } },
    { id: "S2", from: { unit: "H-1", port: "out" }, to: { unit: "F-1", port: "in" } },
    { id: "S3", from: { unit: "F-1", port: "liquid" }, to: { unit: "P-1", port: "in" } },
    { id: "S4", from: { unit: "P-1", port: "out" }, to: { unit: "PROD-1", port: "in" } },
  ],
  layout: Object.fromEntries([at("FEED-1", 0), at("H-1", 160), at("F-1", 320), at("P-1", 480), at("PROD-1", 640)]),
};
const place = (id: string) => doc.layout![id];
/** SUB-1 holds the heater and SUB-2, which holds the flash and the pump. */
const nested = () => {
  const outer = makeSub(doc, null, ["H-1", "F-1", "P-1"], [], "Section {{n}}", place)!.doc;
  return makeSub(outer, "SUB-1", ["F-1", "P-1"], [], "Section {{n}}", place)!.doc;
};

describe("subflowsheets (T275)", () => {
  it("draws a nested part as a block and keeps units and streams as they are", () => {
    const next = nested();
    expect(next.units).toEqual(doc.units);
    expect(next.streams).toEqual(doc.streams);
    expect(runInput(next)).toBe(runInput(doc)); // results stay valid
    expect(pathTo(next, "SUB-2").map((s) => s.name)).toEqual(["Section 1", "Section 2"]);
    const lines = (sheet: string | null) => sheetView(next, sheet).streams.map(({ stream, from, to }) => [stream.id, `${from.kind} ${from.id}`, `${to.kind} ${to.id}`, to.port]);
    expect(lines(null)).toEqual([["S1", "unit FEED-1", "sub SUB-1", "H-1:in"], ["S4", "sub SUB-1", "unit PROD-1", "in"]]);
    expect(lines("SUB-1")).toEqual([["S1", "outside FEED-1", "unit H-1", "in"], ["S2", "unit H-1", "sub SUB-2", "F-1:in"], ["S4", "sub SUB-2", "outside PROD-1", "in"]]);
    expect(lines("SUB-2").map(([id]) => id)).toEqual(["S2", "S3", "S4"]);
    expect([sheetFor(next, { kind: "unit", id: "P-1" }), sheetFor(next, { kind: "stream", id: "S2" }), sheetFor(next, { kind: "stream", id: "S4" })]).toEqual(["SUB-2", "SUB-1", null]);
  });

  it("keeps a port of the boundary open when its stream is deleted", () => {
    const next = flowsheetReducer(nested(), { type: "remove_stream", id: "S4" });
    expect(portsOf(next, "SUB-1")).toEqual([{ unit: "H-1", port: "in", side: "in", stream: "S1" }, { unit: "P-1", port: "out", side: "out" }]);
    expect(freePorts(next, "SUB-2")).toEqual([{ unit: "F-1", port: "vapor" }]);
  });

  it("gives everything back when a block is taken away or emptied", () => {
    const next = dissolveSub(nested(), "SUB-2");
    expect(next.subflowsheets!.map((s) => [s.id, s.units])).toEqual([["SUB-1", ["H-1", "F-1", "P-1"]]]);
    expect(dissolveSub(next, "SUB-1")).toEqual(doc);
    const less = ["F-1", "P-1"].reduce((d, id) => flowsheetReducer(d, { type: "remove_unit", id }), nested());
    expect(less.subflowsheets!.map((s) => s.id)).toEqual(["SUB-1"]);
    expect(pruneSubs({ ...less, units: [] }).subflowsheets).toBeUndefined();
  });

  it("follows new tags, new units and copies", () => {
    expect(retag(nested(), { "F-1": "V-9" }).subflowsheets![1]).toMatchObject({ units: ["V-9", "P-1"], ports: [{ unit: "V-9", port: "in" }, { unit: "P-1", port: "out" }] });
    const added = flowsheetReducer(nested(), { type: "add_unit", unitType: "pump", x: 0, y: 0, sheet: "SUB-2" });
    expect(subOf(added, "SUB-2")!.units).toEqual(["F-1", "P-1", "P-2"]);
    const copied = pasteUnits(nested(), copyUnits(nested(), [], ["SUB-1"])!, 40);
    expect(copied).toMatchObject({ ids: [], subs: ["SUB-3"] });
    expect(copied.doc.subflowsheets!.slice(2)).toMatchObject([{ id: "SUB-3", units: ["H-2"] }, { id: "SUB-4", parent: "SUB-3", units: ["F-2", "P-2"] }]);
    expect(copied.doc.streams).toHaveLength(6);
  });
});

describe("saved blocks (T276)", () => {
  const water = { id: "water", name: "water", cas: "7732-18-5" }, salt = { id: "own", name: "own" };
  const feed = { ...nested(), components: [{ ...water, id: "h2o" }, salt, { id: "unused", name: "unused", cas: "1-1-1" }],
    streams: doc.streams.map((s) => (s.id === "S3" ? { ...s, state: { mole_fractions: { h2o: 0.5, own: 0.5 } } } : s)) };

  it("keeps the units, the components they name and the boundary", () => {
    const block = blockOf(feed, "SUB-1")!;
    expect(block.units.map((u) => u.id)).toEqual(["H-1", "F-1", "P-1"]);
    expect(block.components.map((c) => c.id)).toEqual(["h2o", "own"]);
    expect(asBlock(block)).toEqual(block);
    expect(asBlock(doc)!.subflowsheets).toMatchObject([{ name: "Nested", units: doc.units.map((u) => u.id) }]);
    expect(asBlock(emptyFlowsheet("x"))).toBeNull();
  });

  it("goes into another process with its components matched by CAS number", () => {
    const other: Flowsheet = { ...emptyFlowsheet("Other"), components: [water, { id: "own", name: "another" }], units: [{ id: "F-1", type: "flash" }] };
    const next = flowsheetReducer(other, { type: "insert_block", block: blockOf(feed, "SUB-1")!, at: { x: 5, y: 6 }, sheet: null });
    expect(next.components.map((c) => c.id)).toEqual(["water", "own", "own_2"]);
    expect(next.units.map((u) => u.id)).toEqual(["F-1", "H-1", "F-2", "P-1"]);
    expect(next.streams.find((s) => s.state)!.state!.mole_fractions).toEqual({ water: 0.5, own_2: 0.5 });
    expect(next.subflowsheets).toMatchObject([{ id: "SUB-1", at: { x: 5, y: 6 } }, { id: "SUB-2", parent: "SUB-1" }]);
  });

  it("is saved from its pane and added again from the palette", async () => {
    localStorage.removeItem(BLOCKS_KEY);
    setWorkspace(DEFAULT_WORKSPACE); setCanvas({ sheet: null }); window.location.hash = "/flowsheet"; await i18n.changeLanguage("en");
    renderWithApp(<App />, nested());
    fireEvent.click(await waitFor(() => { const n = document.querySelector('.react-flow__node[data-id="sub:SUB-1"]'); expect(n).not.toBeNull(); return n!; }));
    fireEvent.click(await screen.findByRole("button", { name: "Save as a reusable block" }));
    expect(await screen.findByText(/is in the palette under My blocks/)).toBeInTheDocument();
    expect(blocks().map((b) => b.name)).toEqual(["Section 1"]);
    fireEvent.click(document.querySelector(".react-flow__pane")!);
    fireEvent.click(await screen.findByTitle("Add Section 1"));
    await waitFor(() => expect(document.querySelector('.react-flow__node[data-id="sub:SUB-3"]')).not.toBeNull());
  });
});

describe("subflowsheets on the canvas", () => {
  beforeEach(async () => { setWorkspace(DEFAULT_WORKSPACE); setCanvas({ sheet: null }); window.location.hash = "/flowsheet"; await i18n.changeLanguage("en"); });
  const node = async (id: string) => waitFor(() => { const n = document.querySelector(`.react-flow__node[data-id="${id}"]`); expect(n).not.toBeNull(); return n!; });

  it("makes a block, opens it and comes back", async () => {
    renderWithApp(<App />, doc);
    fireEvent.contextMenu(await node("F-1"));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Make a subflowsheet" }));
    const block = await node("sub:SUB-1");
    expect(document.querySelector('.react-flow__node[data-id="F-1"]')).toBeNull();
    const panel = await screen.findByRole("complementary", { name: "Subflowsheet" });
    const name = within(panel).getByLabelText("Name");
    fireEvent.change(name, { target: { value: "Separation" } });
    fireEvent.blur(name);
    await waitFor(() => expect(block).toHaveTextContent("Separation"));
    fireEvent.doubleClick(block);
    await node("F-1");
    expect(document.querySelector('.react-flow__node[data-id="H-1"]')).toBeNull();
    const path = screen.getByRole("navigation", { name: "Open subflowsheet" });
    expect(within(path).getByText("Separation")).toHaveAttribute("aria-current", "page");
    // A unit picked elsewhere is shown on its own sheet.
    fireEvent.click(screen.getByRole("button", { name: /H-1\s*Heater/ }));
    await node("H-1");
    expect(screen.queryByRole("navigation", { name: "Open subflowsheet" })).toBeNull();
  });
});
