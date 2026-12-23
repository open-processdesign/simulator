import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

it("tunes a loop by rule or with own values and shows both signals (T159F)", async () => {
  const column = (values: number[], unit = "1") => ({ unit, values });
  const result: AnalysisResult = { ok: true, issues: [], values: { controller_gain: { value: 3, unit: "1" }, gain_margin: { value: 3.14, unit: "1" } },
    columns: { time: column([0, 10, 20], "s"), measured: column([0, 0.6, 1]), setpoint: column([1, 1, 1]), controller: column([3, 2, 1]) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "PID control loop" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  expect(screen.queryByLabelText("Controller gain Kc")).toBeNull();
  fireEvent.click(button);
  expect(await screen.findByText("3.14")).toBeInTheDocument();
  expect(screen.queryByText("Integral time τI")).toBeNull();
  expect(calculate.mock.calls[0][2]).toMatchObject({ rule: "simc", mode: "PI", dead_time: 10 });
  expect(calculate.mock.calls[0][2]).not.toHaveProperty("controller_gain");

  fireEvent.change(screen.getByLabelText("Tuning"), { target: { value: "manual" } });
  fireEvent.change(screen.getByLabelText("Type"), { target: { value: "P" } });
  expect(screen.queryByLabelText("Integral time τI")).toBeNull();
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalledTimes(2));
  expect(calculate.mock.calls[1][2]).toMatchObject({ rule: "manual", mode: "P", controller_gain: 1 });
});
