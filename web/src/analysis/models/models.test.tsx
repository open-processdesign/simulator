import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import tools from "@locales/tools.json";
import { TOOLS, type AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { en, tr, withPairs, type Pair, type Pairs } from "@/i18n/locales";
import { SidePanel } from "@/flowsheet/SidePanel";
import { emptyFlowsheet } from "@/opd/types";
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "../AnalysisPage";
import { DEFINITIONS } from ".";
import { buildRequest, startForm, startRows } from "./request";
import type { ModelDef } from "./types";

const q = (value: number, unit = "1") => ({ value, unit });
const definitions = Object.values(DEFINITIONS).flat();

/** Every key a definition puts on the screen. */
function keysOf(def: ModelDef): string[] {
  const inputs = def.fields.flatMap((f) => ("heading" in f ? [f.heading] : "options" in f ? [f.key, ...f.options.map((o) => `${f.key}_${o}`)]
    : "rows" in f ? [f.key, ...f.columns.flatMap((c) => [c.key, ...(c.options ?? []).map((o) => `${c.key}_${o}`)])] : [f.key]));
  return [...inputs, ...[...def.figures, ...(def.sides ?? [])].map(([key]) => key), ...(def.charts ?? []).flatMap((c) => [c.key, c.x]), ...(def.from ? ["no_source"] : [])];
}

it("has both languages for every text of the calculators", () => {
  const empty: string[] = [];
  const walk = (pairs: Pairs, path: string) => {
    for (const [key, v] of Object.entries(pairs)) {
      if (Array.isArray(v)) {
        const pairs = (v.length === 0 || Array.isArray(v[0]) ? v : [v]) as Pair[];
        if (pairs.some((pair) => pair.length !== 2 || pair.some((text) => !text.trim()))) empty.push(path + key);
      }
      else walk(v, `${path}${key}.`);
    }
  };
  walk(tools as unknown as Pairs, "");
  expect(empty).toEqual([]);
  expect(() => withPairs({ a: "x" }, { a: ["y", "z"] }, 0)).toThrow(/exists already/);
});

it("defines every calculator once and labels all it shows", () => {
  expect(definitions.map((d) => d.tool).sort()).toEqual([...TOOLS].sort());
  for (const texts of [en, tr] as unknown as Record<string, Record<string, unknown>>[]) for (const def of definitions) {
    const own = texts.analysis[def.tool] as Record<string, unknown>;
    for (const key of ["title", "intro", "help", "note"]) expect(own[key], `${def.tool}.${key}`).toBeTruthy();
    const missing = keysOf(def).filter((key) => { const name = key.split(".").pop()!; return !own[key] && !own[name] && !texts.quantities[name]; });
    expect(missing, def.tool).toEqual([]);
  }
});

/** The engine tests send these requests to the real calculators and look for these keys, so that form and engine cannot drift apart. */
it("keeps the requests and keys that the engine tests use", async () => {
  const contract = definitions.map((def) => {
    const forms = def.typed && def.from ? [false, true] : [def.typed === true];
    const requests = forms.map((typed) => buildRequest(def, { ...startForm(def), typed }, startRows(def), {}, { ...emptyFlowsheet("t"), components: [{ id: "a", name: "a" }, { id: "b", name: "b" }] }, {}));
    return { tool: def.tool, from: def.from ?? null, requests, values: def.figures.map(([key]) => key), sides: (def.sides ?? []).map(([key]) => key), columns: [...new Set((def.charts ?? []).flatMap((c) => [c.x, ...c.y]))] };
  });
  await expect(`${JSON.stringify(contract, null, 1)}\n`).toMatchFileSnapshot("../../../../engine/tests/data/tool_requests.json");
});

it("sizes a double-pipe exchanger from typed streams and from the solved flowsheet (T418)", async () => {
  const side = (velocity: number) => ({ velocity: q(velocity, "m/s"), reynolds: q(14050), h: q(2345, "W/m2/K"), friction_factor: q(0.03), pressure_drop: q(9000, "Pa") });
  const result: AnalysisResult = { ok: true, issues: [], values: { hairpins: q(6), branches: q(2), area: q(5.2, "m2"), u_overall: q(38.2, "W/m2/K") }, sides: { hot: side(0.107), cold: side(0.41) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const doc = EXAMPLES.find((e) => e.file === "toluene-cooler-shell-and-tube.opd.json")!.doc;
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: { "E-101": { duty: q(7.99e5, "W") } } } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Double-pipe heat exchanger" }));
  expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("combobox", { name: "Streams" }), { target: { value: "typed" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const sides = await screen.findByRole("region", { name: "Hot and cold stream" });
  expect(within(sides).getByRole("row", { name: /Velocity/ })).toHaveTextContent("0.107");
  const typed = calculate.mock.calls[0];
  expect(typed[0]).toBe("double_pipe");
  expect(typed[2]).toMatchObject({ hot: { mass_flow: 0.1, outlet_temperature: 333.15 }, tube_side: "cold", hairpin_length: 6 });
  expect(typed[2]).not.toHaveProperty("unit");
  expect(typed[2]).not.toHaveProperty("typed");
  expect(typed[2]).not.toHaveProperty("hairpins");
  expect((typed[2] as { cold: object }).cold).not.toHaveProperty("outlet_temperature");

  fireEvent.change(screen.getByRole("combobox", { name: "Streams" }), { target: { value: "flowsheet" } });
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  await waitFor(() => expect(screen.getByRole("combobox", { name: "Exchanger" })).toHaveValue("E-101"));
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalledTimes(2));
  expect(calculate.mock.calls[1][2]).toMatchObject({ unit: "E-101" });
  expect(calculate.mock.calls[1][2]).not.toHaveProperty("hot");
});

it("shows the areas of the standard orifices with their digits (T1264)", async () => {
  const sizes = { columns: [{ key: "letter", unit: "name" }, { key: "count", unit: "1" }, { key: "orifice_area", unit: "m2" }, { key: "capacity", unit: "kg/s" }], rows: [["L", 1, 0.00184064, 2.712]] };
  const result: AnalysisResult = { ok: true, issues: [], values: { area: q(0.0013574, "m2") }, tables: { sizes } };
  const doc = structuredClone(EXAMPLES[0].doc);
  const stream = { T: q(523.15, "K"), P: q(1e6, "Pa"), molar_flow: q(111, "mol/s"), vapor_fraction: q(1) };
  const results = { converged: true, streams: Object.fromEntries(doc.streams.map((s) => [s.id, stream])), units: {} };
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, doc, (): EngineClient => ({ ...fakeEngine(), simulate, calculate: async () => result }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Relief orifice for any fluid" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const table = await screen.findByRole("region", { name: "Standard orifices around the needed area" });
  expect(within(table).getAllByRole("cell").map((c) => c.textContent)).toEqual(["L", "1", "0.001841", "2.7120"]);
});

it("gives an exchanger of the flowsheet a geometry of another type (T418, T422, T423)", () => {
  const Probe = () => <output data-testid="geometry">{JSON.stringify(useFlowsheet().doc.units[0].options?.geometry ?? null)}</output>;
  const doc = { ...structuredClone(EXAMPLES[0].doc), units: [{ id: "E-1", type: "heat_exchanger", specs: {} }], streams: [] };
  renderWithApp(<><SidePanel selection={{ kind: "unit", id: "E-1" }} issues={null} onDeleted={() => {}} /><Probe /></>, doc as never);
  const geometry = () => JSON.parse(screen.getByTestId("geometry").textContent!);
  fireEvent.change(screen.getByRole("combobox", { name: "Type" }), { target: { value: "double_pipe" } });
  expect(geometry()).toMatchObject({ type: "double_pipe", hairpins: 4, branches: 1, tube_side: "cold", pipe_inner_diameter: 0.0779 });
  expect(geometry()).not.toHaveProperty("max_pressure_drop");
  expect(screen.queryByRole("checkbox", { name: "Use a shell-and-tube geometry" })).toBeNull();
  fireEvent.change(screen.getByRole("combobox", { name: "In the inner tube" }), { target: { value: "hot" } });
  expect(geometry().tube_side).toBe("hot");
  fireEvent.change(screen.getByRole("combobox", { name: "Type" }), { target: { value: "plate" } });
  expect(geometry()).toMatchObject({ type: "plate", plates: 21, chevron_angle: 45 });
  expect(geometry()).not.toHaveProperty("hairpins");
  expect(screen.getByRole("textbox", { name: "Plate width" })).toHaveValue("0.5");
  fireEvent.change(screen.getByRole("combobox", { name: "Type" }), { target: { value: "bell_delaware" } });
  expect(geometry()).toMatchObject({ type: "bell_delaware", tube_count: 160, baffle_cut: 0.25, layout: "triangular" });
  expect(geometry()).not.toHaveProperty("shell_baffle_clearance");
  for (const box of screen.getAllByRole("textbox")) expect(box).toHaveAccessibleName(/^[A-Z][^.]*$/);
  fireEvent.change(screen.getByRole("combobox", { name: "Type" }), { target: { value: "" } });
  expect(geometry()).toBeNull();
});

it("gives rows with many settings a block each, with the names of the other table to choose from (T1200)", async () => {
  const calculate = vi.fn(async (..._: unknown[]): Promise<AnalysisResult> => ({ ok: true, issues: [], values: {} }));
  renderWithApp(<AnalysisPage />, structuredClone(EXAMPLES[0].doc), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Flare and vent header" }));
  const second = screen.getByRole("group", { name: "PSV-2" });
  const pipe = within(second).getByRole("combobox", { name: "Enters pipe" });
  expect(within(pipe).getAllByRole("option").map((o) => o.textContent)).toEqual(["Stack", "Header", "A", "B"]);
  fireEvent.change(pipe, { target: { value: "Header" } });
  expect(within(second).getByRole("textbox", { name: "Flow" })).toHaveValue("3");
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  expect(calculate.mock.calls[0][2]).toMatchObject({ sources: [{ name: "PSV-1", pipe: "A" }, { name: "PSV-2", pipe: "Header", allowed: 200000 }] });
});
