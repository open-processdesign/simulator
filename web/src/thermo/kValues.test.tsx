import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { ThermoPage } from "@/pages/ThermoPage";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { renderWithApp } from "@/test/render";
import { parseKTable, showKTable } from "./kTable";

const doc = (thermo: Flowsheet["thermo"]): Flowsheet => ({ ...emptyFlowsheet("t"), thermo, components: [{ id: "a", name: "benzene" }, { id: "b", name: "toluene" }] });
function Saved() { return <output data-testid="saved">{JSON.stringify(useFlowsheet().doc.thermo)}</output>; }
const saved = () => JSON.parse(screen.getByTestId("saved").textContent!) as Flowsheet["thermo"];

beforeEach(async () => { await i18n.changeLanguage("en"); });

it("reads pairs with decimal commas, tabs and semicolons, and names the lines it cannot read", () => {
  expect(parseKTable("360\t0,9\n\n350; 0.7\n370 1,2")).toEqual({ points: [{ temperature: 350, k: 0.7 }, { temperature: 360, k: 0.9 }, { temperature: 370, k: 1.2 }], bad: [] });
  expect(parseKTable("350 0.7\n350 0.8\n360 -1\nx y\n370").bad).toEqual([2, 3, 4, 5]);
  expect(parseKTable(showKTable([{ temperature: 350.5, k: 0.7 }])).points).toEqual([{ temperature: 350.5, k: 0.7 }]);
});

it("stores a table, an equation and Raoult's law per component", async () => {
  const user = userEvent.setup();
  renderWithApp(<><ThermoPage /><Saved /></>, doc({ package: "KVALUE" }));
  const [first] = within(screen.getByRole("region", { name: "K-values" })).getAllByRole("group");
  const form = within(first).getByRole("combobox");
  await user.selectOptions(form, "table");
  const box = within(first).getByRole("textbox");
  await user.type(box, "350 0.7");
  await user.tab();
  expect(within(first).getByText("Enter at least two temperatures.")).toBeInTheDocument();
  await user.type(box, "\n360 0,9");
  await user.tab();
  await waitFor(() => expect(saved().k_values).toEqual([{ component: "a", pressure: 101325, points: [{ temperature: 350, k: 0.7 }, { temperature: 360, k: 0.9 }] }]));
  await user.selectOptions(form, "equation");
  await user.clear(within(first).getByRole("textbox", { name: "b, benzene" }));
  await user.type(within(first).getByRole("textbox", { name: "b, benzene" }), "-3500{Enter}");
  await waitFor(() => expect(saved().k_values).toEqual([{ component: "a", pressure: 101325, coefficients: [0, -3500, 0, 0, 0] }]));
  await user.selectOptions(form, "raoult");
  expect(saved().k_values).toEqual([]);
});

it("takes the enthalpy from another method and back", async () => {
  const user = userEvent.setup();
  renderWithApp(<><ThermoPage /><Saved /></>, doc({ package: "NRTL" }));
  const select = screen.getByRole("combobox", { name: "Method for enthalpy, entropy and volume" });
  await user.selectOptions(select, "SRK");
  expect(saved().enthalpy).toBe("SRK");
  await user.selectOptions(select, "Same method as the equilibrium");
  expect(saved()).not.toHaveProperty("enthalpy");
});

it("gives one unit its own method and parameters, and takes them away", async () => {
  const user = userEvent.setup();
  function Units() { return <output data-testid="units">{JSON.stringify(useFlowsheet().doc.units)}</output>; }
  const units = () => JSON.parse(screen.getByTestId("units").textContent!) as Flowsheet["units"];
  renderWithApp(<><ThermoPage /><Saved /><Units /></>, { ...doc({ package: "NRTL" }), units: [{ id: "F-1", type: "flash" }, { id: "FEED", type: "feed" }] });
  await user.selectOptions(screen.getByRole("combobox", { name: "Applies to" }), "F-1");
  expect(screen.getByText("F-1 uses the method and parameters of the flowsheet.")).toBeInTheDocument();
  expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Give this unit its own method" }));
  await user.click(screen.getByRole("radio", { name: /^SRK|^Soave/ }));
  expect(units()[0].thermo?.package).toBe("SRK");
  expect(saved().package).toBe("NRTL");
  await user.click(screen.getByRole("button", { name: "Use the flowsheet's method again" }));
  expect(units()[0]).not.toHaveProperty("thermo");
});
