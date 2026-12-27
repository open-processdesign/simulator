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
  const line = { group: "vle", quantity: "bubble_pressure", method: "PR", evidence: "experiment", scale: "relative", points: 27, mean_absolute: 0.0086, root_mean_square: 0.01,
    bias: -0.006, largest: { error: 0.018, case: "x", label: text("x"), reference: 1, value: 1, unit: "kPa" }, without_value: 1, near_zero: 0, cases: ["x"] };
  const statistics = [line, { ...line, quantity: "density", method: "gerg2008", evidence: "simulator", scale: "K", without_value: 0, near_zero: 2 }];
  const calculate = vi.fn(async (name: string, _doc: unknown, request: unknown) => {
    if (name === "evidence_errors") return { ok: true, issues: [], statistics };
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
  await waitFor(() => expect(calculate).toHaveBeenCalledTimes(CASES.length + 1));
  await waitFor(() => expect(run).toBeEnabled());
  const sent = (calculate.mock.calls.at(-1)![2] as { results: { case: { id: string } }[] }).results;
  expect(sent.map((r) => r.case.id)).toEqual(CASES.map((c) => c.id));
  const errors = within(screen.getByRole("region", { name: "Errors by kind of evidence" }));
  expect(errors.getByRole("row", { name: /^Bubble pressure/ })).toHaveTextContent("Peng–RobinsonPhase equilibriumMeasurement27, 1 without an answer0.86 %1 %-0.6 %1.8 %");
  expect(errors.getByRole("row", { name: /^Density/ })).toHaveTextContent(/GERG-2008.*Simulator.*2 near zero left out.*K/);
  expect(calculate.mock.calls.slice(0, -1).map((c) => (c[2] as ValidationCase).id)).toEqual(CASES.map((c) => c.id));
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

it("shows what became of the planned cases, by category and calculation (T543)", async () => {
  renderWithApp(<AnalysisPage />);
  fireEvent.click(screen.getByRole("button", { name: "Validation Center" }));
  const card = await screen.findByRole("region", { name: "Coverage of the test campaign" });
  const numbers = (row: HTMLElement) => within(row).getAllByRole("cell").slice(1).map((c) => Number(c.textContent!.replaceAll(",", "")));
  const [, ...rows] = within(card).getAllByRole("row");
  const total = numbers(rows.pop()!);
  // Every category is in the table, and each planned case has one status.
  rows.map(numbers).reduce((all, row) => all.map((n, k) => n + row[k]), total.map(() => 0)).forEach((n, k) => expect(n).toBe(total[k]));
  expect(total.slice(2).reduce((a, b) => a + b)).toBe(total[1]);
  expect(card).toHaveTextContent(`of ${total[1].toLocaleString("en")} planned cases passed`);
  fireEvent.click(within(card).getByRole("button", { name: "Economics" }));
  const list = screen.getByRole("region", { name: "Calculations: Economics" });
  const economics = numbers(rows.find((r) => within(r).queryByRole("button", { name: "Economics" }))!);
  expect(within(list).getAllByRole("row")).toHaveLength(economics[0] + 1);
});
