import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { en, tr } from "@/i18n/locales";
import type { EngineClient } from "@/engine/client";
import type { EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { ResultsPage } from "./ResultsPage";
import { RunButton } from "./RunButton";
import { economicsWithSteps } from "./economics";
import { TRACE_STEPS } from "./traceCatalog";
import { CalculationSteps } from "./TraceView";
import { traceValue } from "./traceValue";

const doc: Flowsheet = {
  ...emptyFlowsheet("t"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "toluene", name: "toluene", cas: "108-88-3" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash" }, { id: "H-1", type: "heater" }],
  streams: [],
};

const q = (value: number, unit: string) => ({ value, unit });
// Numbers below only exercise the display; real numbers always come from the engine.
const solved: EngineResult = {
  converged: true, engine: "reference", engine_version: "opd-reference 0.1",
  document: { results: {
    engine: "reference", engine_version: "opd-reference 0.1", converged: true, streams: {},
    units: { "F-1": { duty: q(1653369, "W") } },
    traces: {
      "F-1": { references: ["rachford_rice"], steps: [
        { key: "common.pressure_spec", values: { pressure_in: q(101325, "Pa"), pressure_drop: q(0, "Pa"), pressure: q(101325, "Pa") } },
        { key: "flash.k_values_eos", table: { columns: [{ name: "z", unit: "1" }, { name: "K", unit: "1" }],
          rows: [{ label: "benzene", values: [0.5, 1.5308] }, { label: "toluene", values: [0.5, 0.6376] }] } },
        { key: "flash.rachford_rice", values: { vapor_fraction: q(0.4376, "1") }, table: {
          columns: [{ name: "beta", unit: "1" }, { name: "f", unit: "1" }],
          rows: [{ label: "1", values: [0.5, -0.01158] }, { label: "2", values: [0.4377, -1.67e-5] }] } },
      ] },
      "H-1": { steps: [{ key: "common.energy_balance", values: { duty: q(5000, "W") } }] },
    },
  } },
  issues: [],
};

const engine = (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 5 }) });

describe("reading a result (T318)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); window.location.hash = ""; });

  it("says what to look at under a message and what a step shows", async () => {
    const user = userEvent.setup();
    const warned: EngineResult = { ...solved, issues: [{ code: "pump.vapor_inlet", severity: "warning", message_key: "x", target: { kind: "unit", id: "F-1" }, params: {} }] };
    const asked: unknown[] = [];
    const explaining = (): EngineClient => ({
      ...fakeEngine(),
      simulate: async () => ({ result: warned, ms: 5 }),
      calculate: async (tool, _doc, request) => {
        if (tool === "explain") asked.push(request);
        return { diagnostics: [{ issue: warned.issues[0], checks: ["inspect_inlet_phase"] }], units: { "F-1": { findings: [{ key: "two_phase", step: 2, quantity: "vapor_fraction" }] } } } as never;
      },
    });
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, explaining);
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText(en.assistant.title)).toBeInTheDocument();
    expect(screen.getByText(en.assistant.checks.inspect_inlet_phase)).toBeInTheDocument();
    expect(asked[0]).toMatchObject({ converged: true, issues: warned.issues });
    await user.click(await screen.findByRole("button", { name: "Calculation steps" }));
    const finding = await screen.findByText(en.assistant.findings.two_phase);
    expect(finding.closest("li")).toHaveTextContent("Rachford");
  });
});

describe("show the calculation (T130)", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    window.location.hash = "";
  });

  it("shows each step with its equation, values, tables and sources, per unit", async () => {
    const user = userEvent.setup();
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, engine);
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Calculation steps" }));

    const panel = screen.getByRole("tabpanel", { name: "Calculation of F-1" });
    expect(within(panel).getByRole("heading", { name: "3. Rachford–Rice equation" })).toBeInTheDocument();
    expect(within(panel).getByText(/f\(β\) = Σ_i z_i \(K_i − 1\)/)).toBeInTheDocument();
    const kTable = within(panel).getByRole("table", { name: "K-values (equation of state)" });
    expect(within(within(kTable).getByRole("row", { name: /benzene/ })).getAllByRole("cell").map((c) => c.textContent))
      .toEqual(["0.5000", "1.5308"]);
    const rr = within(panel).getByRole("table", { name: "Rachford–Rice equation" });
    expect(within(rr).getByText("-1.670e-5")).toBeInTheDocument(); // small residuals in scientific notation
    expect(within(panel).getByText("Rachford & Rice, J. Pet. Technol. 4 (1952) 19")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /H-1/ }));
    const heater = screen.getByRole("tabpanel", { name: "Calculation of H-1" });
    expect(within(heater).getByText("Q = F · (h_out − h_in)")).toBeInTheDocument();
    expect(within(heater).getByText("5,000")).toBeInTheDocument();
  });

  it("has a title and text in both languages for every step in the catalog", () => {
    type Steps = Record<string, Record<string, { title: string; text: string }>>;
    for (const locale of [en, tr]) {
      const steps = (locale as unknown as { trace: { steps: Steps } }).trace.steps;
      for (const key of Object.keys(TRACE_STEPS)) {
        const [group, name] = key.split(".");
        expect(steps[group]?.[name]?.title, `${key}`).toBeTruthy();
        expect(steps[group]?.[name]?.text, `${key}`).toBeTruthy();
      }
    }
  });

  it("knows every step, value and source that the engine writes (T312)", () => {
    const python = ["unit_traces.py", "adapters/trace.py", "costing.py", "utilities.py", "economics.py", "solver_traces.py", "property_traces.py"].map((f) => readFileSync(resolve(__dirname, "../../../engine/opd_engine", f), "utf8")).join("\n");
    const keys = [...python.matchAll(/"((?:common|valve|machine|pump|exchanger|separator|pipe|reactor|column|flash|mixer|splitter|cost|utility|economics|recycle|optimiser|stream)\.[a-z_]+)"/g)].map((m) => m[1]);
    expect(new Set(keys).size).toBeGreaterThan(85);
    for (const key of keys) expect(TRACE_STEPS[key], key).toBeTruthy();
    const names = [...python.matchAll(/"(\w+)": q\(/g), ...python.matchAll(/(?<!get)\("(\w+)", "(?:[A-Z][\w/]*|1|[a-z0-9]{1,3}(?:\/\w+)*)"\)/g)].map((m) => m[1]);
    for (const { trace } of [en, tr] as unknown as { trace: { values: Record<string, string> } }[]) {
      for (const name of names) expect(trace.values[name], name).toBeTruthy();
    }
  });

  it("shows counts whole, differences without the zero offset and very large constants short", async () => {
    const user = userEvent.setup();
    const steps = [{ key: "exchanger.zoned_ua", values: { zones: q(41, "1"), minimum_approach: q(10, "K") },
      table: { columns: [{ name: "Q", unit: "W" }, { name: "ν_1", unit: "1" }, { name: "equilibrium_constant", unit: "1" }], rows: [{ label: "0", values: [0, -1, 2.5e9] }] } }];
    const results = { ...(solved.document as { results: object }).results, traces: { "H-1": { steps } } };
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, () => ({ ...fakeEngine(), simulate: async () => ({ result: { ...solved, document: { results } } as EngineResult, ms: 5 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Calculation steps" }));
    const panel = screen.getByRole("tabpanel", { name: "Calculation of H-1" });
    expect(within(panel).getByText("41")).toBeInTheDocument();
    expect(within(panel).getByText("10.00")).toBeInTheDocument();
    expect(within(panel).getByRole("columnheader", { name: "Stoichiometric coefficient, reaction 1" })).toBeInTheDocument();
    expect(within(panel).getByText("2.500e+9")).toBeInTheDocument();
  });
});

describe("steps of costs and economics (T1407)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); window.location.hash = ""; });
  const input = { currency: "EUR", reference_purchase_cost: 1e5, reference_cepci: 400, estimate_cepci: 800, installation_factor: 3, other_capex: 5e4,
    annual_opex: 1e5, annual_revenue: 3e5, operating_years: 10, discount_rate: 0.1 };

  it("shows the steps of the number that is chosen, only when asked", async () => {
    const user = userEvent.setup();
    const step = (cost: number) => ({ references: ["turton"], steps: [
      { key: "cost.sum", values: { purchase_cost: q(cost, "USD") }, table: { columns: [{ name: "purchase_cost", unit: "USD" }], rows: [{ label: "P-1/centrifugal_pump", values: [cost] }] } }] });
    renderWithApp(<CalculationSteps traces={{ "P-1/centrifugal_pump": step(1234), total: step(5678) }} label={(id) => id} />, doc, engine);
    expect(screen.queryByRole("group", { name: /Calculation of/ })).not.toBeInTheDocument();
    await user.click(screen.getByText(i18n.t("trace.how")));
    const total = await screen.findByRole("group", { name: "Calculation of total" });
    expect(within(total).getByRole("rowheader")).toHaveTextContent("P-1 · Centrifugal pump");
    expect(within(total).getByRole("columnheader", { name: "Purchase cost [USD]" })).toBeInTheDocument();
    expect(within(total).getByText(/Turton et al\./)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText(i18n.t("trace.which")), "P-1/centrifugal_pump");
    expect(within(screen.getByRole("group", { name: "Calculation of P-1/centrifugal_pump" })).getAllByText("1,234")).toHaveLength(2);
  });

  it("shows what the solvers did when a run has no results (T1408)", async () => {
    const user = userEvent.setup();
    const traces = { "recycle/S5": { references: ["wegstein"], steps: [
      { key: "recycle.start", values: { tear_streams: q(1, "1") }, table: { columns: [{ name: "start_temperature", unit: "K" }], rows: [{ label: "S5", values: [300] }] } },
      { key: "recycle.wegstein", values: { passes: q(200, "1") }, table: { columns: [{ name: "recycle_change", unit: "1" }, { name: "flow_change", unit: "mol/s" }], rows: [{ label: "200", values: [0.02, 4e-6] }] } },
      { key: "recycle.stop_limit", values: { recycle_change: q(0.02, "1"), tolerance: q(1e-8, "1"), iteration_limit: q(200, "1") } }] } };
    const failed = { ...solved, converged: false, document: {}, issues: [], traces } as unknown as EngineResult;
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, () => ({ ...fakeEngine(), simulate: async () => ({ result: failed, ms: 5 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Calculation steps" }));
    const panel = screen.getByRole("tabpanel", { name: "Calculation of Recycle at S5" });
    expect(within(panel).getByRole("heading", { name: "3. Why it stopped: limit of iterations" })).toBeInTheDocument();
    expect(within(panel).getByText("1.000e-8")).toBeInTheDocument();
    expect(within(panel).getByText("4.000e-6")).toBeInTheDocument(); // a small residual is not shown as zero
  });

  it("shows the steps of a stream that is chosen (T1409)", async () => {
    const user = userEvent.setup();
    const traces = Object.fromEntries(["S1", "S2"].map((id, k) => [`stream/${id}`, { steps: [
      { key: "stream.density_method", values: { density: q(2.5 + k, "kg/m3") }, table: { columns: [{ name: "molar_volume", unit: "m3/mol" }], rows: [{ label: "vapor", values: [0.03] }] } }] }]));
    renderWithApp(<><RunButton /><ResultsPage /></>, doc, () => ({ ...fakeEngine(), simulate: async () => ({ result: { ...solved, traces }, ms: 5 }) }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Calculation steps" }));
    await user.selectOptions(screen.getByLabelText("Properties of a stream"), "S2");
    const panel = screen.getByRole("tabpanel", { name: "Calculation of Stream S2" });
    expect(within(panel).getByText("3.500")).toBeInTheDocument();
    expect(within(panel).getByRole("rowheader", { name: "Vapour" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /F-1/ }));
    expect(screen.getByRole("tabpanel", { name: "Calculation of F-1" })).toBeInTheDocument();
  });

  it("takes the steps of the quick economics from its own calculation", () => {
    const { results, trace } = economicsWithSteps(input)!;
    const value = (key: string, name: string) => trace.steps.find((s) => s.key === `economics.${key}`)!.values![name].value;
    expect(value("npv_level", "npv")).toBe(results.npv);
    expect(value("npv_level", "annual_net_cash_flow") * value("npv_level", "annuity_factor") - value("npv_level", "total_capex")).toBeCloseTo(results.npv, 6);
    const other = economicsWithSteps({ ...input, discount_rate: 0.2 })!.trace.steps.find((s) => s.key === "economics.annuity")!;
    expect(other.values!.annuity_factor.value).toBeLessThan(value("annuity", "annuity_factor"));
  });

  it("keeps the unit of the correlation, of the bar and of another currency", () => {
    const units = { set: "ENGLISH", unit: () => "ft²", toDisplay: (_: string, v: number) => v * 10, digits: () => 1 } as never;
    expect(traceValue("capacity", "m2", 12.5, units, "en")).toEqual({ text: "12.50", unit: "m²" });
    expect(traceValue("npv", "EUR", 1500, units, "en")).toEqual({ text: "1,500", unit: "EUR" });
    expect(traceValue("operating_time", "s", 28_800_000, units, "en")).toEqual({ text: "8,000", unit: "h" });
  });
});
