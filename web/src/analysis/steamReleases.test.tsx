import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { emptyFlowsheet } from "@/opd/types";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

function open(title: string, answer: object) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...answer }));
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: title }));
  return calculate;
}
async function calculateNow(calculate: ReturnType<typeof open>) {
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  return calculate.mock.calls[0] as [string, null, Record<string, never>];
}
const steam = { equipment: { B1: { kind: "boilers", flow: 4.2, fuel_energy: 1.3e7 }, T1: { kind: "turbines", flow: 3, power: 1e6 } }, headers: { HP: { pressure: 4e6, temperature: 673 } },
  deaerator: { steam_flow: 0.04 }, totals: { power: 1e6, fuel_energy: 1.3e7, makeup_flow: 0.8, spray_flow: 0.2 } };

it("lets the boiler and valve without a flow close the headers they feed (T255)", async () => {
  const [tool, , request] = await calculateNow(open("Steam network", steam));
  expect(tool).toBe("steam_network");
  expect((request.headers as { id: string; balance: string }[]).map((h) => [h.id, h.balance])).toEqual([["HP", "B1"], ["LP", "V1"]]);
  expect(request.boilers[0]).not.toHaveProperty("flow");
  expect(request).not.toHaveProperty("prices");
  expect(within(await screen.findByRole("region", { name: "Equipment" })).getByText("Turbine, power")).toBeInTheDocument();
});

it("keeps the equipment on a header that is renamed and asks for one free flow", () => {
  open("Steam network", steam);
  fireEvent.change(screen.getByLabelText("Name 1", { selector: "input[value=HP]" }), { target: { value: "VHP" } });
  expect(screen.getByLabelText("T1 From")).toHaveValue("VHP");
  const flow = screen.getByLabelText("B1 Flow");
  fireEvent.change(flow, { target: { value: "3" } });
  fireEvent.blur(flow);
  expect(screen.getByText(/^VHP: leave the flow/)).toBeInTheDocument();
});

it("asks for the cheapest operation with prices per joule (T254)", async () => {
  const calculate = open("Steam network", { ...steam, active_limits: { T1: ["max_flow"] }, operating_cost: 0.1, bought_power: 5e5, sold_power: 0 });
  fireEvent.change(screen.getByRole("combobox", { name: "Calculate" }), { target: { value: "cost" } });
  const [tool, , request] = await calculateNow(calculate);
  expect(tool).toBe("optimise_steam_network");
  expect(request.prices).toEqual({ fuel: 1e-8, water: 0.002, buy_power: 0.1 / 3.6e6, sell_power: 0.06 / 3.6e6 });
  expect(request.turbines[0]).toMatchObject({ max_flow: 3 });
  expect(await screen.findByText("at its limit")).toBeInTheDocument();
});

it("sends the experiments of a kinetic fit and shows the parameters (T293)", async () => {
  const [, , request] = await calculateNow(open("Kinetic fit", { parameters: { k0: 1.2e6, Ea: 55000 }, parameter_order: ["k0", "Ea"], standard_errors: { k0: 1e4, Ea: 100 }, intervals_95: { k0: [1.1e6, 1.3e6], Ea: [54800, 55200] },
    correlation: [[1, 0], [0, 1]], reference_temperature: 335, k_ref: 0.003, rmse: 2.2, experiments: [{ temperature: 320, points: [{ time: 600, measured: { A: 464 }, calculated: { A: 470 }, residuals: { A: 6 } }] }] }));
  expect(request.fit).toEqual(["k0", "Ea"]);
  expect(request.experiments).toHaveLength(3);
  expect(request.experiments[0]).toMatchObject({ temperature: 320, initial: { A: 1000, B: 0 } });
  expect(await screen.findByRole("img", { name: "Measured and calculated" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Result" })).toHaveTextContent("55,000± 100");
});

const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
function solved(title: string, answer: object) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...answer }));
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: title }));
  return calculate;
}
const runFlowsheet = async () => {
  const button = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
};
const q = (value: number, unit = "kg") => ({ value, unit });

it("checks a waste outlet against a limit in mg/L (T268)", async () => {
  const calculate = solved("Waste streams", { outlets: [{ outlet: "LIQ", stream: "S3", type: "liquid", totals: { annual_mass: q(2e6), total_organic_carbon: q(0.9, "kg/m3") }, components: {},
    missing: [{ field: "volumetric_flow" }], limits: [{ metric: "total_organic_carbon", component: null, max: q(0.05), actual: q(0.9), exceeded: true }] }] });
  await runFlowsheet();
  expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
  fireEvent.change(screen.getByRole("combobox", { name: /^LIQ/ }), { target: { value: "liquid" } });
  fireEvent.click(screen.getByRole("button", { name: "Limit" }));
  const [, , request] = await calculateNow(calculate);
  expect(request.outlets).toEqual({ LIQ: { type: "liquid", limits: [{ metric: "total_organic_carbon", max: 0.05 }] } });
  expect(await screen.findByText("exceeded")).toBeInTheDocument();
  expect(screen.getByText("Not known: volume flow")).toBeInTheDocument();
});

it("adds up what goes to air and water, and says when something is missing (T269)", async () => {
  const calculate = solved("Emissions", { complete: false, missing: [{ source: "vented", id: "S9" }], totals: { air: { "124-38-9": q(3e6) }, water: {} },
    sources: [{ source: "burned", id: "S2", outlet: "VAP", medium: "air", annual_mass: {}, total_mass: q(3e6) }] });
  await runFlowsheet();
  fireEvent.change(screen.getByRole("combobox", { name: /^VAP/ }), { target: { value: "burned" } });
  const [, , request] = await calculateNow(calculate);
  expect(request.outlets).toEqual({ VAP: "burned", LIQ: "product" });
  expect(await screen.findByRole("region", { name: "To air" })).toHaveTextContent("CO₂124-38-93,000.000");
  expect(screen.queryByRole("region", { name: "To water" })).not.toBeInTheDocument();
  expect(screen.getByText(/could not be calculated.*S9/)).toBeInTheDocument();
});
