import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const open = (answers: Record<string, unknown>, tool: string) => {
  const calculate = vi.fn(async (name: string, _doc: unknown, _request: Record<string, unknown>) => answers[name] ?? { ok: false, issues: [] });
  renderWithApp(<AnalysisPage />, emptyFlowsheet("x"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: tool }));
  return calculate;
};

it("gives a coefficient only for correlations in their range (T324)", async () => {
  const equation = (max: number) => ({ geometry: "sphere", citation: "https://example.org/", equation: "2 + 0.6 Re^0.5 Sc^(1/3)", ranges: { Re: { min: 0, max }, Sc: { min: 0.6, max: null } } });
  const calculate = open({ list_mass_transfer_correlations: { ok: true, issues: [], correlations: { frossling: equation(800), ranz_marshall: equation(200) } },
    compare_mass_transfer_correlations: { ok: true, issues: [], results: [{ correlation: "frossling", Re: 400, Sc: 1, Sh: 13.04, k: 0.00002 }] } }, "Mass transfer coefficients");
  const table = await screen.findByRole("table", { name: "Coefficients" });
  expect(within(table).getByRole("row", { name: /Frössling/ })).toHaveTextContent("13.04");
  expect(within(table).getByRole("row", { name: /Frössling/ })).toHaveTextContent("2.000e-5");
  expect(within(table).getByRole("row", { name: /Ranz/ })).toHaveTextContent("Outside its range");
  fireEvent.change(screen.getByLabelText("Surface"), { target: { value: "packed_bed" } });
  await waitFor(() => expect(calculate.mock.lastCall![2]).toMatchObject({ geometry: "packed_bed", length: 0.002 }));
});

it("evaluates one tray equation and names its source (T324)", async () => {
  const calculate = open({ evaluate_tray_correlation: { ok: true, issues: [], value: 144, record: { id: "capillary_head", original: "Balance", source: { publisher: "Example", year: 2000, title: "", url: "https://example.org/", locator: "§1" } } } }, "Sieve tray equations");
  fireEvent.change(screen.getByLabelText("Equation"), { target: { value: "capillary_head" } });
  expect(await screen.findByText(/^144/)).toHaveTextContent("Pa");
  expect(screen.getByRole("link", { name: "Example, 2000" })).toBeInTheDocument();
  expect(calculate.mock.lastCall![2]).toEqual({ id: "capillary_head", surface_tension: 0.02, hole_diameter: 0.005 });
});
