import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });

it("sends the cooling tower inputs without a flowsheet and shows the water balance (T216)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { heat_load: q(4.186e6, "W"), merkel_number: q(2.137), liquid_gas_ratio: q(1.657),
    air_flow: q(60.4, "kg/s"), air_volume_flow: q(53.6, "m3/s"), outlet_air_temperature: q(310.5, "K"), evaporation: q(1.5, "kg/s"),
    drift_loss: q(0.02, "kg/s"), blowdown: q(0.48, "kg/s"), makeup: q(2.0, "kg/s") },
    profile: [{ temperature: 303.15, saturated_enthalpy: 1e5, air_enthalpy: 7.6e4 }, { temperature: 313.15, saturated_enthalpy: 1.67e5, air_enthalpy: 1.45e5 }] };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, structuredClone(EXAMPLES[0].doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Cooling tower" }));
  fireEvent.change(screen.getByRole("combobox", { name: "Air flow given by" }), { target: { value: "liquid_gas_ratio" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(screen.getByText("Enter the water flow, the four temperatures and the air flow.")).toBeInTheDocument();
  expect(button).toBeDisabled();
  const ratio = screen.getByRole("textbox", { name: "Water to air ratio L/G" });
  fireEvent.change(ratio, { target: { value: "1.2" } });
  fireEvent.blur(ratio);
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Air enthalpy against water temperature" })).toBeInTheDocument();
  expect(screen.getByText("Merkel number KaV/L").nextElementSibling).toHaveTextContent("2.137");
  expect(calculate.mock.calls[0][0]).toBe("cooling_tower");
  const request = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(request).toMatchObject({ liquid_gas_ratio: 1.2, cycles: 4, drift: 0.0002 });
  expect(request).not.toHaveProperty("ratio_to_minimum");
});
