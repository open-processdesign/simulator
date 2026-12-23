import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "@/App";
import { nextInput } from "@/components/nextInput";
import i18n from "@/i18n";
import type { EngineClient } from "@/engine/client";
import type { EngineIssue, EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { clampDock, DEFAULT_WORKSPACE, DOCK_MAX, DOCK_MIN, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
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
  beforeEach(async () => {
    setWorkspace(DEFAULT_WORKSPACE);
    window.location.hash = "";
    await i18n.changeLanguage("en");
  });

  it("keeps the flowsheet open on Run and shows the results in the bottom panel", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    expect(screen.getByTestId("run-state")).toHaveTextContent("Not run yet");
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByRole("table", { name: "Stream table" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Flowsheet");
    expect(screen.getByTestId("run-state")).toHaveTextContent("Converged");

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
    expect(screen.getByRole("button", { name: "1 missing input" })).toBeInTheDocument();
    await user.click(next);
    expect(screen.getByRole("complementary", { name: "Unit F-1" })).toBeInTheDocument();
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
    await user.click(screen.getByRole("tab", { name: "Explorer" }));
    const tree = screen.getByRole("complementary", { name: "Explorer" });
    expect(within(tree).getByText("benzene")).toBeInTheDocument();
    await user.click(within(tree).getByRole("button", { name: /S1/ }));
    expect(screen.getByRole("complementary", { name: "Stream S1" })).toBeInTheDocument();
  });

  it("filters the palette by name", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc, engine());
    const palette = within(screen.getByRole("complementary", { name: "Units" }));
    await user.type(palette.getByRole("searchbox", { name: "Search units" }), "compr");
    expect(palette.getByRole("button", { name: "Compressor" })).toBeInTheDocument();
    expect(palette.queryByRole("button", { name: "Pump" })).toBeNull();
  });

  it("keeps the panel height and the tag size within bounds", () => {
    expect(clampDock(5)).toBe(DOCK_MIN);
    expect(clampDock(5000)).toBe(DOCK_MAX);
    expect(clampDock(Number.NaN)).toBe(DEFAULT_WORKSPACE.dockHeight);
    expect(tagScale(1)).toBe(1);
    expect(tagScale(0.1)).toBe(1.5);
  });
});
