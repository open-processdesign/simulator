import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { CASES, exampleOf, type ValidationCase } from "./validationCases";

const text = (s: string) => ({ en: s, tr: s });

it("every case that names an example finds it (T315B)", () => {
  expect(CASES.length).toBeGreaterThan(10);
  for (const c of CASES) expect(!!c.example).toBe(!!exampleOf(c));
});

it("solves the cases one after another and explains deviations", async () => {
  const [, second, third] = CASES;
  const calculate = vi.fn(async (_name: string, _doc: unknown, request: unknown) => {
    const { id } = request as ValidationCase;
    if (id === third.id) throw new Error("engine stopped");
    const row = { label: text("Area"), model: "PR", quantity: null, reference: 200, value: 201, unit: "m2", deviation: 0.005, absolute: false, tolerance: 0.01, status: "pass", gap: null };
    const gap = { ...row, label: text("Outlet"), reference: 100, value: 103, unit: "degC", deviation: 3, absolute: true, tolerance: 1, status: "gap", gap: text("Missing parameters") };
    return { ok: true, issues: [], error: null, status: id === second.id ? "gap" : "pass", rows: id === second.id ? [row, gap] : [row],
      summary: id === second.id ? [{ model: "PR", quantity: "pressure", unit: "kPa", absolute: false, points: 5, mean: 0.012, largest: 0.034 }] : [] };
  });
  renderWithApp(<AnalysisPage />, undefined, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Validation Center" }));
  expect(screen.getByText("Run the cases to see the values.")).toBeInTheDocument();
  const run = screen.getByRole("button", { name: "Run all cases" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await waitFor(() => expect(calculate).toHaveBeenCalledTimes(CASES.length));
  await waitFor(() => expect(run).toBeEnabled());
  expect(calculate.mock.calls.map((c) => (c[2] as ValidationCase).id)).toEqual(CASES.map((c) => c.id));
  const list = screen.getByRole("region", { name: "Cases" });
  expect(within(list).getByRole("row", { name: new RegExp(second.title.en) })).toHaveTextContent(/1 \/ 2300 %Known gap/);
  fireEvent.click(within(list).getByRole("button", { name: second.title.en }));
  const detail = screen.getByRole("region", { name: second.title.en });
  expect(detail).toHaveTextContent("Known gap: Missing parameters");
  expect(within(detail).getByRole("row", { name: /^Outlet/ })).toHaveTextContent("100 °C103 °C3 K1 KKnown gap");
  expect(within(detail).getByRole("row", { name: /^Area/ })).toHaveTextContent("200 m²201 m²0.5 %1 %Within limits");
  expect(within(detail).getByRole("row", { name: /pressure/ })).toHaveTextContent("51.2 %3.4 %");
  fireEvent.click(within(list).getByRole("button", { name: third.title.en }));
  expect(screen.getByRole("alert")).toHaveTextContent("engine stopped");
});
