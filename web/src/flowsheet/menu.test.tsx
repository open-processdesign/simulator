import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "@/App";
import type { EngineIssue } from "@/engine/bootstrap";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { flowsheetReducer } from "@/state/flowsheet";
import { missingInputs } from "./missingInputs";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { loadContextMenu } from "@/views";

beforeAll(async () => { await loadContextMenu(); });

const quantity = (value: number, unit: string) => ({ value, unit });

const doc: Flowsheet = {
  ...emptyFlowsheet("Menu case"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash", label: "Drum" }, { id: "M-1", type: "mixer" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" }, state: { temperature: { value: 350, unit: "K" } } }],
};

const withDrum = (specs: NonNullable<Flowsheet["units"][number]["specs"]>): Flowsheet => ({ ...doc, units: doc.units.map((u) => (u.id === "F-1" ? { ...u, specs } : u)) });
const complete = withDrum({ pressure: quantity(1e5, "Pa"), temperature: quantity(350, "K") });

describe("adding a unit next to another or into a stream (T169)", () => {
  it("connects the new unit to a free outlet", () => {
    const next = flowsheetReducer(doc, { type: "add_unit", unitType: "pump", x: 0, y: 0, after: { unit: "F-1", port: "liquid" } });
    const added = next.units.at(-1)!;
    expect(added.type).toBe("pump");
    expect(next.streams.at(-1)).toMatchObject({ from: { unit: "F-1", port: "liquid" }, to: { unit: added.id } });
  });

  it("keeps the feed conditions on the first half of a cut stream", () => {
    const next = flowsheetReducer(doc, { type: "add_unit", unitType: "heater", x: 0, y: 0, into: "S1" });
    const added = next.units.at(-1)!;
    expect(next.streams).toHaveLength(2);
    expect(next.streams[0]).toEqual({ ...doc.streams[0], to: { unit: added.id, port: "in" } });
    expect(next.streams[1]).toMatchObject({ from: { unit: added.id, port: "out" }, to: { unit: "F-1", port: "in" } });
  });

  it("does not cut a stream for a unit without an outlet", () => {
    const next = flowsheetReducer(doc, { type: "add_unit", unitType: "product", x: 0, y: 0, into: "S1" });
    expect(next.streams).toEqual(doc.streams);
  });
});

describe("right-click menu and settings window (T169)", () => {
  beforeEach(async () => {
    setWorkspace(DEFAULT_WORKSPACE);
    window.location.hash = "";
    await i18n.changeLanguage("en");
  });
  const node = async (id: string) => {
    await waitFor(() => expect(document.querySelector(`.react-flow__node[data-id="${id}"]`)).not.toBeNull());
    return document.querySelector(`.react-flow__node[data-id="${id}"]`)!;
  };

  it("deletes a unit from its menu, and undo brings it back", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc);
    fireEvent.contextMenu(await node("M-1"), { clientX: 50, clientY: 50 });
    const menu = screen.getByRole("menu", { name: "M-1 · Mixer" });
    await user.click(within(menu).getByRole("menuitem", { name: /^Delete/ }));
    expect(screen.queryByRole("menu")).toBeNull();
    await waitFor(() => expect(document.querySelector('.react-flow__node[data-id="M-1"]')).toBeNull());
    fireEvent.keyDown(document.body, { key: "z", ctrlKey: true });
    await node("M-1");
  });

  it("adds a connected unit from the menu", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, doc);
    fireEvent.contextMenu(await node("F-1"), { clientX: 50, clientY: 50 });
    await user.click(screen.getByRole("menuitem", { name: /^Add unit at: liquid/i }));
    const menu = screen.getByRole("menu");
    expect(within(menu).queryByRole("button", { name: /^Feed$/ })).toBeNull(); // a feed has no inlet
    await user.click(within(menu).getByRole("button", { name: /^Pump$/ }));
    await waitFor(() => expect(document.querySelectorAll(".react-flow__node")).toHaveLength(4));
  });

  it("opens the first tab with a double click and closes with Escape", async () => {
    const user = userEvent.setup();
    renderWithApp(<App />, complete);
    fireEvent.doubleClick(await node("F-1"));
    const window_ = await screen.findByRole("dialog", { name: "Settings of F-1" });
    expect(within(window_).getByRole("tab", { name: "Inputs" })).toHaveAttribute("aria-selected", "true");
    expect(within(window_).getByRole("tab", { name: "Sizing and more" })).toBeVisible();
    expect(within(window_).getByDisplayValue("Drum")).toBeInTheDocument();
    expect(screen.getByText("The settings are open in the window.")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Settings of F-1" })).toBeNull();
  });

  it("opens on the inputs when the unit has nothing special", async () => {
    renderWithApp(<App />, doc);
    fireEvent.doubleClick(await node("M-1"));
    const window_ = await screen.findByRole("dialog", { name: "Settings of M-1" });
    expect(within(window_).getByRole("table", { name: "Inputs" })).toBeVisible();
    expect(within(window_).getByRole("tab", { name: "Inputs" })).toHaveAttribute("aria-selected", "true");
  });
});

describe("settings window of a unit with missing inputs (T1309)", () => {
  const error = (code: string, id: string, spec: string, kind: "unit" | "stream" = "unit"): EngineIssue =>
    ({ code, severity: "error", message_key: `issue.${code}`, target: { kind, id }, params: { target: id, spec } });
  const PRESSURE = error("missing_spec", "F-1", "pressure / pressure_drop");
  const THERMAL = error("missing_spec", "F-1", "temperature / duty / vapor_fraction");
  beforeEach(async () => {
    setWorkspace(DEFAULT_WORKSPACE);
    window.location.hash = "";
    await i18n.changeLanguage("en");
  });
  afterEach(() => vi.unstubAllGlobals());
  /** Opens the window with a double click, after the engine has checked the inputs. */
  const open = async (flowsheet: Flowsheet, id: string, issues: EngineIssue[] | null) => {
    const check = vi.fn(() => issues ?? []);
    renderWithApp(<App />, flowsheet, issues ? () => fakeEngine(check) : () => ({ ...fakeEngine(), ready: new Promise<never>(() => {}) }));
    await waitFor(() => expect(document.querySelector(`.react-flow__node[data-id="${id}"]`)).not.toBeNull());
    if (issues) await waitFor(() => expect(check).toHaveBeenCalled());
    await act(async () => {});
    fireEvent.doubleClick(document.querySelector(`.react-flow__node[data-id="${id}"]`)!);
    return within(screen.getByRole("dialog", { name: `Settings of ${id}` }));
  };
  const selected = (window_: ReturnType<typeof within>) => window_.getByRole("tab", { selected: true }).textContent;

  it("opens on the inputs with the cursor in the first empty one", async () => {
    const window_ = await open(doc, "F-1", [THERMAL, PRESSURE]);
    expect(selected(window_)).toBe("Inputs");
    expect(window_.getAllByRole("textbox").find((box) => (box as HTMLInputElement).dataset.field)).toHaveFocus();
    expect(document.activeElement).toHaveAttribute("data-field", "pressure");
  });

  it("skips what is filled in, and stays on the inputs when the last one is entered", async () => {
    const user = userEvent.setup();
    const window_ = await open(withDrum({ pressure: quantity(1e5, "Pa") }), "F-1", [THERMAL]);
    expect(document.activeElement).toHaveAttribute("data-field", "temperature");
    await user.keyboard("350{Enter}");
    expect(selected(window_)).toBe("Inputs");
  });

  it("does the same before the engine is ready", async () => {
    expect(selected(await open(doc, "F-1", null))).toBe("Inputs");
    expect(document.activeElement).toHaveAttribute("data-field", "pressure");
  });

  it("opens on the inputs when no input is missing", async () => {
    const window_ = await open(complete, "F-1", [error("unconnected_port", "F-1", ""), error("missing_spec", "M-1", "pressure")]);
    expect(selected(window_)).toBe("Inputs");
    expect(screen.getByRole("dialog", { name: "Settings of F-1" })).toHaveFocus();
  });

  it("keeps sizing in its own tab when a sizing input is missing", async () => {
    const drum = { ...complete, units: complete.units.map((u) => (u.id === "F-1" ? { ...u, options: { vessel_sizing: true } } : u)) };
    const window_ = await open(drum, "F-1", [error("missing_spec", "F-1", "vessel_k_factor")]);
    expect(selected(window_)).toBe("Inputs");
    expect(window_.queryByRole("textbox", { name: /K factor/i })).toBeNull();
    fireEvent.click(window_.getByRole("tab", { name: "Sizing and more" }));
    expect(window_.getByRole("tabpanel").querySelector('input[data-field="vessel_k_factor"]')).toBeVisible();
  });

  it("puts the cursor into the conditions of a feed", async () => {
    await open(doc, "FEED-1", [error("missing_spec", "S1", "pressure", "stream"), error("missing_spec", "S1", "mole_fractions", "stream")]);
    expect(document.activeElement).toHaveAttribute("data-field", "pressure");
  });

  it("focuses the first available alternative", async () => {
    const exchanger: Flowsheet = { ...doc, units: [...doc.units, { id: "E-1", type: "heat_exchanger" }] };
    const window_ = await open(exchanger, "E-1", [error("missing_spec", "E-1", "hot_outlet_temperature / cold_outlet_temperature / duty / ua")]);
    expect(selected(window_)).toBe("Inputs");
    expect(document.activeElement).toHaveAttribute("data-field", "hot_outlet_temperature");
    expect(missingInputs(exchanger.units.at(-1)!, exchanger, null)).toContain("duty"); // the same before the engine is ready
    expect(missingInputs({ ...exchanger.units.at(-1)!, specs: { ua: quantity(1000, "W/K") } }, exchanger, null)).toEqual([]);
  });

  it("does not put the cursor into a field on a touch screen, which would open the keyboard", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query === "(pointer: coarse)", addEventListener: () => {}, removeEventListener: () => {} }));
    const window_ = await open(doc, "F-1", [PRESSURE]);
    expect(selected(window_)).toBe("Inputs");
    expect(screen.getByRole("dialog", { name: "Settings of F-1" })).toHaveFocus();
  });

  it("does not on a phone either", async () => {
    vi.stubGlobal("innerWidth", 390);
    renderWithApp(<App />, doc);
    fireEvent.click((await screen.findAllByTestId("unit-label"))[1]);
    fireEvent.click(within(screen.getByRole("group", { name: "F-1" })).getByRole("button", { name: "Settings" }));
    expect(selected(within(screen.getByRole("dialog", { name: "Settings of F-1" })))).toBe("Inputs");
    expect(document.activeElement?.tagName).not.toBe("INPUT");
  });
});
