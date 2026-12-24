import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "../AnalysisPage";

const q = (value: number, unit = "1") => ({ value, unit });
const doc = EXAMPLES.find((e) => e.file === "benzene-toluene-column.opd.json")!.doc;

function open(name: string, result: Partial<AnalysisResult>) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...result }) as AnalysisResult);
  renderWithApp(<AnalysisPage />, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name }));
  return calculate;
}
const run = async () => {
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
};

it("sends the steps of a batch rectifier with only the settings that apply (T402)", async () => {
  const [a, b] = doc.components;
  const calculate = open("Batch rectifier", { values: { batch_time: q(5000, "s") }, columns: { time: { unit: "s", values: [0, 1] }, [`drum_${a.id}`]: { unit: "1", values: [0.5, 0.9], label: a.name }, [`drum_${b.id}`]: { unit: "1", values: [0.5, 0.1], label: b.name } },
    tables: { cuts: { columns: [{ key: "place", unit: "text" }, { key: a.id, unit: "1", label: a.name }], rows: [["receiver_1", 0.97]] } } });
  const product = screen.getByRole("group", { name: "Product" });
  fireEvent.change(within(product).getByRole("combobox", { name: "Reflux" }), { target: { value: "purity" } });
  fireEvent.change(within(product).getByRole("combobox", { name: "Ends at" }), { target: { value: "still_fraction" } });
  expect(within(product).queryByRole("textbox", { name: "Reflux ratio L/D" })).toBeNull();
  await run();
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  const request = calculate.mock.calls[0][2] as { charge: object; steps: Record<string, unknown>[] };
  expect(request.charge).toEqual({ [a.id]: 5000, [b.id]: 5000 });
  expect(request.steps[0]).toEqual({ name: "Start", reflux: "total", duty: 100000, receiver: 1, until: "time", value: 1800 });
  expect(request.steps[1]).toEqual({ name: "Product", reflux: "purity", purity: 0.95, lowest_ratio: 0.5, duty: 100000, receiver: 1, until: "still_fraction", component: a.id, value: 0.95 });
  const drum = await screen.findByRole("region", { name: "Composition in the drum" });
  for (const c of [a, b]) expect(within(drum).getAllByText(c.name).length).toBeGreaterThan(0);
  expect(screen.getByRole("row", { name: /Receiver 1/ })).toHaveTextContent("0.97");
  fireEvent.click(screen.getByRole("button", { name: "Add row" }));
  expect(screen.getAllByRole("combobox", { name: "Reflux" })).toHaveLength(3);
});

it("adds a feed and a jacket to the batch reactor (T404, T405)", async () => {
  const calculate = open("Batch reactor", { ok: false });
  fireEvent.click(screen.getByRole("button", { name: "Add a feed" }));
  const type = (label: string, value: string) => { const box = screen.getByRole("textbox", { name: label }); fireEvent.change(box, { target: { value } }); fireEvent.blur(box); };
  const feed = within(screen.getByText("Feed 1").closest("fieldset")!);
  const flow = feed.getByRole("textbox", { name: doc.components[0].name });
  fireEvent.change(flow, { target: { value: "2" } });
  fireEvent.blur(flow);
  type("Until (empty: end)", "100");
  expect(screen.queryByRole("combobox", { name: "Heat transfer" })).toBeNull(); // not at constant temperature
  fireEvent.change(screen.getByRole("combobox", { name: "Heat" }), { target: { value: "duty" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Heat transfer" }), { target: { value: "coil" } });
  await run();
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  const request = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(request.feeds).toEqual([{ flows: { [doc.components[0].id]: 2 }, temperature: 298.15, end: 100 }]);
  expect(request.jacket).toEqual({ kind: "coil", coefficient: 500, area: 5, inlet_temperature: 290, flow: 1, heat_capacity: 4180 });
  expect(request).not.toHaveProperty("withdrawal");
});
