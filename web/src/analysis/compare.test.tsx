import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { largestGap, usualModels } from "./ModelComparison";

const doc = flash as unknown as Flowsheet;
const open = async (engine: Partial<EngineClient>) => {
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), ...engine }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Model comparison" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Compare" })).toBeEnabled());
};

it("suggests models of the same family (T199)", () => {
  expect(usualModels("PR")).toEqual(["IDEAL", "PR", "SRK"]);
  expect(usualModels("NRTL")).toContain("UNIQUAC");
  expect(usualModels("UNIFAC")).toContain("UNIFAC");
});

it("measures the distance between two curves", () => {
  expect(largestGap([[0, 0], [0.5, 2], [1, 0]], [[0, 0], [1, 1]])).toBeCloseTo(1.5);
  expect(largestGap([[2, 0]], [[0, 0], [1, 1]])).toBeNull();
});

it("compares streams and duties of the whole flowsheet", async () => {
  const own = doc.thermo.package, sid = doc.streams[0].id, uid = doc.units.find((u) => u.type === "flash")!.id;
  const simulate = vi.fn(async (variant: unknown) => {
    const m = (variant as Flowsheet).thermo.package, k = m === own ? 0 : 1;
    if (m === "SRK") return { ms: 1, result: { converged: false, issues: [{ severity: "error", code: "x", message_key: "issues.unknown_id", target: null, params: {} }], document: {} } };
    return { ms: 1, result: { converged: true, issues: [], document: { results: { converged: true, streams: { [sid]: { temperature: { value: 350 + 2 * k, unit: "K" } } },
      units: { [uid]: { duty: { value: 1000 + 100 * k, unit: "W" } } } } } } };
  });
  await open({ simulate } as never);
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "flowsheet" } });
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  const streams = await screen.findByRole("region", { name: "Streams" });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(usualModels(own).length));
  expect((simulate.mock.calls[0][0] as Flowsheet).thermo.package).toBe(own);
  await waitFor(() => expect(within(streams).getByRole("row", { name: new RegExp(`^${sid}`) })).toHaveTextContent(/350\.00.*352\.00.*2\.00 K/));
  expect(within(screen.getByRole("region", { name: "Heat and power" })).getByRole("row", { name: new RegExp(uid) })).toHaveTextContent("10.0 %");
  expect(screen.getByText(/gave no answer/)).toHaveTextContent("Soave–Redlich–Kwong");
});

it("draws the diagrams of the models over each other and lists azeotropes", async () => {
  const column = (values: number[], unit = "1") => ({ unit, values });
  const calculate = vi.fn(async (_n: string, variant: unknown) => ({ ok: true, issues: [],
    azeotropes: (variant as Flowsheet).thermo.package === "IDEAL" ? [] : [{ x: { value: 0.25, unit: "1" }, temperature: { value: 340, unit: "K" } }],
    columns: { x: column([0, 0.5, 1]), y: column([0, (variant as Flowsheet).thermo.package === "IDEAL" ? 0.5 : 0.7, 1]), bubble: column([380, 360, 350], "K"), dew: column([380, 360, 350], "K") } }));
  await open({ calculate } as never);
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  await waitFor(() => expect(calculate).toHaveBeenCalledTimes(3));
  const table = await screen.findByRole("region", { name: "Property models" });
  await waitFor(() => expect(within(table).getAllByRole("row")).toHaveLength(4));
  expect(within(table).getByRole("row", { name: /Ideal/ })).toHaveTextContent("none–0.00 K0.200");
  expect(within(table).getByRole("row", { name: /Peng/ })).toHaveTextContent("0.250340.00––");
  expect(screen.getAllByRole("img")).toHaveLength(2);
  for (const box of screen.getAllByRole("checkbox", { checked: true }).slice(1)) fireEvent.click(box);
  expect(screen.getByText("Choose at least two models.")).toBeInTheDocument();
});
