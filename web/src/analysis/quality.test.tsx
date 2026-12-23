import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { BinaryParameterRow } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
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
