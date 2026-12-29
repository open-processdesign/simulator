import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { TraceStep } from "@/state/RunProvider";
import type { EngineClient } from "@/engine/client";
import { fakeEngine, renderWithApp } from "@/test/render";
import { ResultsPage } from "./ResultsPage";
import { RunButton } from "./RunButton";
import { TraceView } from "./TraceView";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = { ...emptyFlowsheet("t"), components: [{ id: "water", name: "Water" }],
  thermo: { package: "WILSON" }, units: [{ id: "F-1", type: "flash" }, { id: "F-2", type: "flash", thermo: { package: "GERG2008" } }] };
const show = async (step: TraceStep, id = "F-1") => {
  renderWithApp(<TraceView id={id} trace={{ steps: [step] }} />, doc);
  await userEvent.setup().click(screen.getByText("Range of use, other ways and evidence"));
  return screen.getByRole("group", { name: `Calculation of ${id}` });
};

describe("range of use and other ways at a step (T1411)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("shows the limits of the property method with their sources, and the methods to change to", async () => {
    const panel = await show({ key: "flash.k_values_activity" });
    const line = within(panel).getByText(/^Two liquids\./);
    expect(line.closest("li")!.parentElement!.parentElement).toHaveTextContent(/^WILSON, Not described:/);
    expect(panel).toHaveTextContent("The vapour above about 1,000,000 Pa");
    expect(panel).toHaveTextContent("Carlson");
    expect(panel).toHaveTextContent("WILSON: its source states no range");
    expect(within(panel).getByText(/^Property method WILSON:/)).toHaveTextContent(/NRTL.*UNIQUAC/);
  });

  it("goes by the method of the unit where it has its own", async () => {
    const panel = await show({ key: "flash.k_values_eos" }, "F-2");
    expect(panel).toHaveTextContent(/GERG2008: .+ to .+, up to 35,000,000 Pa/);
    expect(panel).not.toHaveTextContent("WILSON: ");
  });

  it("compares the number with the range of the source", async () => {
    const step = (size: number): TraceStep => ({ key: "cost.base_curve", values: { capacity_on_curve: q(size, "m2"), curve_cost: q(1000, "USD") }, limits: { capacity_on_curve: [10, 1000] } });
    const panel = await show(step(25));
    expect(panel).toHaveTextContent("10.00 to 1,000.00 m² in the source; here 25.00.");
    expect(panel).not.toHaveTextContent("Outside that range.");
    expect(panel).toHaveTextContent("Turton");
  });

  it("says when a step is exact and when the app has no other way", async () => {
    const panel = await show({ key: "splitter.rest" });
    expect(panel).toHaveTextContent("A balance, a definition or a choice of yours.");
    expect(panel).toHaveTextContent("The app offers no other way for this step.");
  });

  it("names the published cases of the unit, and only for a step of a unit", async () => {
    const found = { case: "c", title: { en: "Measured drum", tr: "" }, evidence: "experiment", source: { text: "A. Author" }, units: [], methods: ["WILSON"], points: 1, compared: [],
      own: false, unknown: [], differences: [{ what: "temperature", here: [360, 380], case: [300, 350] }] };
    const item = { subject: "unit", unit: "F-1", label: null, type: "flash", phases: [], method: "WILSON", components: {}, verdict: "partly", cases: [found], without_case: [], other_methods: [], pairs: [] };
    const none = { ...item, subject: "equilibrium", verdict: "none", cases: [], without_case: ["Styrene"] };
    const calculate = vi.fn(async (name: string) => (name === "evidence_match" ? { ok: true, items: [item, none, { ...item, unit: "F-2" }], counts: {} } : { ok: true, entries: [], lines: [], units: {}, streams: {} }));
    const results = { streams: {}, units: {}, traces: { "F-1": { steps: [{ key: "flash.k_values_activity" }] } } };
    const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { results } } });
    window.location.hash = "#/results/steps";
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), calculate, simulate }) as never);
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    fireEvent.click(await screen.findByText("Range of use, other ways and evidence"));
    expect(await screen.findByText("Measured drum", {}, { timeout: 5000 })).toBeInTheDocument();
    const cases = within(screen.getByRole("heading", { name: "Published cases" }).closest("section")!);
    expect(cases.getAllByRole("listitem")).toHaveLength(3);
    expect(cases.getByText(/360–380 K here, 300–350 K in the case/)).toBeInTheDocument();
    expect(cases.getByText(/Styrene/)).toBeInTheDocument();
  });

  it("says that a cost has no published case to compare with", async () => {
    expect(await show({ key: "cost.base_curve" })).toHaveTextContent("Published cases are compared with units and their phase equilibrium.");
  });
});
