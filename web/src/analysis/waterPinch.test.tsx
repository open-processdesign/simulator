import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });

it("sends the operations in SI and shows the targets (T256)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { fresh_water: q(25, "kg/s"), no_reuse: q(31.25, "kg/s"), pinch: q(1e-4), saving: q(0.2) },
    water_pinch: { curve: [{ concentration: 0, load: 0 }, { concentration: 1e-4, load: 0.0025 }], supply: [{ concentration: 0, load: 0 }, { concentration: 4.5e-4, load: 0.0114 }],
      operations: [{ name: "1", limiting_flow: 5.56, region: "below" }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Water pinch" }));
  fireEvent.click(screen.getByRole("button", { name: "Remove 4" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "Limiting composite curve" })).toBeInTheDocument();
  expect(screen.getByText("Fresh water target [t/h]")).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as { operations: { load: number; outlet_max: number }[] };
  expect(sent.operations).toHaveLength(3);
  expect(sent.operations[0].load).toBeCloseTo(2 / 3600, 12);
  expect(sent.operations[2].outlet_max).toBeCloseTo(800e-6, 12);
});
