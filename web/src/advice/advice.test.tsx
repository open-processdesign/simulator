import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import i18n from "@/i18n";
import type { Flowsheet } from "@/opd/types";
import { reportHtml } from "@/report/render";
import { advicePart } from "@/report/advice";
import { ResultsPage } from "@/results/ResultsPage";
import { RunButton } from "@/results/RunButton";
import { DEFAULT_WORKSPACE, getWorkspace, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import flash from "../../../examples/flash-drum.opd.json";
import type { Advice, Rule, Tried } from "./types";
import { adviceWords, sorted } from "./words";

const doc = flash as unknown as Flowsheet;
const both = (s: string) => ({ en: s, tr: `${s} (tr)` });
const rule = (id: string, more: Partial<Rule> = {}): Rule => ({ id, group: "heat", limits: { approach: { value: 10, unit: "K" } }, reason: both(`Why ${id}.`), drawback: both("One more exchanger."), range: both("Heaters."),
  own: null, sources: [{ text: "A lecture", url: "https://example.org/x" }], check: "solve_copy", ...more });
const heat: Advice = { id: "hot_product/P-1/H-1", rule: "hot_product", units: ["P-1", "H-1"], about: null, check: "solve_copy", change: [{ op: "exchange" }],
  values: { recoverable_duty: { value: 250000, unit: "W" }, heating_duty: { value: 1e6, unit: "W" }, hot_supply: { value: 400, unit: "K" }, cold_supply: { value: 300, unit: "K" } }, estimate: { heating: { value: -250000, unit: "W" } } };
const pump: Advice = { id: "no_effect/V-1", rule: "no_effect", units: ["V-1"], about: null, check: "solve_copy", change: [{ op: "remove" }], values: {}, estimate: {} };
const found = { advice: [heat, pump], rules: [rule("hot_product"), rule("no_effect")] };
const figure = (before: number, after: number, unit: string) => ({ before, after, difference: after - before, unit });
const tried = (more: Partial<Tried> = {}): Tried => ({ ok: true, issues: [], outcome: "better", payback: 1.23, products: [], document: { ...doc, results: {} }, missing: { utilities: [], equipment: [] },
  figures: { heating: figure(1e6, 7.5e5, "W"), annual_cost: figure(90000, 70000, "USD"), power: figure(0, 0, "W"), capital: { ...figure(1, 2, "USD"), difference: null } },
  economics: { discount_rate: 0.1, operating_years: 10, assumed: true }, facts: {}, ...more });
const units = { toDisplay: (_: string, v: number) => v, unit: (k: string) => k, digits: () => 0 } as never;

afterEach(async () => { setWorkspace(DEFAULT_WORKSPACE); await i18n.changeLanguage("en"); });

function open(answer: Tried | Error) {
  const calculate = vi.fn(async (name: string) => {
    if (name === "advice_rules") return { ok: true, issues: [], version: 1, rules: found.rules };
    if (name === "advise") return { ok: true, issues: [], version: 1, advice: found.advice };
    if (answer instanceof Error) throw answer;
    return answer;
  });
  const simulate = async () => ({ ms: 1, result: { converged: true, engine: "reference", engine_version: "1", issues: [], document: { results: { converged: true, units: {}, streams: { S1: {} } } } } });
  window.location.hash = "#/results/advice";
  renderWithApp(<><RunButton /><ResultsPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), calculate, simulate }) as never);
  return calculate;
}
const start = async () => fireEvent.click(await screen.findByRole("button", { name: /run/i }));

it("keeps calculated advice apart from what a rule only suspects", async () => {
  const calculate = open(tried());
  await start();
  const waiting = await screen.findByRole("list", { name: "Not calculated yet" });
  const card = within(waiting).getByRole("article", { name: "Heat H-1 with the hot stream to P-1" });
  expect(card).toHaveTextContent("Rough estimate: Heating -250");
  expect(card).not.toHaveTextContent("Before");
  expect(screen.queryByRole("list", { name: "Calculated" })).toBeNull();

  fireEvent.click(within(card).getByRole("button", { name: "Calculate" }));
  const done = within(await screen.findByRole("list", { name: "Calculated" })).getByRole("article");
  expect(calculate).toHaveBeenCalledWith("try_advice", expect.objectContaining({ results: expect.anything() }), { change: heat.change, check: "solve_copy" });
  expect(done).toHaveTextContent("Costs less");
  expect(done).toHaveTextContent("pays for itself in 1.2 years");
  expect(done).toHaveTextContent("Equipment cost is that of a new plant");
  expect(done).toHaveTextContent("our assumption");
  expect(done).not.toHaveTextContent("Rough estimate");
  expect(within(done).queryByText(/^Power/)).toBeNull(); // zero before and after
  expect(within(waiting).getAllByRole("article")).toHaveLength(1);
});

it("hides a rule and shows it again", async () => {
  open(tried());
  await start();
  const card = await screen.findByRole("article", { name: "Remove V-1, which changes nothing" });
  fireEvent.click(within(card).getByRole("button", { name: "Hide this rule" }));
  await waitFor(() => expect(screen.queryByRole("article", { name: /V-1/ })).toBeNull());
  expect(getWorkspace().hiddenRules).toEqual(["no_effect"]);
  fireEvent.click(screen.getByRole("button", { name: "Show again" }));
  expect(await screen.findByRole("article", { name: /V-1/ })).toBeInTheDocument();
});

it("says when a calculation failed and lets the user try again", async () => {
  open(new Error("out of memory"));
  await start();
  const card = await screen.findByRole("article", { name: /V-1/ });
  fireEvent.click(within(card).getByRole("button", { name: "Calculate" }));
  expect(await within(card).findByRole("alert")).toHaveTextContent("out of memory");
  expect(within(card).getByRole("button", { name: "Calculate" })).toBeEnabled();
});

it("sorts by the calculated benefit, not by the estimate", () => {
  const items = ["a", "b", "c", "d"].map((id) => ({ ...heat, id }));
  const cost = (after: number) => tried({ figures: { annual_cost: figure(100, after, "USD") } });
  const answers = { a: tried({ outcome: "no_gain" }), b: cost(90), c: cost(50) };
  const order = sorted({ ...found, advice: items }, answers, []);
  expect(order.calculated.map((a) => a.id)).toEqual(["c", "b", "a"]);
  expect(order.open.map((a) => a.id)).toEqual(["d"]);
});

it("has a sentence for every answer, in both languages", async () => {
  const outcomes = ["better", "running_cost_lower", "simpler", "faster", "closes", "trade_off", "matters", "cost_unknown", "does_not_matter", "still_open", "no_gain", "product_lost", "not_solved"] as const;
  const full = tried({ outcome: "product_lost", missing: { utilities: ["E-1/duty"], equipment: ["E-1"] }, products: [{ product: "P-1", component: "benzene", flow: { before: 10, after: 9 }, fraction: { before: 0.99, after: 0.98 }, kept: false }],
    facts: { passes: { now: 40, start: 1, newton: null }, open: ["R-1"], largest: "P-1/flow", moved: { "P-1/flow": 0.05 }, lost: { benzene: { value: 1000, unit: "kg" } }, break_even: { value: 0.42, unit: "USD/kg" } } });
  for (const lang of ["en", "tr"]) {
    await i18n.changeLanguage(lang);
    const words = adviceWords(i18n.t.bind(i18n), units, lang);
    const lines = [...outcomes.map((o) => words.outcome(tried({ outcome: o }))), ...words.notes(full)];
    expect(lines).toHaveLength(outcomes.length + 10);
    for (const line of lines) expect(line).not.toMatch(/advice\.|analysis\.|{{/);
  }
});

it("prints what was calculated and names what was not", () => {
  const part = advicePart(found, { tried: { [heat.id]: tried() }, failed: {} }, [], i18n.t.bind(i18n), units, "en");
  const html = reportHtml({ title: "x", subtitle: "", meta: [], disclaimer: "" } as never, [part], "en");
  expect(html).toContain("Heat H-1 with the hot stream to P-1: Costs less");
  expect(html).toContain("Not calculated yet");
  expect(html).toContain("Remove V-1, which changes nothing.");
  const hidden = advicePart(found, { tried: {}, failed: {} }, ["no_effect"], i18n.t.bind(i18n), units, "en");
  expect(JSON.stringify(hidden)).toContain("not listed: 1");
});
