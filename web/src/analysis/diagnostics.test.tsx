import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import loopDocument from "../../../examples/hda-recycle-loop.opd.json";
import { fakeEngine, renderWithApp } from "@/test/render";
import type { Flowsheet } from "@/opd/types";
import { AnalysisPage } from "./AnalysisPage";

const unit = { type: "heater", given: ["temperature"], missing: [], surplus: [], open_ports: [], degrees: 0, status: "ok" };
const loop = { units: ["M-1", "H-1"], tears: ["S11"], history: [1, 0.5, 0.25].map((residual) => ({ residual, stream: "S11", quantity: "methane" })),
  unit_changes: { "M-1": 0.25, "H-1": 0.0004 }, passes: 3, residual: 0.25, converged: false, rate: 0.5, growing: ["methane"], passes_left: null, advice: "build_up" };

async function check(answer: object) {
  const calculate = vi.fn(async () => ({ ok: true, issues: [], failed_unit: null, converged: false, loops: [], units: [], ...answer }));
  renderWithApp(<AnalysisPage />, loopDocument as unknown as Flowsheet, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Solution check" }));
  fireEvent.change(screen.getByLabelText("Recycle method"), { target: { value: "direct" } });
  const run = screen.getByRole("button", { name: "Check the flowsheet" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await screen.findByRole("region", { name: "Degrees of freedom" });
  return calculate;
}

it("lists missing and surplus inputs of every unit (T291)", async () => {
  const calculate = await check({ units: [
    { ...unit, id: "H-1", missing: ["temperature / duty"], degrees: 1, status: "under" },
    { ...unit, id: "H-2", surplus: ["temperature / duty"], degrees: -1, status: "over" }, { ...unit, id: "F-1", type: "flash" }] });
  expect(calculate).toHaveBeenCalledWith("diagnose", expect.anything(), { method: "direct", max_iterations: 200, tolerance: 1e-8 });
  const table = screen.getByRole("region", { name: "Degrees of freedom" });
  expect(within(table).getByRole("row", { name: /H-1/ })).toHaveTextContent(/Missing: .+ \/ .+\.\+1/);
  expect(within(table).getByRole("row", { name: /H-2/ })).toHaveTextContent("−1");
  expect(within(table).getByRole("row", { name: /F-1/ })).toHaveTextContent("Complete0––");
  expect(screen.getByText(/The inputs are not complete/)).toBeInTheDocument();
});

it("shows how a recycle loop behaves (T296)", async () => {
  await check({ units: [{ ...unit, id: "H-1", mass_error: 2.5e-9, energy_error: 0 }], loops: [loop] });
  const card = screen.getByRole("region", { name: "Recycle loop through S11" });
  expect(card).toHaveTextContent(/Building up in the loop: methane/i);
  expect(card).toHaveTextContent(/0\.25 \(S11, methane\)/i);
  expect(within(card).getByRole("row", { name: /^H-1/ })).toHaveTextContent("4·10⁻⁴");
  expect(within(card).getByRole("img")).toBeInTheDocument();
  expect(screen.getByText("A recycle loop does not close within the allowed passes.")).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Degrees of freedom" })).toHaveTextContent("2.5·10⁻⁹0");
});

it("names the unit where the calculation stopped", async () => {
  await check({ units: [{ ...unit, id: "R-1" }], failed_unit: "R-1" });
  expect(screen.getByText(/stopped at R-1/)).toBeInTheDocument();
});
