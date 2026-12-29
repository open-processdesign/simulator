import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { loadContextMenu, loadSettingsWindow } from "@/views";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "@/App";
import { nextInput } from "@/components/nextInput";
import i18n from "@/i18n";
import type { EngineClient } from "@/engine/client";
import type { EngineIssue, EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { clampDock, DEFAULT_WORKSPACE, DOCK_MAX, DOCK_MIN, getWorkspace, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Connections } from "./Connections";
import { tagScale } from "./StreamEdge";

const doc: Flowsheet = {
  ...emptyFlowsheet("Flash case"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash", label: "Drum" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } }],
};
const missing: EngineIssue = { severity: "error", code: "missing_spec", message_key: "issues.missing_spec",
  target: { kind: "unit", id: "F-1" }, params: { spec: "pressure" } };
// Numbers only exercise the display; real numbers always come from the engine.
const solved: EngineResult = {
  converged: true, engine: "reference", engine_version: "test", issues: [],
  document: { results: { engine: "reference", engine_version: "test", converged: true,
    streams: { S1: { temperature: { value: 350, unit: "K" }, molar_flow: { value: 5, unit: "mol/s" }, vapor_fraction: { value: 0, unit: "1" }, mole_fractions: { benzene: 1 } } },
    units: { "F-1": { duty: { value: 1234, unit: "W" } } } } },
};
const engine = (issues: EngineIssue[] = []): (() => EngineClient) => () =>
  ({ ...fakeEngine(() => issues), simulate: async () => ({ result: solved, ms: 5 }) });

describe("workspace (T161–T165)", () => {
  beforeAll(async () => { await Promise.all([loadContextMenu(), loadSettingsWindow()]); });
  beforeEach(async () => {
    setWorkspace(DEFAULT_WORKSPACE);
    window.location.hash = "";
    await i18n.changeLanguage("en");
  });

  it("targets the right-clicked unit and dismisses or edits it", async () => {
    const { container } = renderWithApp(<App />, doc, engine());
    const drum = () => container.querySelector('[data-id="F-1"]')!;
    await waitFor(() => expect(drum()).toBeTruthy());
    fireEvent.contextMenu(drum());
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.contextMenu(drum());
    fireEvent.click(screen.getByRole("menuitem", { name: /^Duplicate/ }));
    await waitFor(() => expect(container.querySelectorAll(".react-flow__node")).toHaveLength(3));
    fireEvent.contextMenu(drum());
    fireEvent.click(screen.getByRole("menuitem", { name: /^Delete/ }));
    await waitFor(() => expect(drum()).toBeNull());
    expect(container.querySelector('[data-id="FEED-1"]')).toBeTruthy();
  });

  it("opens the settings of the unit on double click even after viewing results", async () => {
    setWorkspace({ sideTab: "results" });
    const { container } = renderWithApp(<App />, doc, engine());
    await waitFor(() => expect(container.querySelector('[data-id="F-1"]')).toBeTruthy());
    fireEvent.doubleClick(container.querySelector('[data-id="F-1"]')!);
    expect(screen.getByRole("dialog", { name: "Settings of F-1" })).toBeInTheDocument();
  });

  it("toggles panels and returns from focus mode without changing the document", async () => {
    renderWithApp(<App />, doc, engine());
    fireEvent.click(screen.getByRole("button", { name: "Hide the explorer" }));
    expect(screen.queryByText("benzene")).toBeNull();
    expect(screen.getAllByRole("link", { name: "Analysis" })).toHaveLength(1); // the views stay in the strip
    fireEvent.click(screen.getByRole("button", { name: "Show the explorer" }));
    expect(screen.getByText("benzene")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Focus mode" }));
    expect(screen.queryByRole("complementary", { name: "Units" })).toBeNull();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.getByRole("complementary", { name: "Units" })).toBeInTheDocument();
  });

  it("moves the case panel and provides diagnostic codes", async () => {
    renderWithApp(<App />, doc, engine([missing]));
    fireEvent.click(screen.getByRole("button", { name: "Dock above drawing" }));
    expect(getWorkspace().dockTop).toBe(true);
    fireEvent.click(screen.getByRole("tab", { name: "Diagnostics" }));
    expect(await screen.findByText(/missing_spec/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Dock below drawing" }));
    expect(getWorkspace().dockTop).toBe(false);
  });

  it("keeps the flowsheet open on Run and shows the results in the bottom panel", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    expect(screen.getByTestId("run-state")).toHaveTextContent("Not run yet");
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByRole("table", { name: "Stream table" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Flowsheet");
    expect(screen.getByTestId("run-state")).toHaveTextContent("Current");

    const dock = screen.getByRole("region", { name: "Case data" });
    await user.click(within(dock).getByRole("tab", { name: "Unit results" }));
    await user.click(within(dock).getByRole("button", { name: "F-1" }));
    const panel = screen.getByRole("complementary", { name: "Unit F-1" });
    await user.click(within(panel).getByRole("tab", { name: "Results" }));
    expect(within(panel).getByText("1,234")).toBeInTheDocument();

    await user.click(within(dock).getByRole("button", { name: "Close the panel" }));
    expect(within(dock).queryByRole("tabpanel")).toBeNull();
  });

  it("goes to the next missing input from the command bar", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine([missing]));
    const next = screen.getByRole("button", { name: "Next input" });
    await waitFor(() => expect(next).toBeEnabled());
    // The status bar has its own delay after an edit.
    expect(await screen.findByRole("button", { name: "1 missing input" })).toBeInTheDocument();
    await user.click(next);
    expect(screen.getByRole("complementary", { name: "Unit F-1" })).toBeInTheDocument();
  });

  it("puts the cursor into the missing input, also when its unit is selected already", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine([missing]));
    await user.click(await screen.findByRole("button", { name: "1 missing input" }));
    const field = within(screen.getByRole("complementary", { name: "Unit F-1" })).getByRole("textbox", { name: "Pressure" });
    await waitFor(() => expect(field).toHaveFocus());
    field.blur();
    await user.click(screen.getByRole("button", { name: "1 missing input" }));
    await waitFor(() => expect(field).toHaveFocus());
  });

  it("checks and focuses the missing field and refuses to send an incomplete full solve", async () => {
    const user = userEvent.setup();
    const simulate = vi.fn(async () => ({ result: solved, ms: 5 }));
    renderWithApp(<App />, doc, () => ({ ...fakeEngine(() => [missing]), simulate }));
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    await user.click(screen.getByRole("tab", { name: "Simulation" }));
    await user.click(screen.getByRole("button", { name: "Check Inputs" }));
    const dock = screen.getByRole("region", { name: "Case data" });
    await user.click(await within(dock).findByRole("button", { name: "Show F-1" }));
    const settings = screen.getByRole("dialog", { name: "Settings of F-1" });
    await waitFor(() => expect(settings.querySelector('input[data-field="pressure"]')).toHaveFocus());
    await user.click(run);
    await waitFor(() => expect(screen.getByTestId("run-state")).toHaveTextContent("Failed"));
    expect(simulate).not.toHaveBeenCalled();
  });

  it("lists the missing inputs under Messages before a run", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine([missing]));
    const dock = screen.getByRole("region", { name: "Case data" });
    await user.click(within(dock).getByRole("tab", { name: /Messages/ }));
    expect(await within(dock).findByText("F-1: Pressure is missing.")).toBeInTheDocument();
    await user.click(within(dock).getByRole("button", { name: "Show F-1" }));
    expect(screen.getByRole("complementary", { name: "Unit F-1" })).toBeInTheDocument();
  });

  it("asks for components first", () => {
    expect(nextInput(emptyFlowsheet("x"), null)).toEqual({ view: "components" });
    expect(nextInput(doc, [])).toBeNull();
    expect(nextInput(doc, [{ ...missing, severity: "warning" }])).toBeNull();
  });

  it("lists the case in the explorer and selects from it", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    const tree = screen.getByRole("complementary", { name: "Explorer" });
    expect(within(tree).getByText("benzene")).toBeInTheDocument();
    await user.click(within(tree).getByRole("button", { name: /S1/ }));
    expect(screen.getByRole("complementary", { name: "Stream S1" })).toBeInTheDocument();
  });

  it("copies and deletes the selected unit from the ribbon", async () => {
    const user = userEvent.setup();
    const { container } = renderWithApp(<App />, doc, engine());
    await waitFor(() => expect(container.querySelector('[data-id="F-1"]')).toBeTruthy());
    expect(screen.queryByRole("tab", { name: "Unit F-1" })).toBeNull();
    fireEvent.click(container.querySelector('[data-id="F-1"]')!);
    const bar = () => within(screen.getByRole("toolbar", { name: "Commands" }));
    await user.click(bar().getByRole("button", { name: "Copy" }));
    await user.click(bar().getByRole("button", { name: "Paste" }));
    expect(await screen.findByRole("complementary", { name: "Unit F-2" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Unit F-2" }));
    await user.click(bar().getByRole("button", { name: "Delete" }));
    expect(screen.queryByRole("tab", { name: "Unit F-2" })).toBeNull();
    await waitFor(() => expect(container.querySelector('[data-id="F-2"]')).toBeNull());
    expect(container.querySelector('[data-id="F-1"]')).toBeTruthy();
  });

  it("filters the palette by name", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    const palette = within(screen.getByRole("complementary", { name: "Units" }));
    await user.type(palette.getByRole("searchbox", { name: "Search units" }), "compr");
    expect(palette.getByRole("button", { name: "Compressor" })).toBeInTheDocument();
    expect(palette.queryByRole("button", { name: "Pump" })).toBeNull();
  });

  it("adds an equipment subtype from the palette and changes it in the side panel", async () => {
    const user = userEvent.setup();
    const { container } = renderWithApp(<App />, doc, engine());
    const palette = within(screen.getByRole("complementary", { name: "Units" }));
    await user.click(palette.getByRole("button", { name: "Pump: equipment types" }));
    await user.click(palette.getByRole("button", { name: "Gear" }));
    await waitFor(() => expect(container.querySelector('.react-flow [data-symbol="pump.gear"]')).toBeTruthy());
    fireEvent.click(container.querySelector('.react-flow [data-symbol="pump.gear"]')!);
    const panel = within(screen.getByRole("complementary", { name: /^Unit P-/ }));
    expect(panel.getByRole("radio", { name: "Gear", hidden: true })).toBeChecked();
    await user.click(panel.getByRole("radio", { name: "Screw", hidden: true }));
    expect(container.querySelector('.react-flow [data-symbol="pump.screw"]')).toBeTruthy();
  });

  it("changes the drawing style and a family colour of all equipment", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    await user.click(screen.getByRole("tab", { name: "View" }));
    await user.click(screen.getByRole("button", { name: "Symbols" }));
    const menu = within(screen.getByRole("dialog", { name: "Symbols" }));
    await user.click(menu.getByRole("radio", { name: "Flat colour" }));
    fireEvent.change(menu.getByLabelText("Reactors"), { target: { value: "#123456" } });
    expect(getWorkspace()).toMatchObject({ symbolStyle: "flat", colors: { reactor: "#123456" } });
    await user.click(menu.getByRole("button", { name: "Reactors: Standard colour" }));
    expect(getWorkspace().colors).toEqual({});
  });

  it("copies, pastes, undoes and redoes with the keyboard", async () => {
    const user = userEvent.setup();
    const { container } = renderWithApp(<App />, doc, engine());
    const drums = () => container.querySelectorAll('.react-flow [data-symbol^="flash"]').length;
    await waitFor(() => expect(drums()).toBe(1));
    fireEvent.click(container.querySelector('.react-flow [data-symbol^="flash"]')!);
    await user.keyboard("{Control>}cv{/Control}");
    expect(await screen.findByRole("complementary", { name: "Unit F-2" })).toBeInTheDocument();
    await waitFor(() => expect(drums()).toBe(2));
    await user.keyboard("{Control>}d{/Control}");
    await waitFor(() => expect(drums()).toBe(3));
    await user.keyboard("{Control>}z{/Control}");
    await waitFor(() => expect(drums()).toBe(2));
    await user.keyboard("{Control>}{Shift>}z{/Shift}{/Control}");
    await waitFor(() => expect(drums()).toBe(3));
    // Ctrl+click selects several units; they are copied with the stream between them.
    fireEvent.click(container.querySelector('[data-id="FEED-1"]')!);
    fireEvent.click(container.querySelector('[data-id="F-1"]')!, { ctrlKey: true });
    await waitFor(() => expect(container.querySelectorAll(".react-flow__node.selected")).toHaveLength(2));
    await user.keyboard("{Control>}d{/Control}");
    await waitFor(() => expect(drums()).toBe(4));
    expect(container.querySelector('[data-id="FEED-2"]')).toBeTruthy();
    await user.keyboard("{Control>}z{/Control}");
    await waitFor(() => expect(drums()).toBe(3));
    // A text field keeps its own undo.
    await user.click(screen.getByRole("tab", { name: "Units" }));
    await user.click(screen.getByRole("searchbox", { name: "Search units" }));
    await user.keyboard("{Control>}z{/Control}");
    expect(drums()).toBe(3);
  });

  it("keeps the panel height and the tag size within bounds", () => {
    expect(clampDock(5)).toBe(DOCK_MIN);
    expect(clampDock(5000)).toBe(DOCK_MAX);
    expect(clampDock(Number.NaN)).toBe(DEFAULT_WORKSPACE.dockHeight);
    expect(tagScale(1)).toBe(1);
    expect(tagScale(0.1)).toBe(1.5);
  });
});

describe("connections without drawing (T1022)", () => {
  it("connects a free outlet to a free inlet from the properties", async () => {
    await i18n.changeLanguage("en");
    const doc: Flowsheet = { ...emptyFlowsheet("t"), units: [{ id: "FEED", type: "feed" }, { id: "H-1", type: "heater" }, { id: "P-1", type: "product" }],
      streams: [{ id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "H-1", port: "in" } }] };
    const now: { doc?: Flowsheet } = {};
    function Probe() { now.doc = useFlowsheet().doc; return null; }
    renderWithApp(<><Connections unit={doc.units[1]} /><Probe /></>, doc);
    expect(screen.getByText("S1 ← FEED")).toBeInTheDocument();
    const choice = screen.getByRole("combobox", { hidden: true });
    fireEvent.change(choice, { target: { value: JSON.stringify(["P-1", "in"]) } });
    expect(now.doc!.streams[1]).toMatchObject({ from: { unit: "H-1", port: "out" }, to: { unit: "P-1", port: "in" } });
  });
});
