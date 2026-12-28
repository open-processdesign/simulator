import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import answers from "@/thermo/fixtures/butanol-water.json";
import { clearMethodSearches } from "@/thermo/methodSearch";
import { clearMethodSolutions } from "@/thermo/methodSolve";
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
  const difference = vi.fn(async (_solved: Flowsheet, _request: { thermo: { package: string } }) => ({ ok: true, issues: [], first: uid, failed: [], thresholds: { flow: 0.01, temperature: 1, vapor_fraction: 0.01, heat: 0.02, heat_floor: 100 },
    units: [{ unit: "FEED", type: "feed", status: "same", why: [], loop: false },
      { unit: uid, type: "flash", status: "differs", why: ["flow", "heat"], loop: false, flow: 0.031, heat: { name: "duty", first: 1000, second: 1100 } }] }));
  const costs = vi.fn(async (solved: Flowsheet, basis: { operating_hours: number; capital_charge: number; cepci: number }) => {
    const k = solved.thermo.package === own ? 1 : 1.5, usd = (value: number, unit = "USD") => ({ value, unit });
    return { ok: true, issues: [], complete: k === 1, missing: k === 1 ? [] : [uid], basis: { ...basis, currency: "USD", prices: {} },
      equipment: [{ unit: uid, equipment: "vertical_vessel", items: 1, size: { value: 10 * k, unit: "m3" }, bare_module_cost: usd(1000) }],
      loads: [{ id: `${uid}/duty`, unit: uid, result: "duty", duty: { value: 1000 * k }, utility: "cooling_water" }],
      totals: { capital: usd(50000 * k), utilities: usd(2000 * k, "USD/year"), ...(k === 1 ? { annual: usd(12000, "USD/year") } : {}) } };
  });
  const decisions = vi.fn(async (request: { answers: { method: string; results: unknown }[] }) => ({ ok: true, issues: [], methods: [own, "IDEAL"], unsolved: request.answers.filter((a) => !a.results).map((a) => a.method), changes: 1,
    thresholds: { purity: 0.005, stages: 0.1, size: 0.1, duty: 0.05, capital: 0.1, utilities: 0.05, annual: 0.05 },
    rows: [{ quantity: "duty", name: "duty", unit: uid, measure: "W", values: { [own]: 1000, IDEAL: 1100 }, spread: 0.0909, changes: true },
      { quantity: "phase", name: "phase", stream: sid, values: { [own]: "liquid", IDEAL: "liquid" }, spread: null, changes: false }] }));
  const errors = (mean: number) => ({ temperature: { unit: "K", points: 5, failed: 0, mean, bias: mean, largest: 2 * mean } });
  const accuracy = vi.fn(async () => ({ ok: true, issues: [], cases: [{ case: "x", title: { en: "A mixture at 1 atm", tr: "1 atm'de bir karışım" }, source: { text: "A paper" }, components: [], units: [uid],
    differences: [{ what: "temperature", here: [300, 400], case: [320, 380] }], order: {},
    methods: [{ method: own, status: "compared", independence: "no", quantities: errors(0.5) }, { method: "IDEAL", status: "compared", independence: "yes", quantities: errors(3) }] }] }));
  const variants = vi.fn();
  const calculate = vi.fn(async (name: string, solved: unknown, { methods, ...request }: { methods: string[] }) => {
    if (name === "method_accuracy") return accuracy();
    if (name === "method_decisions") return decisions(request as never);
    if (name === "method_cost") return costs(solved as Flowsheet, request as never);
    if (name === "method_difference") return difference(solved as Flowsheet, request as never);
    expect(name).toBe("method_variants");
    variants();
    return { ok: true, issues: [], methods: methods.map((m) => ({ method: m, thermo: { ...doc.thermo, package: m } })) };
  });
  clearMethodSolutions();
  await open({ simulate, calculate } as never);
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "flowsheet" } });
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  const streams = await screen.findByRole("region", { name: "Streams" });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(usualModels(own).length));
  expect((simulate.mock.calls[0][0] as Flowsheet).thermo.package).toBe(own);
  await waitFor(() => expect(within(streams).getByRole("row", { name: new RegExp(`^${sid}`) })).toHaveTextContent(/350\.00.*352\.00.*2\.00 K/));
  expect(within(screen.getByRole("region", { name: "Heat and power" })).getByRole("row", { name: new RegExp(uid) })).toHaveTextContent("10.0 %");
  expect(screen.getByText(/gave no answer/)).toHaveTextContent("Soave–Redlich–Kwong");
  expect(within(screen.getByRole("region", { name: "Solutions" })).getAllByRole("row")).toHaveLength(4);

  // Where the methods part: the streams of the first one, the parameters of the second (T1419).
  const parting = await screen.findByRole("region", { name: "Where the methods part" });
  expect(await within(parting).findByText(`The two methods part at ${uid}.`)).toBeInTheDocument();
  expect(within(parting).getByRole("row", { name: new RegExp(uid) })).toHaveTextContent(/outlet flows by 3\.1 % of the inlet; Duty .* against /);
  expect(within(parting).queryByRole("row", { name: /FEED/ })).toBeNull();
  expect(difference.mock.calls[0][0].thermo.package).toBe(own);
  expect(difference.mock.calls[0][0].results).toMatchObject({ converged: true });
  expect(difference.mock.calls[0][1].thermo.package).toBe("IDEAL");

  // Sizes, utilities and annual cost, on one basis (T1420).
  const cost = await screen.findByRole("region", { name: "What the difference costs" });
  await waitFor(() => expect(within(cost).getByRole("row", { name: /^Annual cost/ })).toHaveTextContent("12,000–"));
  expect(within(cost).getByRole("row", { name: /\[m³\]/ })).toHaveTextContent("10.015.0");
  expect(within(cost).getByText(/^No size or no utility for/)).toHaveTextContent(uid);
  expect(new Set(costs.mock.calls.map(([, basis]) => JSON.stringify(basis))).size).toBe(1);
  expect(costs).toHaveBeenCalledTimes(2); // not the method that failed

  // What depends on the method (T1421).
  const depends = await screen.findByRole("region", { name: "What depends on the method" });
  expect(await within(depends).findByText("Results that change with the method: 1 of 2")).toBeInTheDocument();
  expect(within(within(depends).getByRole("table", { name: "Results that change" })).getByRole("row", { name: new RegExp(uid) })).toHaveTextContent(/9\.1 %5 %/);
  expect(within(depends).getByText(/^Whether the flowsheet can be solved/)).toHaveTextContent("Soave–Redlich–Kwong");
  expect(within(depends).getByText(/not proved right/)).toBeInTheDocument();

  // Errors against measurements that cover the flowsheet; no order with one independent method (T1422).
  const measured = await screen.findByRole("region", { name: "Compared with measurements" });
  expect(await within(measured).findByText(/^temperature: here/i)).toHaveTextContent("Temperature: here 300.00 – 400.00 K, measured 320.00 – 380.00 K");
  expect(within(measured).getByRole("row", { name: /Ideal/ })).toHaveTextContent("3.00 K6.00 Kyes");
  expect(within(measured).queryByText(/smallest mean error/)).toBeNull();
  expect(screen.getByRole("button", { name: "Report as PDF" })).toBeEnabled();

  // A second press solves nothing again, and another method is solved alone.
  await waitFor(() => expect(screen.getByRole("button", { name: "Compare" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  await waitFor(() => expect(variants).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.getByRole("button", { name: "Compare" })).toBeEnabled());
  expect(simulate).toHaveBeenCalledTimes(3);
  fireEvent.click(screen.getByRole("checkbox", { name: "NRTL" }));
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(4));
  expect((simulate.mock.calls[3][0] as Flowsheet).thermo.package).toBe("NRTL");
});

it("stops after the method that runs, keeps what is solved and leaves the flowsheet alone (T1418)", async () => {
  clearMethodSolutions();
  let release!: () => void;
  const gate = new Promise<void>((next) => { release = next; });
  const simulate = vi.fn(async (variant: unknown) => {
    if ((variant as Flowsheet).thermo.package === "IDEAL") await gate;
    return { ms: 1200, result: { converged: true, issues: [], document: { results: { converged: true, streams: {}, units: {} } } } };
  });
  const calculate = vi.fn(async (_n: string, _d: unknown, { methods }: { methods: string[] }) => ({ ok: true, issues: [], methods: methods.map((m) => ({ method: m, thermo: { ...doc.thermo, package: m } })) }));
  const before = JSON.stringify(doc);
  await open({ simulate, calculate } as never);
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "flowsheet" } });
  fireEvent.click(screen.getByRole("button", { name: "Compare" }));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("1 of 3 methods solved"));
  fireEvent.click(screen.getByRole("button", { name: "Stop" }));
  release();
  expect(await screen.findByText(/^Stopped after 2 of 3 methods\. Not solved: Soave/)).toBeInTheDocument();
  expect(simulate).toHaveBeenCalledTimes(2);
  expect(JSON.stringify(doc)).toBe(before);
  fireEvent.click(screen.getByRole("button", { name: "Compare" })); // goes on where it stopped
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(3));
  await waitFor(() => expect(screen.queryByText(/^Stopped after/)).toBeNull());
});

it("takes the methods that were not left out, and the flowsheet's own (T1418)", async () => {
  clearMethodSolutions(); clearMethodSearches();
  const calculate = vi.fn(async (name: string, _d: unknown, request: { methods?: string[]; behaviour?: unknown[] }) =>
    name === "method_evidence" ? { ok: true, issues: [], cases: [] } : name === "method_parameters" ? answers.method_parameters : name === "eliminate_methods" ? (request.behaviour!.length ? answers.last : answers.first)
      : { ok: true, issues: [], methods: answers.behaviour.methods.filter((m) => m.method === request.methods![0]) });
  await open({ calculate } as never);
  fireEvent.change(screen.getByLabelText("Compare"), { target: { value: "flowsheet" } });
  fireEvent.click(screen.getByRole("button", { name: "Leave out unsuitable methods first" }));
  expect(await screen.findByText(/^Left out as unsuitable: 1\./)).toBeInTheDocument();
  const chosen = screen.getAllByRole("checkbox", { checked: true }).map((c) => c.closest("label")!.textContent);
  expect(chosen).toContain("NRTL");
  expect(chosen.some((c) => c!.startsWith("Peng–Robinson"))).toBe(true);
  expect(chosen).not.toContain("Ideal (Raoult's law)");
  expect(screen.getByRole("checkbox", { name: "Ideal (Raoult's law)", hidden: true })).not.toBeChecked(); // still there for whoever wants it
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
