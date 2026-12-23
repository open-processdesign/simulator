import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });

it("sends the decay per second and the shutdown in seconds (T223, T229)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { fresh_conversion: q(0.95), life_to_minimum: q(3e7, "s"), economic_cycle: q(2e7, "s"),
    gain_rate: q(0.2, "1/s"), cycle_mean_conversion: q(0.92) }, catalyst: { time: [0, 1e7, 2e7], activity: [1, 0.8, 0.6], conversion: [0.95, 0.91, 0.83] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Catalyst life" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Activity and conversion" })).toBeInTheDocument();
  expect(screen.getByText("Best cycle [days]")).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as { decay: { rate: number }; economics: { shutdown_time: number }; minimum_conversion: number };
  expect(sent.decay.rate).toBeCloseTo(0.002 / 86400, 15);
  expect(sent.economics.shutdown_time).toBe(5 * 86400);
  expect(sent.minimum_conversion).toBe(0.9);
});
