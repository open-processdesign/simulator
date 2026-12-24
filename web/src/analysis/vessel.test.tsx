import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const q = (value: number, unit: string) => ({ value, unit });

it("asks for the pressure and stress and shows the plate thickness and review note (T218)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { shell_nominal: q(0.012, "m"), head_nominal: q(0.012, "m"), shell_required: q(0.01159, "m"),
    head_required: q(0.01156, "m"), mawp: q(1.047e6, "Pa"), hydrotest_pressure: q(1.361e6, "Pa"), empty_mass: q(4399, "kg"), volume: q(20.94, "m3") } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, structuredClone(EXAMPLES[0].doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Pressure vessel" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(button).toBeDisabled();
  for (const [name, value] of [[/^Design pressure/, "1000000"], [/^Allowable stress/, "138000000"]] as const) {
    const box = screen.getByRole("textbox", { name });
    fireEvent.change(box, { target: { value } });
    fireEvent.blur(box);
  }
  fireEvent.change(screen.getByRole("combobox", { name: "Heads" }), { target: { value: "torispherical" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByText(/qualified engineer must check it/)).toBeInTheDocument();
  expect(screen.getByText("Shell plate").nextElementSibling).toHaveTextContent(/0\.012|12\.0/);
  expect(calculate.mock.calls[0][0]).toBe("pressure_vessel");
  expect(calculate.mock.calls[0][2]).toMatchObject({ head: "torispherical", joint_efficiency: 0.85, diameter: 2, design_pressure: 1e6, allowable_stress: 1.38e8 });
});
