import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { SettingsWindow } from "../SettingsWindow";

const doc = (type: string, outlets: string[]): Flowsheet => ({ ...emptyFlowsheet("Fluid"),
  components: [{ id: "ethanol", name: "ethanol" }, { id: "water", name: "water" }],
  units: [{ id: "U", type }, ...outlets.map((p) => ({ id: `P-${p}`, type: "product" }))],
  streams: outlets.map((p) => ({ id: `S-${p}`, from: { unit: "U", port: p }, to: { unit: `P-${p}`, port: "in" } })) });
function Probe() {
  const { doc } = useFlowsheet();
  return <pre data-testid="unit">{JSON.stringify(doc.units[0])}</pre>;
}
const open = (flowsheet: Flowsheet) => renderWithApp(<><SettingsWindow target={{ kind: "unit", id: "U" }} issues={null} onClose={() => {}} onTab={() => {}} /><Probe /></>, flowsheet);
const unit = () => JSON.parse(screen.getByTestId("unit").textContent!);
const field = (name: string) => screen.getByRole("dialog").querySelector<HTMLInputElement>(`[data-field="${name}"]`)!;
const enter = (input: HTMLInputElement, value: string) => { fireEvent.change(input, { target: { value } }); fireEvent.blur(input); };

describe("windows of the fluid equipment (T1455)", () => {
  it("gives every outlet of a splitter a field and writes the rest into the open one", () => {
    open(doc("splitter", ["out1", "out2", "out3"]));
    enter(field("split_out1"), "0.5");
    enter(field("split_out2"), "0.3");
    expect(field("split_out3")).toHaveAttribute("placeholder", "0.2000");
    // A value for the open outlet opens another one, in one step.
    enter(field("split_out3"), "0.4");
    expect(Object.keys(unit().specs).sort()).toEqual(["split_out1", "split_out3"]);
    expect(field("split_out2")).toHaveAttribute("placeholder", "0.1000");
  });

  it("divides a splitter by molar or mass flow, and says that this is not validated (T1554)", () => {
    open(doc("splitter", ["out1", "out2"]));
    enter(field("split_out1"), "0.5");
    const by = screen.getByRole("combobox", { name: "Split by" });
    fireEvent.change(by, { target: { value: "mass_flow_" } });
    expect(unit().specs ?? {}).toEqual({});
    enter(field("mass_flow_out2"), "36");
    expect(Object.keys(unit().specs)).toEqual(["mass_flow_out2"]);
    expect(unit().specs.mass_flow_out2).toEqual({ value: 36, unit: "kg/s" });
    // The last open outlet opens the other one, in the same basis.
    enter(field("mass_flow_out1"), "18");
    expect(Object.keys(unit().specs)).toEqual(["mass_flow_out1"]);
    expect(screen.getByRole("note")).toHaveTextContent("Not validated");
  });

  it("takes the pressure ratio or the shaft power of a pump, and switches it off without losing them (T1554)", () => {
    open(doc("pump", ["out"]));
    expect(screen.queryByRole("note")).toBeNull();
    enter(field("pressure_ratio"), "4");
    expect(unit().specs).toEqual({ pressure_ratio: { value: 4, unit: "1" } });
    expect(screen.getByRole("note")).toHaveTextContent("Not validated");
    fireEvent.click(screen.getByRole("checkbox", { name: /Switched off/ }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Calculate the NPSH available" }));
    expect(unit()).toMatchObject({ specs: { pressure_ratio: { value: 4 } }, options: { switched_off: true, npsh: true } });
    fireEvent.click(screen.getByRole("checkbox", { name: /Switched off/ }));
    expect(unit().options.switched_off).toBeUndefined();
  });

  it("offers the offsets of a heater as differences of temperature (T1554)", () => {
    open(doc("heater", ["out"]));
    enter(field("superheat"), "10");
    expect(unit().specs).toEqual({ superheat: { value: 10, unit: "K" } });
    enter(field("temperature_change"), "-15");
    expect(unit().specs).toEqual({ temperature_change: { value: -15, unit: "K" } });
  });

  it("fills the table of a component splitter at once and shows what goes to the bottom", () => {
    open(doc("component_splitter", ["top", "bottom"]));
    const window_ = within(screen.getByRole("dialog"));
    fireEvent.click(window_.getByRole("button", { name: "Set all to 1" }));
    expect(unit().options.recoveries).toEqual({ ethanol: 1, water: 1 });
    enter(window_.getByRole("textbox", { name: "water" }) as HTMLInputElement, "0.25");
    expect(window_.getByLabelText("water, To the bottom")).toHaveTextContent("0.75");
  });

  it("gives a column its condenser, pumps and heat loss, and drops the subcooling with a partial condenser (T1554)", () => {
    open(doc("distillation_column", ["distillate", "bottoms"]));
    enter(field("condenser_subcooling"), "5");
    enter(field("reflux_pump_pressure"), "4");
    enter(field("heat_loss_area"), "60");
    expect(unit().specs.condenser_subcooling).toEqual({ value: 5, unit: "K" });
    expect(unit().specs.heat_loss_area).toEqual({ value: 60, unit: "m2" });
    expect(screen.getByRole("note")).toHaveTextContent("Not validated");
    fireEvent.change(field("condenser_type"), { target: { value: "partial" } });
    expect(unit().specs.condenser_subcooling).toBeUndefined();
    expect(field("condenser_subcooling")).toBeNull();
    expect(unit().specs.reflux_pump_pressure).toBeDefined();
  });
});
