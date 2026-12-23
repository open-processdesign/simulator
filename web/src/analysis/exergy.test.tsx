import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "benzene-toluene-column.opd.json")!.doc;
const w = (value: number) => ({ value, unit: "W" });
const stream = (total: number) => ({ missing_components: [], physical: { molar: null, flow: w(total / 10) }, chemical: { molar: null, flow: w(total * 0.9) }, total: { molar: null, flow: w(total) } });

it("sends the environment, outlet fates and boundary temperatures and shows where exergy is destroyed (T251, T252)", async () => {
  const unit = (destruction: number, heat_transfers: NonNullable<AnalysisResult["exergy"]>["units"][string]["heat_transfers"] = []) => ({
    basis: "total" as const, complete: true, stream_in: w(1e6), stream_out: w(1e6 - destruction), work: null, heat: null, destruction: w(destruction), heat_transfers });
  const result: AnalysisResult = { ok: true, issues: [], exergy: {
    complete: true, environment: { T0: 298.15, P0: 101325, relative_humidity: 0.5 },
    units: { "P-1": unit(200), "T-1": unit(1e6, [{ result: "reboiler_duty", utility: "lp_steam", duty: w(2e6), temperature: { value: 420, unit: "K" }, exergy: w(5.8e5) }]), "H-1": unit(2.3e5) },
    outlets: { S4: { unit: "PROD-1", fate: "product", exergy: w(1.3e8) }, S5: { unit: "PROD-2", fate: "loss", exergy: w(2.3e8) } },
    totals: { basis: "total", exergy_in: w(3.7e8), products: w(1.3e8), losses: w(2.4e8), destruction: w(1.23e6), residual: w(0), efficiency: { value: 0.3627, unit: "1" } },
    streams: { S1: stream(3.7e8), S4: stream(1.3e8) } } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const units = { "H-1": { duty: w(4e5) }, "T-1": { condenser_duty: w(-2e6), reboiler_duty: w(2e6) }, "P-1": { power: w(500) } };
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Exergy analysis" }));
  expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await waitFor(() => expect(screen.queryByText("Run the flowsheet first.")).toBeNull());
  // Three duties have boundary fields; the pump's power does not.
  expect(screen.getAllByRole("textbox", { name: / · (Duty|Condenser|Reboiler)$/ })).toHaveLength(3);
  fireEvent.change(screen.getByRole("combobox", { name: /^PROD-2/ }), { target: { value: "loss" } });
  const condenser = screen.getByRole("textbox", { name: /^T-1.* · Condenser$/ });
  fireEvent.change(condenser, { target: { value: "300" } });
  fireEvent.blur(condenser);
  fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
  const table = await screen.findByRole("region", { name: "Balance of each unit" });
  const rows = within(table).getAllByRole("row");
  expect(rows[1]).toHaveTextContent(/^T-1/);
  expect(rows[3]).toHaveTextContent(/^P-1/);
  expect(screen.getByText("Exergy efficiency [%]").nextElementSibling).toHaveTextContent("36.3");
  expect(screen.getByRole("region", { name: "Heat transfers" })).toHaveTextContent("Reboiler (Low-pressure steam)");
  const request = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(calculate.mock.calls[0][0]).toBe("exergy");
  expect(request.outlets).toEqual({ "PROD-2": "loss" });
  expect(request.approach).toBe(10);
  expect(request.relative_humidity).toBe(0.5);
  expect(Object.keys(request.heat_temperatures as object)).toEqual(["T-1"]);
  expect(Object.keys((request.heat_temperatures as Record<string, object>)["T-1"])).toEqual(["condenser_duty"]);
});
