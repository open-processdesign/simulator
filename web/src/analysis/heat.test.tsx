import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = { ...emptyFlowsheet("t"), components: [{ id: "water", name: "Water" }],
  units: [{ id: "H-1", type: "heater", specs: {} }, { id: "C-1", type: "heater", specs: {} }] };

async function solved(tool: string, result: AnalysisResult) {
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: {
    converged: true, streams: {}, units: { "H-1": { duty: q(5e5, "W") }, "C-1": { duty: q(-4e5, "W") } } } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: tool }));
  expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await waitFor(() => expect(screen.getByRole("button", { name: "Calculate" })).toBeEnabled());
  return calculate;
}

describe("air cooler and fired heater (T159D)", () => {
  it("offers the units that remove heat and never more passes than rows", async () => {
    const calculate = await solved("Air cooler", { ok: true, issues: [], values: { tubes: q(60, "1"), fan_power: q(4857, "W") } });
    expect([...(screen.getByLabelText("Heater or cooler") as HTMLSelectElement).options].map((o) => o.value)).toEqual(["C-1"]);
    fireEvent.change(screen.getByLabelText("Tube passes"), { target: { value: "4" } });
    fireEvent.change(screen.getByLabelText("Tube rows"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
    expect(await screen.findByText("Number of tubes")).toBeInTheDocument();
    expect(calculate.mock.calls[0][2]).toMatchObject({ type: "air_cooler", unit: "C-1", rows: 3, passes: 3, air_temperature: 308.15 });
  });

  it("burns the chosen fuel for a heater", async () => {
    const calculate = await solved("Fired heater", { ok: true, issues: [], values: { efficiency: q(0.899, "1") } });
    fireEvent.change(screen.getByLabelText("Fuel"), { target: { value: "propane" } });
    fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
    expect(await screen.findByText("0.899")).toBeInTheDocument();
    expect(calculate.mock.calls[0][2]).toMatchObject({ type: "fired_heater", unit: "H-1", fuel: "propane", excess_air: 0.15 });
  });
});
