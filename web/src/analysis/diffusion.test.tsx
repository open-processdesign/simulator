import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "water-gas-shift-equilibrium.opd.json")!.doc;
const q = (value: number) => ({ value, unit: "m2/s" });

it("asks for a pair and shows each method with its range (T198)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { gas_fuller: q(2.08e-5), gas_chapman_enskog: q(1.48e-5), liquid_a_in_b: q(2.07e-9) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Diffusion coefficients" }));
  fireEvent.change(screen.getByLabelText("Component B"), { target: { value: doc.components[0].id } });
  expect(screen.getByText("Pick two different components.")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Component B"), { target: { value: doc.components[2].id } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const table = await screen.findByRole("region", { name: "Binary diffusion coefficients" });
  expect(within(table).getByText("Fuller, Schettler and Giddings")).toBeInTheDocument();
  expect(within(table).getByText("0.2080")).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toEqual({ a: doc.components[0].id, b: doc.components[2].id, temperature: 298.15, pressure: 101325, fraction_a: 0.5 });
});
