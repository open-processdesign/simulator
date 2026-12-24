import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult, NetworkMatch, SankeyLink, SankeyNode } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { emptyFlowsheet } from "@/opd/types";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { networkOrder } from "./networkGrid";
import { sankeyLayout } from "./sankey";

const node = (id: string, kind: SankeyNode["kind"] = "unit", part: Partial<SankeyNode> = {}): SankeyNode =>
  ({ id, label: id, kind, external: 0, generation: null, throughput: 1, residual: 0, relative_residual: 0, ...part });
const link = (id: string, source: string, target: string, value: number): SankeyLink => ({ id, source, target, value, kind: "stream", label: id });
const NODES = [node("F", "feed"), node("M"), node("S", "unit", { residual: -0.5, relative_residual: -0.17 }), node("P", "product")];
const LINKS = [link("1", "F", "M", 2), link("2", "M", "S", 3), link("3", "S", "P", 2), link("4", "S", "M", 1)];
const doc = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json")!.doc;

async function calculate() {
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
}
const engine = (answer: AnalysisResult) => {
  const call = vi.fn(async (..._: unknown[]) => answer);
  const results = { converged: true, streams: { S1: { temperature: { value: 300, unit: "K" } } }, units: { "H-1": { duty: { value: 5, unit: "W" } } } };
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results } } });
  return { call, client: (): EngineClient => ({ ...fakeEngine(), simulate, calculate: call }) as never };
};

it("lays a Sankey diagram out by flow, with the recycle running back (T260)", () => {
  const plan = sankeyLayout(NODES, LINKS);
  const at = Object.fromEntries(plan.nodes.map((n) => [n.id, n]));
  expect(at.F.x).toBeLessThan(at.M.x);
  expect(at.M.x).toBeLessThan(at.S.x);
  expect(at.S.x).toBeLessThan(at.P.x);
  expect(plan.links.filter((l) => l.back).map((l) => l.id)).toEqual(["4"]);
  expect(plan.links[1].width).toBeCloseTo(1.5 * plan.links[0].width, 9);
  expect(at.M.height).toBeCloseTo(plan.links[1].width, 9);
  expect(Math.max(...plan.nodes.map((n) => n.y + n.height))).toBeLessThan(plan.height);
  expect(sankeyLayout([node("A")], []).nodes).toEqual([]);
});

it("shows the Sankey diagram and names the unit whose balance is open", async () => {
  const { call, client } = engine({ ok: true, issues: [], mode: "mass", limit: 1e-4, nodes: NODES as never, links: LINKS });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), client);
  fireEvent.click(screen.getByRole("button", { name: "Sankey diagram" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await calculate();
  expect(await screen.findByRole("img", { name: "Flow diagram" })).toBeInTheDocument();
  const rows = within(screen.getByRole("region", { name: "Balance of the units" })).getAllByRole("row");
  expect(rows[1]).toHaveTextContent("Closed");
  expect(rows[2]).toHaveTextContent(/SOpen/);
  expect(call.mock.calls[0][2]).toEqual({ mode: "mass" });
});

const match = (hot: string | null, cold: string | null, t: number[], region = 0): NetworkMatch =>
  ({ hot, cold, duty: 1000, hot_in: t[0], hot_out: t[1], cold_in: t[2], cold_out: t[3], hot_fraction: 1, cold_fraction: 1, area: null, region });

it("orders the exchangers from the hot to the cold end of both streams (T253)", () => {
  const matches = [match("H", null, [330, 310, 300, 300], 1), match("H", "C", [400, 330, 300, 360], 1), match(null, "C", [450, 450, 360, 390], 0)];
  expect(networkOrder(matches)).toEqual([2, 1, 0]);
});

it("sends the stream table in SI and draws the network", async () => {
  const { call, client } = engine({ ok: true, issues: [], units: 2, targets: { heating: 1000, cooling: 0, pinches: [{ hot: 363.15, cold: 353.15 }] },
    matches: [match("H1", "C2", [443.15, 363.15, 353.15, 413.15]), match(null, "C1", [500, 500, 390, 408.15])] });
  renderWithApp(<AnalysisPage />, emptyFlowsheet("t"), client);
  fireEvent.click(screen.getByRole("button", { name: "Heat exchanger network" }));
  await calculate();
  expect(await screen.findByRole("img", { name: "Grid diagram" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Exchangers" })).toHaveTextContent("Heater");
  const sent = call.mock.calls[0][2] as { approach: number; streams: Record<string, unknown>[] };
  expect(sent.approach).toBe(10);
  expect(sent.streams[0]).toEqual({ id: "H1", side: "hot", supply_temperature: 443.15, target_temperature: 333.15, heat_capacity_flow: 3000 });
});

it("asks for two goals and an input, and shows the front with its balanced point (T294)", async () => {
  const T = { kind: "unit" as const, id: "H-1", field: "temperature" }, Q = { kind: "unit" as const, id: "H-1", field: "duty" }, S = { kind: "stream" as const, id: "S1", field: "temperature" };
  const point = (t: number) => ({ variables: [{ value: t, unit: "K" }], objectives: [{ value: 10 * t, unit: "W" }, { value: t, unit: "K" }] });
  const { call, client } = engine({ ok: true, issues: [], variables: [T], objectives: [{ objective: Q, goal: "minimize" }, { objective: S, goal: "maximize" }],
    points: [point(800), point(850), point(900)], knee: point(850), solutions: 40, limit_reached: true });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), client);
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  fireEvent.click(screen.getByRole("button", { name: "Several goals (Pareto)" }));
  expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
  await waitFor(() => expect(screen.getAllByRole("combobox", { name: "Of this result" })[0].querySelectorAll("option").length).toBeGreaterThan(2));
  const [first, second] = screen.getAllByRole("combobox", { name: "Of this result" });
  fireEvent.change(first, { target: { value: "unit|H-1|duty" } });
  fireEvent.change(second, { target: { value: "stream|S1|temperature" } });
  fireEvent.change(screen.getByRole("combobox", { name: "By changing" }), { target: { value: "unit|H-1|temperature" } });
  await calculate();
  expect(await screen.findByRole("region", { name: "Balanced point" })).toHaveTextContent("850");
  expect(screen.getByText(/run limit was reached/)).toBeInTheDocument();
  const sent = call.mock.calls[0][2] as { objectives: unknown[]; variables: { variable: unknown; lower: number; upper: number }[]; max_solutions: number };
  expect(sent.objectives).toEqual([{ goal: "minimize", objective: Q }, { goal: "maximize", objective: S }]);
  expect(sent.variables[0].lower).toBeLessThan(sent.variables[0].upper);
  expect(sent.max_solutions).toBe(60);
});
