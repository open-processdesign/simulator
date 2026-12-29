import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { App } from "@/App";
import i18n from "@/i18n";
import { EXAMPLES } from "@/examples";
import { flowsheetReducer } from "@/state/flowsheet";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { runInput } from "@/state/RunProvider";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { loadContextMenu, loadPidPanel } from "@/views";
import { EMPTY_PID, addInstrument, addValve, along, corners, editInstrument, editValve, elbow, freeSpot, nearest, reading, removeItem, tapPath, valveSpots, type PidRecord } from "./model";
import { turn } from "./PipeItems";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const drum = flash.units.find((u) => u.type === "flash")!.id;
const pipe = flash.streams.find((s) => s.from.unit === drum)!;
const loop = () => {
  const first = addInstrument(EMPTY_PID, { kind: "unit", id: drum }, "P", "IC");
  return addValve(first.pid, pipe.id, "control", first.id).pid;
};

describe("P&ID record (T271, T272)", () => {
  it("numbers loops and gives the valve the number of its controller", () => {
    const pid = loop();
    expect(pid.instruments[0]).toMatchObject({ id: "PIC-101", valve: "PV-101", place: "panel", shared: true });
    expect(pid.valves[0]).toMatchObject({ id: "PV-101", stream: pipe.id, fail: "closed" });
    expect(addInstrument(pid, { kind: "unit", id: drum }, "P", "IC").id).toBe("PIC-102");
  });

  it("refuses a tag in use and allows relief valves for pressure only", () => {
    const two = addInstrument(loop(), { kind: "unit", id: drum }, "P", "IC").pid;
    expect(editInstrument(two, "PIC-102", { number: 101 })).toBeNull();
    expect(editInstrument(two, "PIC-102", { number: NaN })).toBeNull();
    const relief = addInstrument(EMPTY_PID, { kind: "unit", id: drum }, "P", "SV").pid;
    expect(editInstrument(relief, "PSV-101", { variable: "T" })!.id).toBe("TI-101");
  });

  it("lets go of a valve that is deleted or no longer a control valve", () => {
    expect(removeItem(loop(), "PV-101").instruments[0].valve).toBeUndefined();
    const gate = editValve(loop(), "PV-101", { type: "gate" });
    expect(gate.instruments[0].valve).toBeUndefined();
    expect(gate.valves[0].fail).toBeUndefined();
    expect(editInstrument(loop(), "PIC-101", { function: "I" })!.pid.instruments[0].valve).toBeUndefined();
  });

  it("goes with its unit or stream and never changes the run", () => {
    const doc = flowsheetReducer(flash, { type: "set_pid", pid: loop() });
    expect(runInput(doc)).toBe(runInput(flash));
    const cut = flowsheetReducer(doc, { type: "remove_stream", id: pipe.id }).pid!;
    expect(cut.valves).toEqual([]);
    expect(cut.instruments[0].valve).toBeUndefined();
    expect(flowsheetReducer(doc, { type: "remove_unit", id: drum }).pid).toEqual(EMPTY_PID);
  });

  it("reads the solved value of a stream only", () => {
    const [i] = addInstrument(EMPTY_PID, { kind: "stream", id: "S1" }, "T", "I").pid.instruments;
    const streams = { S1: { temperature: { value: 350, unit: "K" } } };
    expect(reading(i, streams)).toEqual({ name: "temperature", value: 350 });
    expect(reading({ ...i, variable: "L" }, streams)).toBeNull();
    expect(reading({ ...i, measures: { kind: "unit", id: drum } }, streams)).toBeNull();
  });

  it("keeps valves clear of the pipe's number and of each other", () => {
    const line = [{ x: 0, y: 0 }, { x: 300, y: 0 }];
    const valve = { type: "gate" as const, stream: "S1", at: 0.5 };
    const spots = [...valveSpots(line, [{ ...valve, id: "HV-1" }, { ...valve, id: "HV-2" }], [{ x: 150, y: 0 }]).values()].map((s) => s.x);
    expect(Math.abs(spots[0] - 150)).toBeGreaterThanOrEqual(28);
    expect(Math.min(Math.abs(spots[1] - 150), Math.abs(spots[1] - spots[0]))).toBeGreaterThanOrEqual(28);
  });

  it("gives instruments of one unit different places", () => {
    const at = (id: string) => flash.layout![id];
    const first = freeSpot(flash, { kind: "unit", id: drum }, at);
    const pid = addInstrument(EMPTY_PID, { kind: "unit", id: drum }, "P", "I", first).pid;
    expect(freeSpot({ ...flash, pid }, { kind: "unit", id: drum }, at)).not.toEqual(first);
  });

  it("finds points on a pipe and keeps valves off its corners", () => {
    const points = corners("M0 0L 100,0L 100,0Q 100,0 100,0L 100,80");
    expect(points).toEqual([{ x: 0, y: 0 }, { x: 100, y: 0 }, { x: 100, y: 80 }]);
    expect(along(points, 0.25)).toEqual({ x: 45, y: 0, angle: 0 });
    expect(along(points, 0.55)).toEqual({ x: 84, y: 0, angle: 0 });
    expect(along(points, 1)).toEqual({ x: 100, y: 64, angle: 90 });
    expect(nearest(points, { x: 130, y: 40 })).toEqual({ x: 100, y: 40 });
    expect(tapPath(points, { x: 40, y: -60 }, 20)).toBe("M40 -40 V0");
    expect(tapPath(points, { x: 160, y: 40 }, 20)).toBe("M140 40 H100");
    expect(elbow({ x: 0, y: 0 }, { x: 100, y: 80 }, 20)).toBe("M0 20 V80 H100");
    expect(turn(180)).toEqual({ rotate: 0, flip: true });
    expect(turn(-90)).toEqual({ rotate: 90, flip: true });
  });
});

let saved: PidRecord | undefined;
const Spy = () => { saved = useFlowsheet().doc.pid; return null; };

describe("P&ID mode (T271)", () => {
  beforeAll(async () => { await Promise.all([loadContextMenu(), loadPidPanel()]); });
  beforeEach(async () => { setWorkspace(DEFAULT_WORKSPACE); window.location.hash = "#/flowsheet"; await i18n.changeLanguage("en"); saved = undefined; });

  it("adds a controller with a new valve and hides both in the PFD", async () => {
    const { container } = renderWithApp(<><Spy /><App /></>, structuredClone(flash), () => fakeEngine());
    await waitFor(() => expect(container.querySelector(`[data-id="${drum}"]`)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "P&ID" }));
    fireEvent.click(container.querySelector(`[data-id="${drum}"]`)!);
    fireEvent.change(screen.getByLabelText("Measured variable"), { target: { value: "P" } });
    fireEvent.click(screen.getByRole("button", { name: /Controller/ }));
    expect(container.querySelector('[data-instrument="PIC-101"]')).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Moves the valve"), { target: { value: `new:${pipe.id}` } });
    expect(saved!.instruments[0].valve).toBe("PV-101");
    fireEvent.click(screen.getByRole("button", { name: "Delete PIC-101" }));
    expect(saved!.instruments).toEqual([]);
    expect(saved!.valves).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "PFD" }));
    expect(screen.queryByLabelText("Instruments and valves")).toBeNull();
    expect(container.querySelector("[data-instrument]")).toBeNull();
  });

  it("is reached by touch on a phone", async () => {
    window.innerWidth = 390;
    try {
      setWorkspace({ drawing: "pid" });
      const { container } = renderWithApp(<><Spy /><App /></>, structuredClone(flash), () => fakeEngine());
      await waitFor(() => expect(container.querySelector(`[data-id="${drum}"]`)).toBeTruthy());
      fireEvent.click(container.querySelector(`[data-id="${drum}"]`)!);
      fireEvent.click(within(screen.getByRole("group", { name: drum })).getByRole("button", { name: "More" }));
      fireEvent.click(screen.getByRole("menuitem", { name: "Instruments and valves" }));
      fireEvent.click(screen.getByRole("button", { name: /Indicator/ }));
      expect(saved!.instruments[0].id).toBe("TI-101");
    } finally { window.innerWidth = 1440; }
  });
});
