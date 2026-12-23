import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit: string) => ({ value, unit });

it("asks for ranges and results and shows the spread and the influence (T159I)", async () => {
  const temperatures = [350, 352, 354, 356];
  const result: AnalysisResult = { ok: true, issues: [],
    columns: { input_0: { unit: "K", values: [340, 345, 350, 355] }, output_0: { unit: "K", values: temperatures } },
    statistics: [{ unit: "K", mean: 353, deviation: 2.5, low: 350.3, median: 353, high: 355.7, correlation: [0.98] }] };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: {
    converged: true, streams: { S2: { temperature: q(368, "K") } }, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Uncertainty" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(button).toBeDisabled();

  fireEvent.change(screen.getByRole("combobox", { name: "Input" }), { target: { value: "stream|S1|temperature" } });
  await waitFor(() => expect(screen.getByRole("option", { name: "S2 · Temperature" })).toBeInTheDocument());
  fireEvent.change(screen.getByRole("combobox", { name: "Result" }), { target: { value: "stream|S2|temperature" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Distribution" }), { target: { value: "normal" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);

  expect(await screen.findByText("+0.98")).toBeInTheDocument();
  expect(screen.getByText("Standard deviation").nextSibling).toHaveTextContent(/^2\.50/); // a difference, without the 273.15 offset
  const sent = calculate.mock.calls[0][2] as { inputs: { lower: number; upper: number }[] };
  expect(sent).toMatchObject({ samples: 100, outputs: [{ kind: "stream", id: "S2", field: "temperature" }],
    inputs: [{ distribution: "normal", variable: { kind: "stream", id: "S1", field: "temperature" } }] });
  expect(sent.inputs[0].lower).toBe(345);
});
