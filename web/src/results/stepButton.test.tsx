import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import type { EngineResult } from "@/engine/bootstrap";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { RunResults, Trace } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { EconomicsSection } from "./EconomicsSection";
import { findStep } from "./findStep";
import { ResultsPage } from "./ResultsPage";
import { RunButton } from "./RunButton";
import { StreamTable } from "./StreamTable";
import { UnitResultCards } from "./UnitResults";

const q = (value: number, unit: string) => ({ value, unit });
const state = { temperature: q(300, "K"), pressure: q(1e5, "Pa"), molar_flow: q(2, "mol/s"), mole_fractions: { water: 1 } };
const doc: Flowsheet = {
  ...emptyFlowsheet("t"),
  components: [{ id: "water", name: "water", cas: "7732-18-5" }],
  units: [{ id: "A", type: "feed" }, { id: "H-1", type: "heater", specs: { temperature: q(350, "K") } }, { id: "B", type: "product" }],
  streams: [{ id: "S1", from: { unit: "A", port: "out" }, to: { unit: "H-1", port: "in" }, state }, { id: "S2", from: { unit: "H-1", port: "out" }, to: { unit: "B", port: "in" } }],
};
// Display-only numbers; real ones come from the engine.
const results: RunResults = {
  engine: "reference", engine_version: "x", converged: true,
  units: { "H-1": { temperature: q(350, "K"), duty: q(5000, "W"), pressure_ratio: q(0.9, "1") } },
  streams: { S1: { ...state, density: q(996, "kg/m3") }, S2: { ...state, temperature: q(350, "K"), density: q(973, "kg/m3"), viscosity: q(0.001, "Pa*s") } },
  traces: { "H-1": { steps: [
    { key: "common.pressure_spec", values: { pressure_in: q(1e5, "Pa"), pressure: q(1e5, "Pa") } },
    { key: "common.energy_balance", values: { temperature: q(350, "K"), duty: q(5000, "W") } }] } },
};
const density = (value: number): Trace => ({ steps: [
  { key: "stream.molar_mass", values: { molar_mass: q(0.018, "kg/mol") } },
  { key: "stream.density_method", values: { density: q(value, "kg/m3"), volumetric_flow: q(1, "m3/s") } }] });
const solved = { converged: true, engine: "reference", engine_version: "x", document: { results }, issues: [],
  traces: { "stream/S1": density(996), "stream/S2": density(973) } } as unknown as EngineResult;
const ask = (label: string) => screen.getByRole("button", { name: `How it was calculated: ${label}` });

describe("from a result to its calculation (T1410)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); window.location.hash = ""; });

  it("finds the step that gives a number, never one with another number", () => {
    const trace: Trace = { steps: [
      { key: "a", values: { duty: q(1, "W") } }, { key: "b", values: { T: q(300, "K"), duty: q(2, "W") } }, { key: "c", values: { duty: q(2, "W"), area: q(3, "m2") } }] };
    const index = (name: string, value?: number) => findStep({ id: "", label: "", name, value, sources: [{ label: "x" }, { label: "y", trace }] })?.index;
    expect(index("duty", 2)).toBe(1);
    expect(index("duty", 1)).toBe(0);
    expect(index("duty", 5)).toBeUndefined();
    expect(index("T", 300)).toBe(1);
    expect(index("values")).toBeUndefined();
  });

  it("opens the step of a stream with the keyboard, for the stream that is chosen", async () => {
    const user = userEvent.setup();
    window.location.hash = "#/results/streams";
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, () => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 5 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByRole("rowheader", { name: "Density" })).toBeInTheDocument();
    ask("Density").focus();
    await user.keyboard("{Enter}");
    const dialog = await screen.findByRole("dialog", { name: "How it was calculated: Density" });
    expect(within(dialog).getByText("Step 2 of 2 · Stream S1")).toBeInTheDocument();
    expect(within(dialog).getByText("996.000")).toBeInTheDocument();
    await user.selectOptions(within(dialog).getByLabelText("Stream"), "S2");
    expect(within(dialog).getByText("973.000")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    // The unit sets the state of a stream; a feed has the numbers of the user; viscosity has no step.
    await user.click(ask("Temperature"));
    expect(await screen.findByRole("dialog")).toHaveTextContent("This number was entered, not calculated.");
    await user.selectOptions(screen.getByLabelText("Stream"), "S2");
    expect(screen.getByRole("dialog")).toHaveTextContent("Step 2 of 2 · H-1");
    await user.click(screen.getByRole("button", { name: "Close" }));
    await user.click(ask("Viscosity"));
    expect(await screen.findByRole("dialog")).toHaveTextContent("This number has no calculation step of its own.");
  });

  it("asks for a run when the numbers come from a file", async () => {
    renderWithApp(<StreamTable doc={doc} results={results} />, doc);
    await userEvent.setup().click(ask("Density"));
    expect(await screen.findByRole("dialog")).toHaveTextContent("Run the flowsheet to see them.");
  });

  it("opens the step of a unit result and says when there is none", async () => {
    const user = userEvent.setup();
    renderWithApp(<UnitResultCards doc={doc} results={results} />, doc);
    await user.click(ask(i18n.t("flowsheet.specs.duty")));
    expect(await screen.findByRole("dialog")).toHaveTextContent("Q = F · (h_out − h_in)");
    await user.click(screen.getByRole("button", { name: "Close" }));
    await user.click(ask(i18n.t("flowsheet.specs.temperature")));
    expect(await screen.findByRole("dialog")).toHaveTextContent("entered, not calculated");
    await user.click(screen.getByRole("button", { name: "Close" }));
    await user.click(ask(i18n.t("flowsheet.specs.pressure_ratio", { defaultValue: "pressure_ratio" })));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("no calculation step of its own");
    // The other steps of the unit are one press away.
    await user.click(within(dialog).getByText("All steps: H-1"));
    expect(await within(dialog).findByRole("group", { name: "Calculation of H-1" })).toBeInTheDocument();
  });

  it("opens the step of each figure of the economics", async () => {
    const user = userEvent.setup();
    const input = { currency: "EUR", reference_purchase_cost: 1e5, reference_cepci: 400, estimate_cepci: 800, installation_factor: 3, other_capex: 5e4,
      annual_opex: 1e5, annual_revenue: 3e5, operating_years: 10, discount_rate: 0.1 };
    renderWithApp(<EconomicsSection />, { ...doc, economics: input });
    for (const [name, n] of [["purchase_cost", 1], ["installed_cost", 2], ["total_capex", 3], ["annual_net_cash_flow", 4], ["npv", 6]] as const) {
      await user.click(ask(i18n.t(`economics.${name}`)));
      expect(await screen.findByRole("dialog")).toHaveTextContent(`Step ${n} of 6`);
      await user.click(screen.getByRole("button", { name: "Close" }));
    }
    await user.click(ask(i18n.t("economics.annual_opex")));
    expect(await screen.findByRole("dialog")).toHaveTextContent("entered, not calculated");
  });
});
