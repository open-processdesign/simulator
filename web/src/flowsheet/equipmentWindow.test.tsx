import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useRun } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection, type SettingsTarget } from "@/state/SelectionProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UNITS, type UnitDef } from "./catalog";
import { unitModel } from "./models";
import { SettingsWindow } from "./SettingsWindow";

const first: SettingsTarget = { kind: "unit", id: "U" };

function Host() {
  const { settings, setSettings } = useSelection();
  const { doc, undo, redo } = useFlowsheet();
  const { start } = useRun();
  const target = settings ?? first;
  return <>
    <SettingsWindow target={target} issues={null} onClose={() => {}} onTab={(tab) => setSettings({ ...target, tab })} />
    <button onClick={undo}>Undo</button><button onClick={redo}>Redo</button>
    <button onClick={() => void start()}>Run case</button>
    <pre data-testid="document">{JSON.stringify(doc)}</pre>
  </>;
}

const dialog = () => screen.getByRole("dialog");
const inside = () => within(dialog());
const field = (name: string) => dialog().querySelector<HTMLInputElement>(`input[data-field="${name}"]`);
const stored = (): Flowsheet => JSON.parse(screen.getByTestId("document").textContent!);
const fixture = ({ type, inlets, outlets }: UnitDef): Flowsheet => ({
  ...emptyFlowsheet("Equipment"),
  components: [{ id: "water", name: "Water" }],
  units: [{ id: "U", type }, ...inlets.map((p) => ({ id: `F-${p}`, type: "feed" })),
    ...outlets.map((p) => ({ id: `P-${p}`, type: "product" }))],
  streams: [...inlets.map((p) => ({ id: `S-I-${p}`, from: { unit: `F-${p}`, port: "out" }, to: { unit: "U", port: p } })),
    ...outlets.map((p) => ({ id: `S-O-${p}`, from: { unit: "U", port: p }, to: { unit: `P-${p}`, port: "in" } }))],
});

beforeEach(async () => { await i18n.changeLanguage("en"); });

describe("equipment windows", () => {
  it.each(UNITS)("$type exposes all catalogued inputs and connections", (def) => {
    renderWithApp(<Host />, fixture(def));
    expect(inside().getByRole("tab", { name: "Inputs", selected: true })).toBeVisible();
    for (const { options } of def.groups) {
      for (const name of options) expect(field(name), name).toBeVisible();
    }
    for (const port of [...def.inlets, ...def.outlets]) {
      expect(dialog().querySelector(`[data-port="${port}"]`), port).toHaveTextContent(i18n.t(`flowsheet.ports.${port}`));
    }
    const model = unitModel(def.type);
    const settings = model?.settings ?? [];
    for (const setting of settings) {
      if ("when" in setting && setting.when) {
        const [option, value] = setting.when;
        fireEvent.change(inside().getByRole("combobox", { name: i18n.t(`unit_models.${option}`) }), { target: { value } });
      }
      if ("spec" in setting) expect(field(setting.spec), setting.spec).toBeVisible();
      else if ("option" in setting || "component" in setting) {
        const option = "option" in setting ? setting.option : setting.component;
        expect(inside().getByRole("combobox", { name: i18n.t(`unit_models.${option}`) })).toBeVisible();
      } else {
        const title = "table" in setting ? setting.table : setting.perComponent;
        expect(inside().getByText(i18n.t(`unit_models.${title}`), { exact: true })).toBeVisible();
      }
    }
    if (def.type === "splitter") {
      expect(field("split_out1")).toBeVisible();
      expect(field("split_out2")).toBeVisible();
    }
    if (def.type === "distillation_column") {
      expect(inside().getByRole("combobox", { name: "Condenser type" })).toBeVisible();
      for (const name of ["feed_stage_in2", "feed_stage_in3", "liquid_side_draw_stage", "liquid_side_draw_rate", "vapor_side_draw_stage", "vapor_side_draw_rate"]) {
        expect(field(name), name).toBeVisible();
      }
    }
  });

  it("replaces an alternative atomically, advances with Enter and supports undo and redo", async () => {
    const user = userEvent.setup();
    renderWithApp(<Host />, fixture(UNITS.find((u) => u.type === "heater")!));
    await user.type(field("temperature")!, "350{Enter}");
    expect(field("duty")).toHaveFocus();
    await user.keyboard("0{Enter}");
    expect(stored().units[0].specs).toEqual({ duty: { value: 0, unit: "W" } });
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(stored().units[0].specs).toEqual({ temperature: { value: 350, unit: "K" } });
    await user.click(screen.getByRole("button", { name: "Redo" }));
    expect(field("duty")).toHaveValue("0");
    expect(field("temperature")).toHaveValue("");
  });

  it("can add more than one component while editing equipment", async () => {
    const doc = fixture(UNITS.find((u) => u.type === "shortcut_column")!);
    renderWithApp(<Host />, { ...doc, components: [] });
    for (const component of ["ethanol", "water"]) {
      const picker = inside().getByRole("searchbox", { name: "Add component" });
      fireEvent.change(picker, { target: { value: component } });
      fireEvent.keyDown(picker, { key: "Enter" });
    }
    expect(stored().components.map(({ id }) => id)).toEqual(["ethanol", "water"]);
    expect(inside().getByRole("combobox", { name: "Light key" })).toBeVisible();
  });

  it("keeps an assignment's locked alternative intact", () => {
    const doc = fixture(UNITS.find((u) => u.type === "pump")!);
    doc.units[0].specs = { pressure: { value: 150000, unit: "Pa" } };
    doc.assignment = { title: "Pump", inputs: [{ kind: "unit", id: "U", name: "pressure_increase" }], targets: [] };
    renderWithApp(<Host />, doc);
    expect(field("pressure")).toBeDisabled();
    expect(field("pressure_increase")).toBeDisabled();
    expect(stored().units[0].specs?.pressure?.value).toBe(150000);
  });

  it("displays current product and stream results in matching rows", async () => {
    const user = userEvent.setup();
    renderWithApp(<Host />, fixture(UNITS.find((u) => u.type === "product")!), () => ({
      ...fakeEngine(),
      simulate: async () => ({
        ms: 1, result: { converged: true, engine: "fake", engine_version: "fake", issues: [],
          document: { results: { converged: true, engine: "fake", engine_version: "fake", units: {}, streams: { "S-I-in": { molar_flow: { value: 3, unit: "mol/s" }, mole_fractions: { water: 1 } } } } } },
      }),
    }));
    await user.click(screen.getByRole("button", { name: "Run case" }));
    await user.click(inside().getByRole("tab", { name: "Results" }));
    const product = await inside().findByRole("rowheader", { name: "Molar flow" });
    expect(product.closest("tr")).toHaveTextContent(/3.*mol/);
    const shown = product.closest("tr")?.textContent;
    await user.click(inside().getByRole("tab", { name: "Inputs" }));
    await user.click(inside().getByRole("button", { name: "S-I-in" }));
    await user.click(inside().getByRole("tab", { name: "Results" }));
    const stream = inside().getByRole("rowheader", { name: "Molar flow" });
    expect(stream.closest("tr")?.textContent).toBe(shown);
  });

  it("keeps read-only inputs disabled while allowing connected streams to open", async () => {
    const user = userEvent.setup();
    renderWithApp(<Host />, fixture(UNITS.find((u) => u.type === "pump")!), fakeEngine, { readOnly: true });
    expect(field("pressure")).toBeDisabled();
    await user.click(inside().getByRole("button", { name: "S-I-in" }));
    expect(dialog()).toHaveAccessibleName("Settings of S-I-in");
    expect(field("pressure")).toBeDisabled();
  });

  it.each([
    ["heater", { duty: { value: 5000, unit: "W" }, vapor_fraction: { value: 0.4, unit: "1" } }, undefined],
    ["pump", { power: { value: 5000, unit: "W" } }, "Power"],
  ])("%s: a value shown in grey in its input is not repeated below", async (type, found, left) => {
    const user = userEvent.setup();
    renderWithApp(<Host />, fixture(UNITS.find((d) => d.type === type)!), () => ({ ...fakeEngine(),
      simulate: async () => ({ ms: 1, result: { converged: true, engine: "fake", engine_version: "fake", issues: [], document: { results: { converged: true, engine: "fake", engine_version: "fake", streams: {}, units: { U: found } } } } }) }));
    expect(inside().queryByRole("region", { name: "Calculated" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Run case" }));
    if (left) return expect(await inside().findByRole("region", { name: "Calculated" })).toHaveTextContent(left);
    await vi.waitFor(() => expect(field("duty")!.placeholder).not.toBe(""));
    expect(inside().queryByRole("region", { name: "Calculated" })).toBeNull();
  });
});
