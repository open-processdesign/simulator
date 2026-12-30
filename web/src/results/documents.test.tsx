import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import type { EngineClient } from "@/engine/client";
import type { EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { addInstrument, addValve, EMPTY_PID } from "@/pid/model";
import { instrumentRows } from "./lists";
import { DEFAULT_MARGINS, design, equipmentList, lineList } from "./documents";
import { ResultsPage } from "./ResultsPage";
import { RunButton } from "./RunButton";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = {
  ...emptyFlowsheet("Drum"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
  units: [{ id: "FEED", type: "feed" }, { id: "F-1", type: "flash", label: "Flash drum" }, { id: "V", type: "product" }, { id: "L", type: "product" }],
  streams: [
    { id: "S1", label: "Feed", from: { unit: "FEED", port: "out" }, to: { unit: "F-1", port: "in" } },
    { id: "S2", from: { unit: "F-1", port: "vapor" }, to: { unit: "V", port: "in" } },
    { id: "S3", from: { unit: "F-1", port: "liquid" }, to: { unit: "L", port: "in" } },
  ],
};
const state = (T: number, P: number, vf: number) => ({ temperature: q(T, "K"), pressure: q(P, "Pa"), molar_flow: q(10, "mol/s"), vapor_fraction: q(vf, "1"),
  mass_flow: q(0.78, "kg/s"), mole_fractions: { benzene: 1 } });
// Numbers below only exercise the lists; real numbers come from the engine.
const results: RunResults = { engine: "reference", engine_version: "opd-reference 0.1", converged: true,
  streams: { S1: state(380, 5e5, 0.3), S2: state(360, 3e5, 1), S3: state(360, 3e5, 0) },
  units: { "F-1": { duty: q(-12000, "W"), condenser_duty: q(-3000, "W") } } };

describe("equipment and line lists (T281, T282)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("design margins: 10 % of the gauge pressure but at least 1 bar, and 25 K", () => {
    expect(design(5e5, 380, DEFAULT_MARGINS)).toEqual({ design_pressure: (5e5 - 101325) + 1e5, design_temperature: 405 });
    expect(design(2e6, 300, DEFAULT_MARGINS).design_pressure).toBeCloseTo((2e6 - 101325) * 1.1);
    expect(design(5e4, 300, DEFAULT_MARGINS).design_pressure).toBe(1e5); // vacuum service: gauge counted as zero
  });

  it("lists units with the range of their streams and streams with their phase", () => {
    const [drum] = equipmentList(doc, results, DEFAULT_MARGINS);
    expect(drum).toMatchObject({ tag: "F-1", type: "flash", service: "Flash drum", temperature_min: 360, temperature_max: 380, pressure_max: 5e5, duties: [{ name: "duty", value: 12000 }, { name: "condenser_duty", value: 3000 }] });
    expect(drum.design_temperature).toBe(405);
    const lines = lineList(doc, results, DEFAULT_MARGINS);
    expect(lines.map((l) => [l.line, l.from, l.to, l.phase])).toEqual([
      ["S1 · Feed", "FEED", "F-1", "two_phase"], ["S2", "F-1", "V", "vapour"], ["S3", "F-1", "L", "liquid"]]);
  });

  it("shows both lists in the results and exports them as CSV", async () => {
    const user = userEvent.setup();
    const csv = await import("./csv");
    const saved = vi.spyOn(csv, "downloadText").mockImplementation(() => undefined);
    const solved: EngineResult = { converged: true, engine: "reference", engine_version: "opd-reference 0.1", issues: [], document: { results } };
    window.location.hash = "#/results/equipment";
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 1 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    const table = await screen.findByRole("table", { name: "Equipment list" });
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(within(table).getByRole("row", { name: /F-1/ })).toHaveTextContent("Flash drum");
    await user.click(screen.getByRole("button", { name: "Export CSV" }));
    expect(saved.mock.calls[0][1]).toBe("drum-equipment-list.csv");
    expect(saved.mock.calls[0][0]).toContain("Design pressure (gauge)");
    window.location.hash = "#/results/lines";
    await waitFor(() => expect(screen.getByRole("table", { name: "Line list" })).toBeInTheDocument());
    expect(within(screen.getByRole("table", { name: "Line list" })).getAllByRole("row")).toHaveLength(4);
  });

  it("lists the instruments and valves of the P&ID, before and after a run (T283)", async () => {
    const user = userEvent.setup();
    const loop = addInstrument(EMPTY_PID, { kind: "unit", id: "F-1" }, "P", "IC");
    const valve = addValve(loop.pid, "S2", "control", loop.id);
    const { pid } = addInstrument(valve.pid, { kind: "stream", id: "S1" }, "T", "I");
    const drawn = { ...doc, pid };
    expect(instrumentRows(drawn).map((r) => [r.tag, r.on, ...r.linked])).toEqual([["PIC-101", "F-1", "PV-101"], ["PV-101", "S2", "PIC-101"], ["TI-101", "S1"]]);
    const solved: EngineResult = { converged: true, engine: "reference", engine_version: "opd-reference 0.1", issues: [], document: { results } };
    window.location.hash = "#/results/instruments";
    renderWithApp(<><RunButton /><ResultsPage /></>, drawn, (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 1 }) }));
    const row = (name: RegExp) => within(screen.getByRole("table", { name: "Instrument list" })).getByRole("row", { name });
    expect(row(/^TI-101/)).toHaveTextContent("Temperature · Indicator");
    expect(row(/^PV-101/)).toHaveTextContent("Closes");
    expect(row(/^TI-101/)).not.toHaveTextContent("K");
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await waitFor(() => expect(row(/^TI-101/)).toHaveTextContent(/\d K$/));
  });
});

describe("design report section (T285)", () => {
  it("keeps the chosen parts and never leaves the messages out", async () => {
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    const solved: EngineResult = { converged: true, engine: "reference", engine_version: "opd-reference 0.1", issues: [], document: { results } };
    window.location.hash = "#/results/report";
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 1 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    const lines = await screen.findByRole("checkbox", { name: /Line list/ });
    expect(lines).toBeChecked();
    await user.click(lines);
    expect(lines).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Messages" })).toBeDisabled();
    const word = screen.getByRole("button", { name: "Report (Word)" });
    expect(word).toBeDisabled();
    await user.selectOptions(screen.getByRole("combobox", { name: "Start set" }), "summary");
    await user.click(screen.getByRole("button", { name: "Preview" }));
    await waitFor(() => expect(word).toBeEnabled());
    const frame = screen.getByTitle("Preview");
    const frozen = frame.getAttribute("srcdoc");
    expect(frozen).toContain("Stream table");
    screen.getByRole("button", { name: "Move Stream table up" }).focus();
    await user.keyboard("{Enter}{Enter}");
    expect(word).toBeDisabled();
    expect(frame.getAttribute("srcdoc")).toBe(frozen);
    await user.click(screen.getByRole("button", { name: "Refresh preview" }));
    await waitFor(() => expect(word).toBeEnabled());
    expect(frame.getAttribute("srcdoc")).not.toBe(frozen);
  });
});
