import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json")!.doc;

it("sends the fate of every outlet and the desired product and shows the metrics (T259)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], e_factor_with_water: 0.42, e_factor_without_water: 0.4, pmi: 1.42, reaction_mass_efficiency: null, carbon_efficiency: 0.9,
    boundary: { feeds: [{ unit: "FEED-1", stream: "S1", mass_flow: 2 }], outlets: [{ unit: "PROD-2", stream: "S9", fate: "product", mass_flow: 1.5 }] },
    reactions: [{ unit: "R-1", reaction: 1, desired_product: "benzene", atom_economy: 0.8396 }] };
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
  fireEvent.change(screen.getByRole("combobox", { name: "Desired product of the reactions" }), { target: { value: "benzene" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Product component" }), { target: { value: "benzene" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Atom economy of the reactions" })).toHaveTextContent("benzene");
  expect(screen.getByText("E-factor with water")).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toEqual({ outlets: Object.fromEntries(doc.units.filter((u) => u.type === "product").map((u) => [u.id, u.id === "PROD-2" ? "product" : "waste"])), product_components: ["benzene"], desired_product: "benzene" });
});
