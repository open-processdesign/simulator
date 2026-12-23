import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });

it("sends the load request and then a jet pump (T215)", async () => {
  const load: AnalysisResult = { ok: true, issues: [], values: { total_load: q(0.002, "kg/s"), air_leak: q(0.001, "kg/s"), water_vapour: q(0.001, "kg/s"),
    suction_volume_flow: q(0.5, "m3/s"), leak_HEI2633: q(0.001, "kg/s"), leak_Seider: q(0.002, "kg/s"), leak_Ryans_Croll: q(0.0005, "kg/s"), leak_Coker_Worthington: q(0.005, "kg/s") } };
  const jet: AnalysisResult = { ok: true, issues: [], values: { secondary_flow: q(0.01, "m3/s"), discharge_pressure: q(2e5, "Pa"), efficiency: q(0.29) } };
  const calculate = vi.fn(async (_n: unknown, _d: unknown, request: unknown) => ((request as { type: string }).type === "load" ? load : jet));
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Vacuum system" }));
  fireEvent.change(screen.getByLabelText("Air leakage estimate"), { target: { value: "Seider" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Air leakage by estimate" })).toHaveTextContent("Ryans and Croll");
  expect(calculate.mock.calls[0][2]).toEqual({ type: "load", correlation: "Seider", saturated: true, volume: 10, pressure: 5000, temperature: 298.15, process_gas: 0 });
  fireEvent.change(screen.getByLabelText("Calculation"), { target: { value: "liquid_jet" } });
  fireEvent.click(button);
  expect(await screen.findByText("Outlet pressure")).toBeInTheDocument();
  expect(calculate.mock.calls[1][2]).toMatchObject({ type: "liquid_jet", d_nozzle: 0.022, motive_pressure: 426000 });
});
