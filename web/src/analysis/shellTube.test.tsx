import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });

it("sends the geometry without empty clearances and shows factors, drops and spans (T208)", async () => {
  const span = (name: "crossflow" | "window", fn: number) => ({ span: name, length: q(0.356, "m"), natural_frequency: q(fn, "Hz"), critical_velocity: q(10, "m/s"),
    velocity_ratio: q(0.011), shedding_frequency: q(1.1, "Hz"), frequency_ratio: q(0.004) });
  const result: AnalysisResult = { ok: true, issues: [], values: { h: q(450, "W/m2/K"), pressure_drop: q(541, "Pa"), velocity: q(0.114, "m/s"), reynolds: q(3861),
    jc: q(1.02), jl: q(0.69), jb: q(0.9), jr: q(1), rl: q(0.43), rb: q(0.74), crossflow_drop: q(245, "Pa"), window_drop: q(167, "Pa"), end_drop: q(128, "Pa") },
    shell_tube: { spans: [span("crossflow", 311.8), span("window", 78)], bell: { crossflow_area: 0.0665, seal_strips: 0 }, defaults: ["shell_baffle_clearance"] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Shell-and-tube (Bell–Delaware)" }));
  fireEvent.change(screen.getByLabelText("Tube layout"), { target: { value: "square" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Vibration of tube spans" })).toHaveTextContent("In a window");
  expect(screen.getByRole("region", { name: "Correction factors" })).toHaveTextContent("Jl baffle leakage");
  expect(screen.getByText(/"crossflow_area": 0.0665/)).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as { geometry: Record<string, unknown>; shell_fluid: Record<string, number> };
  expect(sent.geometry).toMatchObject({ layout: "square", tube_count: 918, baffle_cut: 0.25 });
  expect(sent.geometry).not.toHaveProperty("shell_baffle_clearance");
  expect(sent.shell_fluid.mass_flow).toBe(5.52);
});
