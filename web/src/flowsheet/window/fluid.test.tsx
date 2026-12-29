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

  it("fills the table of a component splitter at once and shows what goes to the bottom", () => {
    open(doc("component_splitter", ["top", "bottom"]));
    const window_ = within(screen.getByRole("dialog"));
    fireEvent.click(window_.getByRole("button", { name: "Set all to 1" }));
    expect(unit().options.recoveries).toEqual({ ethanol: 1, water: 1 });
    enter(window_.getByRole("textbox", { name: "water" }) as HTMLInputElement, "0.25");
    expect(window_.getByLabelText("water, To the bottom")).toHaveTextContent("0.75");
  });
});
