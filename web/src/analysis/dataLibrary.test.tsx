import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { LIBRARY } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { fakeEngine, renderWithApp } from "@/test/render";
import { emptyFlowsheet } from "@/opd/types";
import { AnalysisPage } from "./AnalysisPage";

// Numbers below only exercise the screen; real records come from the engine.
const source = { publisher: "Example publisher", year: 2000, title: "Example title", url: "https://example.org/a.pdf", location: "Table 1" };
const kinetics = { source, components: { a: "acid", b: "ester" }, stoichiometry: { a: -2, b: 1 }, catalyst: "Resin", validity: { temperature: [340, 380] }, si_units: { A: "1/s" },
  reaction: { stoichiometry: {}, k0: 0.5, Ea: 40000, reverse: { k0: 0.00002, Ea: 41000 } } };
const adsorbed = { source, components: { c: "gas", b: "ester" }, stoichiometry: { c: -1, b: 1 }, catalyst: null, conditions: "Fixed bed", validity: { temperature: null }, si_units: { A: "mol/(s kg_cat Pa^2)" },
  reaction: { stoichiometry: {}, k0: 2, Ea: -20000, equilibrium: { a: 1 }, adsorption: { terms: [{}, {}], exponent: 1 } } };
const steel = { source, material: "example_steel", property: "thermal_conductivity", conditions: "Bar", temperature_range: [300, 500], points: [[300, 14], [500, 18]] };
const stiff = { ...steel, property: "elastic_modulus", temperature_range: [60, 300], points: [[60, 2.1e11], [300, 1.95e11]] };

it("shows each record with its source and asks the engine again for a temperature (T323)", async () => {
  const calculate = vi.fn(async (name: string, _doc: unknown, request: { temperature?: number }) => ({ ok: true, issues: [],
    records: name === "kinetics_library" ? [kinetics, adsorbed] : [{ ...steel, ...(request.temperature ? { value: 16 } : {}) }, { ...stiff, ...(request.temperature ? { value: null } : {}) }] }));
  renderWithApp(<AnalysisPage />, emptyFlowsheet("x"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Data library" }));
  const table = await screen.findByRole("table", { name: "Reaction kinetics" });
  expect(within(table).getByText("2 acid ⇌ ester")).toBeInTheDocument();
  expect(table).toHaveTextContent("Reverse: 2.00e-5 1/s, 41.0 kJ/mol");
  expect(within(table).getAllByRole("link", { name: "Example publisher, 2000" })[0]).toHaveAttribute("href", source.url);
  expect(table).toHaveTextContent("gas ⇌ ester");
  expect(table).toHaveTextContent("Forward: 2 mol/(s·kg·Pa²), -20.0 kJ/mol");
  expect(table).toHaveTextContent("with equilibrium factor, 2 adsorption terms");
  fireEvent.change(screen.getByLabelText("Substance"), { target: { value: "a" } });
  expect(screen.getByRole("table")).not.toHaveTextContent("gas ⇌ ester");
  expect(screen.getByRole("table")).toHaveTextContent("2 acid ⇌ ester");
  fireEvent.change(screen.getByLabelText("Data"), { target: { value: "material_properties" } });
  const metals = await screen.findByRole("table", { name: "Properties of metals" });
  expect(metals).toHaveTextContent("Example steel");
  expect(within(metals).getByRole("row", { name: /Elastic modulus/ })).toHaveTextContent("195.0 … 210.0 GPa");
  const field = screen.getByLabelText("Temperature");
  fireEvent.change(field, { target: { value: "400" } });
  fireEvent.blur(field);
  await waitFor(() => expect(calculate.mock.lastCall![2]).toEqual({ temperature: 400 }));
  await waitFor(() => expect(screen.getByRole("row", { name: /Elastic modulus/ })).toHaveTextContent("Elastic modulus–"));
  expect(new Set(within(screen.getByLabelText("Data")).getAllByRole("option").map((o) => (o as HTMLOptionElement).value))).toEqual(new Set(LIBRARY));
});

it("lists structured packings and marks what the source leaves out (T393)", async () => {
  const packing = { source, name: "Example 250", specific_area: 250, voidage: 0.98, corrugation_angle: Math.PI / 4, corrugation_height: 0.0113, corrugation_base: 0.0226, corrugation_side: null };
  const calculate = vi.fn(async (name: string) => ({ ok: true, issues: [], records: name === "structured_packings" ? [packing] : [kinetics] }));
  renderWithApp(<AnalysisPage />, emptyFlowsheet("x"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Data library" }));
  fireEvent.change(await screen.findByLabelText("Data"), { target: { value: "structured_packings" } });
  const row = within(await screen.findByRole("table", { name: "Structured packings" })).getByRole("row", { name: /Example 250/ });
  expect(within(row).getAllByRole("cell").slice(0, 7).map((cell) => cell.textContent)).toEqual(["Example 250", "250", "0.98", "45", "0.0113", "0.0226", "–"]);
});
