import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { CASES } from "@/analysis/validationCases";
import type { EngineClient } from "@/engine/client";
import type { Flowsheet } from "@/opd/types";
import { ResultsPage } from "@/results/ResultsPage";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import flash from "../../../examples/flash-drum.opd.json";
import type { CaseMatch, MatchItem, OriginLine } from "./types";

const doc = flash as unknown as Flowsheet;
const text = (s: string) => ({ en: s, tr: `${s} (tr)` });
const found: CaseMatch = { case: CASES[0].id, title: text("Measured drum"), evidence: "experiment", source: { text: "A. Author (2001)", url: "https://doi.org/10.1/x" }, units: [], methods: ["PR"],
  points: 5, compared: ["y"], own: false, unknown: ["composition"], differences: [
    { what: "temperature", here: [360, 380], case: [300, 350] }, { what: "composition", component: "71-43-2", name: "Benzene", here: [0.2, 0.7], case: [0.1, 0.5] }] };
const simulator: CaseMatch = { ...found, case: CASES[1].id, title: text("Another program"), evidence: "simulator", differences: [{ what: "method", here: ["PR"], case: ["SRK"] }], unknown: [] };
const item: MatchItem = { subject: "unit", unit: "F-101", label: null, type: "flash", phases: [], method: "PR", components: { a: "Benzene" }, verdict: "partly", cases: [found, simulator, { ...simulator, case: "third" }],
  without_case: [], other_methods: [], pairs: [] };
const none: MatchItem = { ...item, subject: "equilibrium", verdict: "none", cases: [], other_methods: ["NRTL"], pairs: [{ pair: ["a", "b"], names: ["Benzene", "Toluene"], cases: ["x"] }, { pair: ["a", "c"], names: ["Benzene", "Styrene"], cases: [] }] };
const origin: OriginLine = { kind: "pair", name: "kij", components: ["a", "b"], names: ["Benzene", "Toluene"], enters: "balance", origin: "data", source: "NIST", range: [333, 391], used: [365, 420],
  beyond: { below: 0, above: 29 }, values: [["kij", -0.002]], unit: "", above_critical: false, units: [] };
const counts = { unit: { covered: 0, partly: 1, none: 0 }, equilibrium: { covered: 0, partly: 0, none: 1 } };
const results = { engine: "reference", engine_version: "1", converged: true, units: {}, streams: { S1: { temperature: { value: 365, unit: "K" } } },
  balance: { overall: { mass_error: { value: 1.2e-6, unit: "1" }, energy_error: { value: -3e-5, unit: "1" } }, components: {}, units: {} } };

function engine(items: MatchItem[], lines: OriginLine[]) {
  const calculate = vi.fn(async (name: string) => {
    if (name === "evidence_index") return { ok: true, issues: [], entries: ["index"] };
    if (name === "evidence_match") return { ok: true, issues: [], items, counts };
    if (name === "evidence_origins") return { ok: true, issues: [], lines, counts: null };
    if (name === "benchmark") return { ok: true, issues: [], rows: [] };
    if (name === "evidence_errors") return { ok: true, issues: [], statistics: [{ group: "vle", quantity: "bubble_pressure", method: "PR", evidence: "experiment", scale: "relative", points: 5, mean_absolute: 0.01,
      root_mean_square: 0.012, bias: 0.01, largest: { error: 0.02 }, without_value: 0, near_zero: 0, cases: [] }] };
    throw new Error(name);
  });
  const simulate = async () => ({ ms: 1, result: { converged: true, engine: "reference", engine_version: "1", issues: [], document: { results: structuredClone(results) } } });
  renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), calculate, simulate }) as never);
  return calculate;
}

async function open() {
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  fireEvent.click(await screen.findByRole("button", { name: "Evidence" }));
  return within(await screen.findByRole("list", { name: "Evidence" }, { timeout: 5000 }));
}

beforeEach(() => { window.location.hash = "#/results"; });

it("lists balances, ranges, parameters, cases and gaps with what is behind them (T1404)", async () => {
  const calculate = engine([item, none], [origin, { ...origin, enters: "stream_table" }, { ...origin, origin: "estimate", range: null, beyond: null }]);
  const list = await open();
  expect(list.getByText("Mass closes within 0.0001 %, energy within 0.0030 % of the largest term.")).toBeInTheDocument();
  expect(list.getByText("Outside the range of their data: 1 parameters of the balances, 1 of the stream table only.")).toBeInTheDocument();
  expect(list.getByText("Of 3 parameters 1 are estimated and 0 are missing.")).toBeInTheDocument();
  expect(list.getByText(/^Units: 0 covered, 1 partly, 0 without a case\. Phase equilibria: .* 1 without a case\.$/)).toBeInTheDocument();
  expect(list.getByText("No evidence for 1 of 2: F-101 (phase equilibrium).")).toHaveClass("text-accent-strong");
  // Behind the lines.
  expect(list.getByText(/Temperature: 360–380 K here, 300–350 K in the case; Mole fraction of Benzene: 0.200–0.700 here, 0.100–0.500 in the case; Not stated in the case: composition/)).toHaveTextContent("(Measurement)");
  expect(list.getByRole("link", { name: "Measured drum" })).toHaveAttribute("href", "https://doi.org/10.1/x");
  expect(list.getByText(/Method: Peng–Robinson here, Soave.* in the case/)).toHaveTextContent("(Simulator)");
  expect(list.getByText(/No case compares this mixture\. Cases of this mixture exist for: NRTL\. Pairs with a case for this method: Benzene–Toluene\. Pairs without: Benzene–Styrene\./)).toBeInTheDocument();
  fireEvent.click(list.getByRole("button", { name: "1 more cases" }));
  expect(list.getAllByRole("link", { name: "Another program" })).toHaveLength(2);
  expect(screen.getByText(/only measurements show accuracy/)).toBeInTheDocument();
  const [, solved, request] = calculate.mock.calls.find((c) => (c as unknown[])[0] === "evidence_match") as unknown as [string, Flowsheet, unknown];
  expect(solved.results).toBeTruthy();
  expect(request).toMatchObject({ entries: ["index"] });
});

it("solves the named cases on request and shows how far the engine is from them", async () => {
  const calculate = engine([item], []);
  const list = await open();
  expect(list.getByText("No parameter is used outside a stated range.")).toBeInTheDocument();
  expect(list.getByText(/at least a partly fitting case/)).toBeInTheDocument();
  fireEvent.click(list.getByRole("button", { name: "Solve these cases here" }));
  expect(await list.findByRole("row", { name: /^Bubble pressure/ })).toHaveTextContent("Measurement51 %1.2 %1 %2 %");
  expect(calculate.mock.calls.filter((c) => (c as unknown[])[0] === "benchmark").map((c) => ((c as unknown[])[2] as { id: string }).id)).toEqual([CASES[0].id, CASES[1].id]);
});

it("says so when the evidence cannot be looked up", async () => {
  const run = async () => { throw new Error("engine stopped"); };
  const simulate = async () => ({ ms: 1, result: { converged: true, engine: "reference", engine_version: "1", issues: [], document: { results: structuredClone(results) } } });
  renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), calculate: run, simulate }) as never);
  const button = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  fireEvent.click(await screen.findByRole("button", { name: "Evidence" }));
  expect(await screen.findByRole("alert", undefined, { timeout: 5000 })).toHaveTextContent("The evidence could not be looked up: Error: engine stopped");
});
