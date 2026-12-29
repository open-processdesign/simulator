import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { App } from "@/App";
import { EXAMPLES } from "@/examples";
import i18n from "@/i18n";
import type { Flowsheet } from "@/opd/types";
import { svgToDxf } from "@/report/dxf";
import { flowsheetSvg } from "@/report/figure";
import { flowsheetReducer } from "@/state/flowsheet";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { runInput } from "@/state/RunProvider";
import { retag } from "@/state/tags";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { loadDrawingPanel } from "@/views";
import { addNote, drawingOf, fixedLayer, linesOf, setLayer, sizeOf, targetPoint, type DrawingRecord } from "./model";

const flash = EXAMPLES.find((e) => e.file.startsWith("flash"))!.doc;
const drum = flash.units.find((u) => u.type === "flash")!.id;
const EMPTY: DrawingRecord = { notes: [] };
const withNotes = (): Flowsheet => {
  let drawing = addNote(EMPTY, { kind: "callout", at: { x: 400, y: -80 }, text: "Check <level> & pressure", target: { kind: "unit", id: drum } }).drawing;
  drawing = addNote(drawing, { kind: "dimension", at: { x: 0, y: 900 }, to: { x: 200, y: 900 }, text: "3.5 m" }).drawing;
  return { ...flash, drawing };
};

describe("drawing record (T277, T278)", () => {
  it("keeps only what differs from a visible, free layer", () => {
    const hidden = setLayer(EMPTY, "pipes", { hidden: true });
    expect(hidden.layers).toEqual({ pipes: { hidden: true } });
    expect(fixedLayer({ drawing: hidden }, "pipes")).toBe(true);
    expect(setLayer(hidden, "pipes", { hidden: false }).layers).toEqual({});
  });

  it("breaks text at spaces, line ends and in long words", () => {
    expect(linesOf("one\ntwo")).toEqual(["one", "two"]);
    expect(linesOf("a".repeat(40)).map((l) => l.length)).toEqual([34, 6]);
    expect(linesOf("The reflux drum must stay half full during start-up").every((l) => l.length <= 34)).toBe(true);
    expect(sizeOf("one\ntwo").height).toBeGreaterThan(sizeOf("one").height);
  });

  it("points a callout at the edge of a symbol or at the pipe", () => {
    const unit = () => ({ x: 100, y: 100, height: 64 });
    expect(targetPoint({ kind: "unit", id: "F" }, { x: 300, y: 0 }, [], unit)).toEqual({ x: 168, y: 106 });
    const pipes = [{ id: "S1", path: "", points: [{ x: 0, y: 0 }, { x: 100, y: 0 }], label: { x: 50, y: 0 } }];
    expect(targetPoint({ kind: "stream", id: "S1" }, { x: 40, y: 80 }, pipes, unit)).toEqual({ x: 40, y: 0 });
    expect(targetPoint({ kind: "stream", id: "S9" }, { x: 40, y: 80 }, pipes, unit)).toBeNull();
  });

  it("follows a new tag, keeps the text when the unit is deleted, and never changes the run", () => {
    const doc = withNotes();
    expect(runInput(doc)).toBe(runInput(flash));
    expect(retag(doc, { [drum]: "V-9" }).drawing!.notes[0].target!.id).toBe("V-9");
    const [note] = flowsheetReducer(doc, { type: "remove_unit", id: drum }).drawing!.notes;
    expect(note).toEqual({ id: "N-1", kind: "note", at: { x: 400, y: -80 }, text: "Check <level> & pressure" });
  });

  it("draws notes in the figure and leaves hidden layers out", () => {
    const doc = withNotes();
    const { svg, height } = flowsheetSvg(doc);
    expect(svg).toContain("Check &lt;level&gt; &amp; pressure");
    expect(svg).toContain("3.5 m");
    expect(svg).not.toContain("var(--");
    expect(height).toBeGreaterThan(900);
    expect(new DOMParser().parseFromString(svg, "image/svg+xml").querySelector("parsererror")).toBeNull();
    expect(svgToDxf(svg)).toContain("\r\nNOTES\r\n");
    const without = (layer: "notes" | "equipment" | "pipes") => flowsheetSvg({ ...doc, drawing: setLayer(doc.drawing!, layer, { hidden: true }) }).svg;
    expect(without("notes")).not.toContain("3.5 m");
    expect(without("equipment")).not.toContain(`font-weight="600">${drum}<`);
    expect(without("pipes")).not.toContain(`>${flash.streams[0].id}</text>`);
  });
});

let saved: Flowsheet;
const Spy = () => { saved = useFlowsheet().doc; return null; };

describe("layers and notes pane", () => {
  beforeAll(async () => { await loadDrawingPanel(); });
  beforeEach(async () => { setWorkspace(DEFAULT_WORKSPACE); window.location.hash = "#/flowsheet"; await i18n.changeLanguage("en"); });
  const open = async () => {
    const { container } = renderWithApp(<><Spy /><App /></>, structuredClone(flash), () => fakeEngine());
    await waitFor(() => expect(container.querySelector(`[data-id="${drum}"]`)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Layers and notes" }));
    return container;
  };

  it("adds a callout to the selected unit, edits its text and deletes it", async () => {
    const container = await open();
    expect(screen.getByRole("button", { name: "Callout" })).toBeDisabled();
    fireEvent.click(container.querySelector(`[data-id="${drum}"]`)!);
    fireEvent.click(screen.getByRole("button", { name: "Callout" }));
    expect(drawingOf(saved).notes[0].target).toEqual({ kind: "unit", id: drum });
    const text = screen.getByLabelText("Text");
    fireEvent.change(text, { target: { value: "Half full" } });
    fireEvent.blur(text);
    expect(container.querySelector('[data-note-box="N-1"]')!.textContent).toBe("Half full");
    expect(container.querySelector('g[data-note="N-1"]')).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Delete note" }));
    expect(drawingOf(saved).notes).toEqual([]);
  });

  it("draws a dimension line with two ends to move", async () => {
    const container = await open();
    fireEvent.click(screen.getByRole("button", { name: "Dimension" }));
    expect(container.querySelectorAll("[data-note-end]")).toHaveLength(2);
    expect(drawingOf(saved).notes[0].to).toBeTruthy();
  });

  it("hides and locks a layer", async () => {
    const container = await open();
    fireEvent.click(screen.getByRole("button", { name: "Lock Equipment" }));
    expect(saved.drawing!.layers).toEqual({ equipment: { locked: true } });
    fireEvent.click(container.querySelector(`[data-id="${drum}"]`)!);
    fireEvent.keyDown(document.body, { key: "Delete" });
    expect(saved.units).toHaveLength(flash.units.length);
    fireEvent.click(screen.getByRole("button", { name: "Hide Equipment" }));
    expect((container.querySelector(`[data-id="${drum}"]`) as HTMLElement).style.visibility).toBe("hidden");
    expect(screen.getByRole("button", { name: "Dimension" })).toBeEnabled();
  });
});
