import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

it("sends the operations in SI and shows the targets (T256)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], direct_reuse: { fresh_water: 25, wastewater: 25, pinch_concentration: 1e-4, regenerated_water: 0 },
    regeneration_reuse: { fresh_water: 12.5, wastewater: 12.5, pinch_concentration: 1e-4, regenerated_water: 14 }, without_reuse: { fresh_water: 31.25, wastewater: 31.25 },
    composite_curve: [{ concentration: 0, net_load: 0 }, { concentration: 1e-4, net_load: 0.0025 }] };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Water pinch" }));
  fireEvent.click(screen.getByRole("button", { name: "Remove 4" }));
  fireEvent.click(screen.getByRole("button", { name: "Add source" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "With regeneration" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Limiting composite curve" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Targets" })).toHaveTextContent("Reuse and regeneration");
  expect(screen.getByRole("region", { name: "Operations" })).toHaveTextContent(/1Below20.*3Across40/);
  const sent = calculate.mock.calls[0][2] as { operations: { load: number; outlet_max: number }[]; sources: { flow: number; concentration: number }[]; regeneration_concentration: number };
  expect(sent.operations).toHaveLength(3);
  expect(sent.operations[0].load).toBeCloseTo(2 / 3600, 12);
  expect(sent.operations[2].outlet_max).toBeCloseTo(800e-6, 12);
  expect(sent.sources[0].flow).toBeCloseTo(10 / 3.6, 9);
  expect(sent.regeneration_concentration).toBeCloseTo(1e-5, 12);
});

it("asks for a regeneration when the fresh water is dirtier than an inlet limit", () => {
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => fakeEngine() as never);
  fireEvent.click(screen.getByRole("button", { name: "Water pinch" }));
  const fresh = screen.getByLabelText(/^Fresh water contaminant/);
  fireEvent.change(fresh, { target: { value: "20" } });
  fireEvent.blur(fresh);
  expect(screen.getByText(/dirtier than an operation's inlet limit/)).toBeInTheDocument();
});
