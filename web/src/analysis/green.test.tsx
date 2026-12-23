import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json")!.doc;
const q = (value: number, unit = "1") => ({ value, unit });

it("sends the outlet roles and the product component and shows the metrics (T259)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { e_factor: q(0.42), e_factor_simple: q(0.4), pmi: q(1.42), atom_economy: q(0.8396) },
    green: { streams: [{ id: "S1", unit: "FEED-1", role: "input", mass_flow: q(2, "kg/s"), water: q(0, "kg/s") },
      { id: "S9", unit: "PROD-2", role: "product", mass_flow: q(1.5, "kg/s"), water: q(0, "kg/s") }],
    reactions: [{ unit: "R-1", index: 1, stoichiometry: { toluene: -1, hydrogen: -1, benzene: 1, methane: 1 }, atom_economy: { benzene: q(0.8396), methane: q(0.1724) } }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Green metrics" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(screen.getByText("Mark at least one outlet as product.")).toBeInTheDocument());
  expect(button).toBeDisabled();
  fireEvent.change(screen.getByRole("combobox", { name: /^PROD-2/ }), { target: { value: "product" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Product component" }), { target: { value: "benzene" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Atom economy of the reactions" })).toHaveTextContent("benzene");
  expect(screen.getByText("E-factor (complete)")).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toEqual({ outlets: { "PROD-2": "product" }, product_components: ["benzene"], desired: "benzene" });
});
