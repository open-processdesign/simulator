import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { pretty } from "./ElectrolyteTool";

const q = (value: number, unit: string) => ({ value, unit });
const answer: AnalysisResult = { ok: true, issues: [], temperature: 298.15, values: { ph: q(6.59, "1"), water_activity: q(0.7529, "1") },
  species_table: [{ species: "Na+", molality: q(6.127, "mol/kg"), activity_coefficient: 1.008, enthalpy_of_formation: q(-240100, "J/mol"), gibbs_energy_of_formation: null, ionic_conductivity: q(0.00501, "S*m2/mol") }],
  minerals: [{ solid: "Halite", formula: "NaCl", saturation_index: 0, amount: q(0.873, "mol") }],
  columns: { temperature: { unit: "K", values: [298.15, 323.15, 353.15] }, solubility_0: { unit: "mol/kg", values: [6.13, 6.27, 6.52], label: "Halite · NaCl" } } };

describe("electrolyte solution (T187)", () => {
  it("writes formulas and charges", () => {
    expect(["Na2SO4:10H2O", "SO4-2", "Ca(NO3)2", "Cl-"].map(pretty)).toEqual(["Na₂SO₄·10H₂O", "SO₄²⁻", "Ca(NO₃)₂", "Cl⁻"]);
  });

  it("asks for amounts and shows solubility, solids and species", async () => {
    const calculate = vi.fn(async (..._: unknown[]) => answer);
    renderWithApp(<AnalysisPage />, structuredClone(EXAMPLES[0].doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
    fireEvent.click(screen.getByRole("button", { name: "Electrolyte solution" }));
    fireEvent.change(screen.getByLabelText("Curve"), { target: { value: "solubility" } });
    const run = screen.getByRole("button", { name: "Calculate" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Substance" }));
    expect(run).toBeDisabled();
    const amount = screen.getAllByRole("textbox", { name: /^Amount/ })[1];
    fireEvent.change(amount, { target: { value: "0.5" } });
    fireEvent.blur(amount);
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    expect(await screen.findByText("Na⁺")).toBeInTheDocument();
    expect(screen.getByText("0.8730")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Solubility over temperature" })).toBeInTheDocument();
    expect(calculate).toHaveBeenCalledWith("electrolytes", null, { type: "solubility", temperature: 298.15, end_temperature: 353.15, pressure: 101325,
      substances: [{ formula: "NaCl", molality: 1 }, { formula: "KCl", molality: 0.5 }] });
  });
});
