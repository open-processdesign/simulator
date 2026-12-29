import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { SettingsWindow } from "../SettingsWindow";

const doc = (type: string): Flowsheet => ({ ...emptyFlowsheet("Reactors"), units: [{ id: "U", type }],
  components: [{ id: "toluene", name: "toluene" }, { id: "hydrogen", name: "hydrogen" }, { id: "benzene", name: "benzene" }, { id: "methane", name: "methane" }] });
const Probe = () => <pre data-testid="unit">{JSON.stringify(useFlowsheet().doc.units[0])}</pre>;
const open = (type: string) => renderWithApp(<><SettingsWindow target={{ kind: "unit", id: "U" }} issues={null} onClose={() => {}} onTab={() => {}} /><Probe /></>, doc(type));
const unit = () => JSON.parse(screen.getByTestId("unit").textContent!);
const window_ = () => within(screen.getByRole("dialog"));
const enter = (name: string, value: string) => { const input = window_().getByRole("textbox", { name }); fireEvent.change(input, { target: { value } }); fireEvent.blur(input); };
const HDA = { toluene: -1, hydrogen: -1, benzene: 1, methane: 1 };

describe("windows of the reactors (T1458)", () => {
  it.each(["conversion_reactor", "equilibrium_reactor", "cstr", "pfr"])("%s takes the coefficients in a table and writes the reaction", (type) => {
    open(type);
    fireEvent.click(window_().getByRole("button", { name: "Add reaction" }));
    for (const [name, value] of Object.entries(HDA)) enter(`ν ${name}`, String(value));
    expect(unit().options.reactions[0].stoichiometry).toEqual(HDA);
    expect(window_().getByText("toluene + hydrogen → benzene + methane")).toBeVisible();
    if (type === "cstr" || type === "pfr") {
      enter("Order in toluene", "1");
      enter("Order in hydrogen", "0.5");
      expect(unit().options.reactions[0].orders).toEqual({ toluene: 1, hydrogen: 0.5 });
    }
    enter("ν methane", "");
    expect(unit().options.reactions[0].stoichiometry).toEqual({ toluene: -1, hydrogen: -1, benzene: 1 });
  });

  it("offers adiabatic as a way to give the thermal condition", () => {
    open("conversion_reactor");
    enter("Temperature", "900");
    fireEvent.click(window_().getByRole("checkbox", { name: "Adiabatic" }));
    expect(unit().specs).toEqual({ duty: { value: 0, unit: "W" } });
    enter("Temperature", "900");
    expect(window_().getByRole("checkbox", { name: "Adiabatic" })).not.toBeChecked();
  });

  it("asks a Gibbs reactor for its temperature only", () => {
    open("gibbs_reactor");
    enter("Temperature", "900");
    expect(window_().queryByRole("checkbox", { name: "Adiabatic" })).toBeNull();
    expect(window_().getByRole("status")).toHaveTextContent("Ready");
  });
});
