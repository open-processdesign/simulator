import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { BinaryParameterRow } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { RunButton } from "@/results/RunButton";
import { AnalysisPage } from "./AnalysisPage";
import { isDissolvedGas, pairSources, temperatures } from "./DataQuality";

const doc = flash as unknown as Flowsheet;
const row = (i: string, j: string, source: BinaryParameterRow["source"]): BinaryParameterRow => ({ i, j, name: "nrtl_b", value: 1, source });

it("rates a pair by its weakest parameter (T314)", () => {
  expect(pairSources([row("a", "b", "database"), row("b", "a", "estimated"), row("a", "b", "default"), row("a", "c", "user")])
    .map((p) => p.source)).toEqual(["estimated", "user"]);
});

it("separates the temperatures of liquid and gas", () => {
  const stream = (T: number, vf: number, x: number) => ({ temperature: { value: T, unit: "K" }, vapor_fraction: { value: vf, unit: "1" }, mole_fractions: { a: x } });
  const results = { streams: { S1: stream(300, 0, 0.5), S2: stream(400, 1, 0.5), S3: stream(350, 0.4, 0.5), S4: stream(900, 1, 0) } } as unknown as RunResults;
  expect(temperatures(results, "a")).toEqual({ liquid: [300, 350], gas: [350, 400] });
});

it("knows a dissolved gas from data that stop too early", () => {
  const vapour = (kind: "data" | "user") => [{ property: "vapor_pressure", kind, source: "", T_min: 14, T_max: 33 }];
  expect(isDissolvedGas(vapour("data"), [309, 310])).toBe(true);
  expect(isDissolvedGas(vapour("data"), [20, 310])).toBe(false);
  expect(isDissolvedGas(vapour("user"), [309, 310])).toBe(false);
  expect(isDissolvedGas(vapour("data"), null)).toBe(false);
});

it("lists what is estimated or missing, pairs first", async () => {
  const [a, b] = doc.components;
  const calculate = vi.fn(async (_n: string, _d: unknown, request: unknown) => ({ ok: true, issues: [], properties: [
    { property: "vapor_pressure", kind: "data", source: "Perry", T_min: 200, T_max: 500 },
    { property: "liquid_viscosity", kind: (request as { component: string }).component === a.id ? "missing" : "estimate", source: "", T_min: null, T_max: null }] }));
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate, binaryParameters: async () => [{ ...row(a.id, b.id, "missing"), name: "kij" }] }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Data quality" }));
  const run = screen.getByRole("button", { name: "Check the data" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const first = within(await screen.findByRole("region", { name: "Look at these first" })).getAllByRole("listitem");
  expect(first[0]).toHaveTextContent(`${a.name}–${b.name}: no interaction parameter`);
  expect(first[1]).toHaveTextContent(`${a.name}: no data for`);
  expect(calculate).toHaveBeenCalledTimes(doc.components.length);
  const table = screen.getByRole("region", { name: "Properties of the components" });
  expect(within(table).getByRole("row", { name: /^Vapour pressure/ })).toHaveTextContent(/Measured.*Measured/);
  expect(screen.getByText(/Run the flowsheet to see also/)).toBeInTheDocument();
});

it("shows what the solution uses outside its range, estimated or missing (T1402)", async () => {
  const [a, b] = doc.components;
  const base = { names: [a.name, b.name], components: [a.id, b.id], unit: "", above_critical: false, units: [], enters: "balance" };
  const lines = [
    { ...base, kind: "pair", name: "kij", origin: "data", source: "NIST ThermoML, 333–391 K", range: [333, 391], used: [365, 420], beyond: { below: 0, above: 29 }, values: [["kij", -0.002]] },
    { ...base, kind: "property", name: "liquid_density", names: [a.name], components: [a.id], enters: "stream_table", origin: "data", source: "Perry", range: [280, 500], used: [365, 420], beyond: null, values: [[365, 10500], [420, 9800]], unit: "mol/m3" },
  ];
  const calculate = vi.fn(async (name: string) => (name === "evidence_origins" ? { ok: true, issues: [], lines, counts: null } : { ok: true, issues: [], properties: [
    { property: "liquid_density", kind: "data", source: "Perry", T_min: 280, T_max: 500 }] }));
  const results = { engine: "reference", engine_version: "1", converged: true, streams: {}, units: {} };
  const simulate = async () => ({ ms: 1, result: { converged: true, engine: "reference", engine_version: "1", issues: [], document: { results } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), calculate, simulate, binaryParameters: async () => [] }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Data quality" }));
  const solve = screen.getByRole("button", { name: /^Run/ });
  await waitFor(() => expect(solve).toBeEnabled());
  fireEvent.click(solve);
  const run = screen.getByRole("button", { name: "Check the data" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const table = within(await screen.findByRole("region", { name: "Parameters that this solution uses" }));
  expect(table.getAllByRole("row")).toHaveLength(2);
  expect(table.getAllByRole("row")[1]).toHaveTextContent(/k_ij.*NIST ThermoML.*333–391 K.*365–420 K.*29 K above.*-0\.002/);
  expect(screen.getByRole("region", { name: "Look at these first" })).toHaveTextContent("used at 365–420 K, but its data cover 333–391 K");
  fireEvent.click(table.getByRole("button", { name: "Show all 2" }));
  expect(table.getAllByRole("row")[2]).toHaveTextContent(/Density, liquid, only in the stream table.*10,500 … 9800 mol\/m³/);
});
