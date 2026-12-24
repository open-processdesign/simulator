import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

/** Opens a tool, calculates with its starting values and gives the request that was sent. */
async function start(title: string, answer: object, before?: () => void) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...answer }));
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: title }));
  before?.();
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  return calculate.mock.calls[0][2] as Record<string, never>;
}

it("sends a packed bed with the mass flow of its feed and shows the profiles (T224)", async () => {
  const two = [0, 3];
  const sent = await start("Packed bed reactor", { profiles: { position: two, temperature: [620, 580], pressure: [3e5, 2.9e5], flows: { A: [5, 3], B: [0, 2], H2: [0, 2], I: [20, 20] } },
    outlet_pressure: 2.9e5, hot_spot: { position: 0, temperature: 620 }, conversion: { A: 0.4, I: 0 } });
  expect(sent.mass_flow).toBeCloseTo((5 * 58 + 20 * 18) / 1000, 12);
  expect(sent.reactions).toEqual([{ stoichiometry: { A: -1, B: 1, H2: 1 }, orders: { A: 1 }, k0: 2e6, Ea: 80000, heat_of_reaction: 55000 }]);
  expect(await screen.findByRole("img", { name: "Temperature along the bed" })).toBeInTheDocument();
  expect(screen.getByText("Conversion of A")).toBeInTheDocument();
  expect(screen.queryByText("Conversion of I")).not.toBeInTheDocument();
});

it("refuses a reaction that does not conserve mass", () => {
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => fakeEngine() as never);
  fireEvent.click(screen.getByRole("button", { name: "Packed bed reactor" }));
  fireEvent.click(screen.getByRole("button", { name: "Remove H2" }));
  expect(screen.getByText(/does not conserve mass/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
});

it("shows the conversion of a fluidised bed (T225)", async () => {
  await start("Fluidised bed reactor", { conversion: 0.967, minimum_fluidisation_velocity: 0.03, terminal_velocity: 0.64, bubble_velocity: 0.57, bubble_fraction: 0.12, exchange_coefficient: 1.1, catalyst_mass: 3948, pressure_drop: 12895 });
  expect(await screen.findByText("0.967")).toBeInTheDocument();
});

it("shows which step holds a trickle bed back (T226)", async () => {
  await start("Trickle bed reactor", { conversion: 0.0555, resistance_shares: { gas_liquid: 0.5333, liquid_solid: 0.1333, reaction: 0.3333 },
    profile: [{ distance: 0, gas_concentration: 400, liquid_concentration: 0 }, { distance: 5, gas_concentration: 380, liquid_concentration: 60 }] });
  expect(await screen.findByRole("region", { name: "What holds the reaction back" })).toHaveTextContent("Gas to liquid53.3 %");
});

it("sends one entry for every reactive stage (T227)", async () => {
  const sent = await start("Reactive distillation", { conversion: { A: 0.586 }, distillate: { A: 0.15, B: 4.85 }, bottoms: { A: 3.99, B: 1.01 },
    profile: [{ stage: 1, x: { A: 0.03, B: 0.97 }, extent: 0 }, { stage: 2, x: { A: 0.07, B: 0.93 }, extent: 0 }] });
  expect((sent.reactive_stages as { stage: number }[]).map((s) => s.stage)).toEqual([6, 7, 8, 9, 10]);
  expect(await screen.findByRole("region", { name: "Products" })).toHaveTextContent("0.9700");
});

it("sends the agitator speed per second and shows the motor (T214)", async () => {
  const sent = await start("Agitator", { impellers: [{ reynolds: 960000, power_number: 1.3, power: 1437.7, tip_speed: 3.77, torque: 152.5 }], shaft_power: 1437.7, power_per_volume: 143.8,
    motor_output_required: 1816, motor_electrical_input: 2018, motor_size: 2200 });
  expect(sent.speed).toBeCloseTo(1.5, 12);
  expect(await screen.findByText("Motor size")).toBeInTheDocument();
});
