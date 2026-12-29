import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import type { EngineIssue } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { FlowsheetPage } from "./FlowsheetPage";
import { issueText, SidePanel } from "./SidePanel";

const flashDrum = (): Flowsheet => ({
  ...emptyFlowsheet("t"),
  components: [
    { id: "benzene", name: "benzene", cas: "71-43-2" },
    { id: "toluene", name: "toluene", cas: "108-88-3" },
  ],
  units: [
    { id: "FEED-1", type: "feed" },
    { id: "F-1", type: "flash", specs: { pressure: { value: 101325, unit: "Pa" } } },
    { id: "SP-1", type: "splitter" },
  ],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } }],
});

/** Shows the live document so tests can assert on it. */
function DocProbe() {
  const { doc } = useFlowsheet();
  return <pre data-testid="doc">{JSON.stringify(doc)}</pre>;
}
const currentDoc = () => JSON.parse(screen.getByTestId("doc").textContent ?? "{}") as Flowsheet;

describe("flowsheet page", () => {
  it("adds an absorber, gas stripper and extractor from the equipment palette", async () => {
    const user = userEvent.setup();
    renderWithApp(<><FlowsheetPage /><DocProbe /></>);
    const palette = screen.getByRole("complementary", { name: "Units" });
    await user.click(within(palette).getByRole("button", { name: "Absorber" }));
    await user.click(within(palette).getByRole("button", { name: "Stripper" }));
    await user.click(within(palette).getByRole("button", { name: "Liquid–liquid extractor" }));
    expect(currentDoc().units.map((unit) => unit.type)).toEqual(["absorber", "stripper", "liquid_liquid_extractor"]);
  });
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("adds units from the palette", async () => {
    const user = userEvent.setup();
    renderWithApp(<><FlowsheetPage /><DocProbe /></>);
    const palette = screen.getByRole("complementary", { name: "Units" });
    await user.click(within(palette).getByRole("button", { name: /^Feed$/ }));
    await user.click(within(palette).getByRole("button", { name: /^Flash$/ }));
    expect(currentDoc().units.map((u) => u.id)).toEqual(["FEED-1", "F-1"]);
    expect(within(palette).getByRole("button", { name: /^Pump$/ })).toBeEnabled();
    await waitFor(() => expect(screen.getByText("F-1")).toBeInTheDocument());
  });

  it("adds a decanter and a three-phase flash from the palette", async () => {
    const user = userEvent.setup();
    renderWithApp(<><FlowsheetPage /><DocProbe /></>);
    const palette = within(screen.getByRole("complementary", { name: "Units" }));
    await user.click(palette.getByRole("button", { name: "Decanter" }));
    await user.click(palette.getByRole("button", { name: "Three-phase flash" }));
    expect(currentDoc().units.map((u) => u.type)).toEqual(["decanter", "three_phase_flash"]);
  });
});

describe("side panel", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("enables and saves vertical separator sizing inputs on a flash unit", async () => {
    const user = userEvent.setup();
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "F-1" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, flashDrum());
    expect(screen.queryByRole("textbox", { name: "Gas-capacity K factor" })).toBeNull();
    await user.click(screen.getByRole("checkbox", { name: "Estimate the vertical separator size" }));
    await user.type(screen.getByRole("textbox", { name: "Gas-capacity K factor" }), "0.12{Enter}");
    expect(currentDoc().units[1].options?.vessel_sizing).toBe(true);
    expect(currentDoc().units[1].specs?.vessel_k_factor).toEqual({ value: 0.12, unit: "m/s" });
  });

  it("saves packing HETP in metres when column sizing is enabled", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("column"), units: [{ id: "COL", type: "distillation_column" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    await user.selectOptions(screen.getByRole("combobox", { name: "Internals" }), "packing");
    await user.type(screen.getByRole("textbox", { name: /Height equivalent/ }), "0.5{Enter}");
    expect(currentDoc().units[0].options?.column_internals).toBe("packing");
    expect(currentDoc().units[0].specs?.column_hetp).toEqual({ value: 0.5, unit: "m" });
  });

  it("saves pump driver efficiency and the shaft design factor as dimensionless specs", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("pump"), units: [{ id: "P", type: "pump" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "P" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    await user.type(screen.getByRole("textbox", { name: "Shaft design factor" }), "1.25{Enter}");
    await user.type(screen.getByRole("textbox", { name: "Driver efficiency" }), "0.8{Enter}");
    expect(currentDoc().units[0].specs?.shaft_design_factor).toEqual({ value: 1.25, unit: "1" });
    expect(currentDoc().units[0].specs?.driver_efficiency).toEqual({ value: 0.8, unit: "1" });
  });

  it("saves the gas valve sizing mode and its pressure drop ratio factor", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("valve"), units: [{ id: "V", type: "valve" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "V" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    await user.selectOptions(screen.getByRole("combobox", { name: "Inlet service" }), "gas");
    await user.type(screen.getByRole("textbox", { name: "Gas pressure drop ratio factor xT" }), "0.7{Enter}");
    expect(currentDoc().units[0].options?.valve_sizing).toBe("gas");
    expect(currentDoc().units[0].specs?.valve_xt).toEqual({ value: 0.7, unit: "1" });
  });

  it("selects a partial condenser on the rigorous column", async () => {
    const doc = { ...emptyFlowsheet("column"), units: [{ id: "COL", type: "distillation_column" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    const condenser = screen.getByRole("combobox", { name: "Condenser type" });
    expect(condenser).toHaveValue("total");
    await userEvent.setup().selectOptions(condenser, "partial");
    expect(currentDoc().units[0].options?.condenser_type).toBe("partial");
  });

  it("sets the stage of a connected secondary column feed", async () => {
    const doc = { ...emptyFlowsheet("column"),
      units: [{ id: "F", type: "feed" }, { id: "COL", type: "distillation_column" }],
      streams: [{ id: "S1", from: { unit: "F", port: "out" }, to: { unit: "COL", port: "in2" } }],
    };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    const stage = screen.getByRole("textbox", { name: "Feed stage (inlet 2)" });
    expect(screen.queryByRole("textbox", { name: "Feed stage (inlet 3)" })).toBeNull();
    await userEvent.setup().type(stage, "12{Enter}");
    expect(currentDoc().units[1].specs?.feed_stage_in2).toEqual({ value: 12, unit: "1" });
  });

  it("sets the outlet vapour fraction for a thermosiphon reboiler", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("column"), units: [{ id: "COL", type: "distillation_column" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    const reboiler = screen.getByRole("combobox", { name: "Reboiler type" });
    expect(reboiler).toHaveValue("kettle");
    await user.selectOptions(reboiler, "thermosiphon");
    await user.type(screen.getByRole("textbox", { name: "Reboiler outlet vapour fraction" }), "0.2{Enter}");
    expect(currentDoc().units[0].options?.reboiler_type).toBe("thermosiphon");
    expect(currentDoc().units[0].specs?.reboiler_vapor_fraction).toEqual({ value: 0.2, unit: "1" });
  });

  it("sets a column purity target in place of a fixed reflux ratio", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("column"), units: [{ id: "COL", type: "distillation_column" }],
      components: [{ id: "benzene", name: "Benzene", cas: "71-43-2" }] };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    await user.selectOptions(screen.getByRole("combobox", { name: "Specification mode" }), "purity");
    await user.selectOptions(screen.getByRole("combobox", { name: "Target component" }), "benzene");
    await user.type(screen.getByRole("textbox", { name: "Target fraction" }), "0.9{Enter}");
    expect(screen.queryByRole("textbox", { name: "Reflux ratio" })).toBeNull();
    expect(currentDoc().units[0].options).toMatchObject({ column_target_metric: "purity", column_target_component: "benzene" });
    expect(currentDoc().units[0].specs?.column_target_fraction).toEqual({ value: 0.9, unit: "1" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Specification mode" }), "recovery");
    await user.type(screen.getByRole("textbox", { name: "Lower distillate rate" }), "40{Enter}");
    expect(currentDoc().units[0].specs?.target_distillate_min).toEqual({ value: 40, unit: "mol/s" });
  });

  it("sets the stage and rate for a connected side draw", async () => {
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("column"),
      units: [{ id: "COL", type: "distillation_column" }, { id: "P", type: "product" }],
      streams: [{ id: "S1", from: { unit: "COL", port: "liquid_side_draw" }, to: { unit: "P", port: "in" } }],
    };
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "COL" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, doc);
    await user.type(screen.getByRole("textbox", { name: "Liquid draw stage" }), "14{Enter}");
    await user.type(screen.getByRole("textbox", { name: "Liquid draw rate" }), "7{Enter}");
    expect(currentDoc().units[0].specs).toMatchObject({
      liquid_side_draw_stage: { value: 14, unit: "1" },
      liquid_side_draw_rate: { value: 7, unit: "mol/s" },
    });
    expect(screen.queryByRole("textbox", { name: "Vapour draw rate" })).toBeNull();
  });

  it("edits flash specs as exclusive choices", async () => {
    const user = userEvent.setup();
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "F-1" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, flashDrum());
    const thermal = screen.getByRole("group", { name: "Outlet condition" });
    await user.type(within(thermal).getByRole("textbox", { name: "Temperature" }), "368,15{Enter}");
    expect(currentDoc().units[1].specs).toEqual({
      pressure: { value: 101325, unit: "Pa" }, temperature: { value: 368.15, unit: "K" } });
    expect(within(thermal).getByRole("textbox", { name: "Duty" })).toHaveValue("");
    await user.type(within(thermal).getByRole("textbox", { name: "Duty" }), "0{Enter}");
    expect(currentDoc().units[1].specs?.temperature).toBeUndefined();
    expect(currentDoc().units[1].specs?.duty).toEqual({ value: 0, unit: "W" });
  });

  it("leaves the alternatives empty and reports a required input when a value is cleared", async () => {
    const user = userEvent.setup();
    const panel = <SidePanel selection={{ kind: "unit", id: "F-1" }} issues={null} onDeleted={() => {}} />;
    const doc = flashDrum();
    renderWithApp(<>{panel}<DocProbe /></>, doc);
    const thermal = screen.getByRole("group", { name: "Outlet condition" });
    const duty = within(thermal).getByRole("textbox", { name: "Duty" });
    await user.type(duty, "42{Enter}");
    await user.clear(duty);
    await user.type(duty, "{Enter}");
    expect(currentDoc().units[1].specs).toEqual({ pressure: { value: 101325, unit: "Pa" } });
    expect(within(thermal).getAllByRole("textbox").every((input) => (input as HTMLInputElement).value === "")).toBe(true);
    expect(within(thermal).getByRole("status")).toHaveTextContent("Still needed: Outlet condition");
  });

  it("edits feed conditions and normalizes the composition", async () => {
    const user = userEvent.setup();
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "FEED-1" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, flashDrum());
    const feed = screen.getByRole("group", { name: /Feed conditions/ });
    await user.type(within(feed).getByRole("textbox", { name: "Temperature" }), "350{Enter}");
    await user.type(within(feed).getByRole("textbox", { name: "Pressure" }), "101325{Enter}");
    await user.type(within(feed).getByRole("textbox", { name: "Molar flow" }), "100{Enter}");
    await user.type(within(feed).getByRole("textbox", { name: "benzene" }), "1{Enter}");
    await user.type(within(feed).getByRole("textbox", { name: "toluene" }), "3{Enter}");
    expect(within(feed).getByText("Sum: 4.0000")).toBeInTheDocument();
    await user.click(within(feed).getByRole("button", { name: "Normalize" }));
    expect(currentDoc().streams[0].state).toEqual({
      temperature: { value: 350, unit: "K" },
      pressure: { value: 101325, unit: "Pa" },
      molar_flow: { value: 100, unit: "mol/s" },
      mole_fractions: { benzene: 0.25, toluene: 0.75 },
    });
  });

  it("shows translated engine issues for the selected unit, including its feed stream", async () => {
    const issues: EngineIssue[] = [
      { severity: "error", code: "missing_spec", message_key: "issues.missing_spec",
        target: { kind: "stream", id: "S1" }, params: { target: "S1", spec: "temperature / vapor_fraction" } },
      { severity: "error", code: "unconnected_port", message_key: "issues.unconnected_port",
        target: { kind: "unit", id: "F-1" }, params: { target: "F-1", port: "vapor" } },
    ];
    renderWithApp(<SidePanel selection={{ kind: "unit", id: "FEED-1" }} issues={issues} onDeleted={() => {}} />, flashDrum(),
      () => fakeEngine(() => issues));
    expect(screen.getByText("S1: Temperature / Vapour fraction is missing.")).toBeInTheDocument();
    expect(screen.queryByText(/port "vapor"/)).toBeNull();
  });

  it("starts a message without a unit with a capital letter", async () => {
    const issue: EngineIssue = { severity: "error", code: "pipe_pressure", message_key: "issues.pipe_pressure", target: null, params: { position: 5 } };
    expect(issueText(i18n.t, issue)).toMatch(/^The pressure falls to zero about 5 m/);
    await i18n.changeLanguage("tr");
    expect(issueText(i18n.t, issue)).toMatch(/^Basınç girişten/);
  });

  it("names a tool by its title", () => {
    const text = (id: string) => issueText(i18n.t, { severity: "error", code: "out_of_range", message_key: "issues.out_of_range", target: null, params: { target: id, spec: "temperature" } });
    expect(text("shell_tube")).not.toContain("shell_tube");
    expect(text("My_unit")).toMatch(/^My_unit: /);
  });

  it("names a missing input in words", () => {
    const text = (spec: string) => issueText(i18n.t, { severity: "error", code: "missing_spec", message_key: "issues.missing_spec", target: { kind: "stream", id: "S1" }, params: { target: "S1", spec } });
    expect(text("mole_fractions")).toBe("S1: Composition is missing.");
    expect(text("motor_output_required")).not.toContain("_");
  });

  it("asks to connect splitter outlets before fractions", () => {
    renderWithApp(<SidePanel selection={{ kind: "unit", id: "SP-1" }} issues={[]} onDeleted={() => {}} />, flashDrum());
    expect(screen.getByText("Connect at least two outlets.")).toBeInTheDocument();
    expect(screen.getByText("Nothing missing.")).toBeInTheDocument();
  });
});

describe("reactor and column editors", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  const hda = (): Flowsheet => ({
    ...emptyFlowsheet("t"),
    components: [
      { id: "toluene", name: "toluene", cas: "108-88-3" }, { id: "hydrogen", name: "hydrogen", cas: "1333-74-0" },
      { id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "methane", name: "methane", cas: "74-82-8" },
    ],
    units: [{ id: "R-1", type: "conversion_reactor" }, { id: "T-1", type: "shortcut_column" }],
    streams: [],
  });

  it("edits reactions: stoichiometry, key and conversion", async () => {
    const user = userEvent.setup();
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "R-1" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, hda());
    await user.click(screen.getByRole("button", { name: "Add reaction" }));
    const box = screen.getByRole("group", { name: "Reactions" });
    for (const [name, v] of [["toluene", "-1"], ["hydrogen", "-1"], ["benzene", "1"], ["methane", "1"]]) {
      await user.type(within(box).getByRole("textbox", { name: `ν ${name}` }), `${v}{Enter}`);
    }
    await user.selectOptions(within(box).getByRole("combobox", { name: "Key component" }), "toluene");
    const conv = within(box).getByRole("textbox", { name: "Conversion of key" });
    await user.clear(conv);
    await user.type(conv, "0,75{Enter}");
    expect(currentDoc().units[0].options).toEqual({ reactions: [{
      stoichiometry: { toluene: -1, hydrogen: -1, benzene: 1, methane: 1 }, key: "toluene", conversion: 0.75 }] });
    await user.click(within(box).getByRole("button", { name: "Remove reaction 1" }));
    expect(currentDoc().units[0].options).toEqual({ reactions: [] });
  });

  it("sets the column key components", async () => {
    const user = userEvent.setup();
    renderWithApp(<><SidePanel selection={{ kind: "unit", id: "T-1" }} issues={null} onDeleted={() => {}} /><DocProbe /></>, hda());
    await user.selectOptions(screen.getByRole("combobox", { name: "Light key" }), "benzene");
    await user.selectOptions(screen.getByRole("combobox", { name: "Heavy key" }), "toluene");
    expect(currentDoc().units[1].options).toEqual({ light_key: "benzene", heavy_key: "toluene" });
  });
});
