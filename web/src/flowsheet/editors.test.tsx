import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { massFractions, meanMolarMass, moleFractions } from "@/opd/mass";
import type { Flowsheet } from "@/opd/types";
import { ComponentsPage } from "@/pages/ComponentsPage";
import { ThermoPage } from "@/pages/ThermoPage";
import { StreamRowChoice } from "@/results/StreamRowChoice";
import { StreamTable } from "@/results/StreamTable";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { SidePanel } from "./SidePanel";

const example = (file: string) => structuredClone(EXAMPLES.find((e) => e.file === file)!.doc);
let now: Flowsheet;
function Spy() { now = useFlowsheet().doc; return null; }
const type = (label: string | RegExp, value: string, at = 0) => {
  const input = screen.getAllByLabelText(label)[at];
  fireEvent.change(input, { target: { value } });
  fireEvent.blur(input);
};
const panel = (doc: Flowsheet, id: string) =>
  renderWithApp(<><SidePanel selection={{ kind: "unit", id }} issues={null} onDeleted={() => {}} /><Spy /></>, doc);

beforeEach(() => setWorkspace(DEFAULT_WORKSPACE));

describe("feeds in mass (T140B)", () => {
  const doc = example("flash-drum.opd.json");
  const feed = doc.streams.find((s) => doc.units.find((u) => u.id === s.from.unit)!.type === "feed")!;
  const [a, b] = doc.components;

  it("converts there and back and keeps an unfinished sum", () => {
    const x = { [a.id]: 0.5, [b.id]: 0.3 };
    const w = massFractions(x, doc.components);
    expect(w[a.id] + w[b.id]).toBeCloseTo(0.8, 12);
    expect(w[a.id] / w[b.id]).toBeCloseTo((0.5 * 78.11) / (0.3 * 92.14), 3);
    expect(moleFractions(w, doc.components)[a.id]).toBeCloseTo(0.5, 12);
  });

  it("holds the mass flow while the mass fractions are typed", () => {
    panel(doc, feed.from.unit);
    const mass = () => {
      const st = now.streams.find((s) => s.id === feed.id)!.state!;
      return st.molar_flow!.value * meanMolarMass(st.mole_fractions!, doc.components)!;
    };
    fireEvent.change(screen.getByRole("combobox", { name: "Basis" }), { target: { value: "mass" } });
    const before = mass();
    type(a.name, "0.9");
    type(b.name, "0.1");
    const st = now.streams.find((s) => s.id === feed.id)!.state!;
    expect(massFractions(st.mole_fractions!, doc.components)[a.id]).toBeCloseTo(0.9, 9);
    expect(mass()).toBeCloseTo(before, 9);
  });
});

describe("component splitter and yield reactor (T145B)", () => {
  it.each([["component_splitter", "recoveries"], ["yield_reactor", "yields"]])("%s takes one number per component", (kind, option) => {
    const doc = example("flash-drum.opd.json");
    doc.units.push({ id: "U", type: kind });
    panel(doc, "U");
    const name = doc.components[0].name;
    type(name, "0.95");
    expect(now.units.find((u) => u.id === "U")!.options![option]).toEqual({ [doc.components[0].id]: 0.95 });
    type(name, "");
    expect(now.units.find((u) => u.id === "U")!.options![option]).toEqual({});
  });
});

describe("rate-law terms (T148B)", () => {
  it("writes the engine's fields and asks for the catalyst mass", () => {
    const doc = example("ethane-cracking-pfr.opd.json");
    const id = doc.units.find((u) => u.type === "pfr")!.id;
    panel(doc, id);
    const law = () => (now.units.find((u) => u.id === id)!.options!.reactions as Record<string, unknown>[])[0];
    const pick = (label: string, value: string) => fireEvent.change(screen.getAllByLabelText(label)[0], { target: { value } });
    pick("Rate in terms of", "partial_pressure");
    pick("Reverse reaction", "formation");
    expect(law()).toMatchObject({ basis: "partial_pressure", equilibrium: {} });
    pick("Reverse reaction", "reverse");
    expect(law().equilibrium).toBeUndefined();
    expect(law().reverse).toEqual({ k0: 0, Ea: 0, orders: {} });
    fireEvent.click(screen.getAllByLabelText("Adsorption (Langmuir–Hinshelwood)")[0]);
    type("K₀ (SI)", "0.002");
    expect(law().adsorption).toEqual({ terms: [{ K0: 0.002, dH: 0, orders: {} }], exponent: 1 });
    expect(screen.queryByLabelText("Catalyst mass")).toBeNull();
    pick("Rate per", "catalyst_mass");
    type("Catalyst mass", "40");
    expect(now.units.find((u) => u.id === id)!.specs!.catalyst_mass).toEqual({ value: 40, unit: "kg" });
  });
});

describe("dissolved gases (T147B)", () => {
  it("chooses the gases; one edited constant keeps the others", async () => {
    const doc = example("flash-drum.opd.json");
    const [gas, solvent] = doc.components;
    doc.thermo = { package: "NRTL" };
    const binaryParameters = vi.fn(async (d: unknown) => ((d as Flowsheet).thermo.henry_components ?? []).flatMap((i) =>
      (["henry_a", "henry_b", "henry_c", "henry_d"] as const).map((name, k) => ({ i, j: solvent.id, name, value: k === 0 ? 1234.5 : k + 1, source: "database" as const }))));
    renderWithApp(<><ThermoPage /><Spy /></>, doc, (): EngineClient => ({ ...fakeEngine(), binaryParameters }));
    const section = screen.getByRole("region", { name: "Dissolved gases (Henry's law)" });
    fireEvent.click(within(section).getByLabelText(gas.name));
    expect(now.thermo.henry_components).toEqual([gas.id]);
    expect(await within(section).findByDisplayValue("1234.5000")).toBeValid(); // thousands separators could not be read back
    const b = await within(section).findByLabelText(new RegExp("b \\[K\\]"));
    fireEvent.change(b, { target: { value: "-500" } });
    fireEvent.blur(b);
    expect(now.thermo.binary_parameters!.map((p) => [p.name, p.value, p.source])).toEqual([
      ["henry_a", 1234.5, "user"], ["henry_b", -500, "user"], ["henry_c", 3, "user"], ["henry_d", 4, "user"]]);
  });
});

describe("own components (T149B)", () => {
  it("shows the engine's values with their source, then adds and edits the component", async () => {
    const componentProperties = vi.fn(async () => [{ id: "own", code: null, properties: [{ name: "boiling_point", value: 322.11, unit: "K", source: "joback" as const }] }]);
    renderWithApp(<><ComponentsPage /><Spy /></>, example("flash-drum.opd.json"), (): EngineClient => ({ ...fakeEngine(), componentProperties }));
    fireEvent.click(screen.getByRole("button", { name: "Add your own component" }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "My ketone" } });
    const add = (g: string) => fireEvent.change(screen.getByLabelText("Joback groups"), { target: { value: g } });
    add("-CH3"); add("-CH3"); add(">C=O (nonring)");
    expect(await screen.findByText("Joback estimate")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Add component" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Add component" }));
    const own = now.components.at(-1)!;
    expect(own).toMatchObject({ name: "My ketone", user: { joback_groups: { "-CH3": 2, ">C=O (nonring)": 1 } } });
    fireEvent.click(screen.getByRole("button", { name: "Edit My ketone" }));
    type("Acentric factor", "0.3");
    await waitFor(() => expect(screen.getByRole("button", { name: "Save changes" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    expect(now.components.at(-1)).toMatchObject({ id: own.id, user: { acentric_factor: 0.3 } });
    expect(now.components).toHaveLength(3);
  });
});

describe("rows of the stream table (T140B)", () => {
  it("hides a row in Results and leaves the strip under the canvas alone", () => {
    const doc = example("flash-drum.opd.json");
    const q = (value: number, unit: string) => ({ value, unit });
    const results = { engine: "x", engine_version: "x", converged: true, units: {},
      streams: { [doc.streams[0].id]: { temperature: q(300, "K"), pressure: q(1e5, "Pa"), molar_flow: q(1, "mol/s"), mass_flow: q(1, "kg/s") } } } as unknown as RunResults;
    renderWithApp(<><StreamRowChoice results={results} doc={doc} /><StreamTable results={results} doc={doc} /><StreamTable results={results} doc={doc} compact /></>, doc);
    fireEvent.click(screen.getByRole("checkbox", { name: "Pressure" }));
    expect(screen.getAllByRole("rowheader", { name: "Pressure" })).toHaveLength(1);
    fireEvent.click(screen.getByRole("checkbox", { name: "Mass flow" }));
    expect(screen.queryByRole("rowheader", { name: "Mass flow" })).toBeNull();
  });
});

describe("air cooler and solids (T210, T159B2)", () => {
  it("sets the air side in SI and clears it again", () => {
    const doc = example("flash-drum.opd.json");
    doc.units.push({ id: "AC-1", type: "air_cooler", specs: { temperature: { value: 330, unit: "K" } } });
    setWorkspace(DEFAULT_WORKSPACE);
    panel(doc, "AC-1");
    type("Air temperature", "303.15");
    type("Tube rows", "6");
    const specs = () => now.units.find((u) => u.id === "AC-1")!.specs!;
    expect(specs().air_temperature).toEqual({ value: 303.15, unit: "K" });
    expect(specs().rows).toEqual({ value: 6, unit: "1" });
    type("Tube rows", "");
    expect(specs().rows).toBeUndefined();
    expect(screen.getByText(/air at 35 °C/)).toBeInTheDocument();
  });

  it("adds a solid to a feed, keeps its size distribution and removes it", () => {
    const doc = example("flash-drum.opd.json");
    const feed = doc.streams.find((s) => doc.units.find((u) => u.id === s.from.unit)!.type === "feed")!;
    const psd = [{ size: 1e-5, passing: 0.5 }, { size: 1e-4, passing: 1 }];
    feed.state!.solids = { sand: { mass_flow: 1, psd } };
    panel(doc, feed.from.unit);
    const solids = () => now.streams.find((s) => s.id === feed.id)!.state!.solids;
    type("Density", "2650");
    expect(solids()).toEqual({ sand: { mass_flow: 1, density: 2650, psd } });
    const name = screen.getByLabelText("Name of the solid");
    fireEvent.change(name, { target: { value: "kum çakıl" } });
    expect(screen.getByRole("button", { name: "Add" })).toBeDisabled();
    fireEvent.change(name, { target: { value: "calcite" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    type("Mass flow", "0.3", 1);
    expect(solids()!.calcite).toEqual({ mass_flow: 0.3 });
    fireEvent.click(screen.getByRole("button", { name: "Remove sand" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove calcite" }));
    expect(now.streams.find((s) => s.id === feed.id)!.state).not.toHaveProperty("solids");
  });

  it("shows the solids in the stream table, zero where there are none", () => {
    const doc = example("flash-drum.opd.json");
    const [a, b] = doc.streams;
    const results: RunResults = { engine: "x", engine_version: "x", converged: true, units: {},
      streams: { [a.id]: { solids: { calcite: { mass_flow: 0.3 } } }, [b.id]: {} } };
    renderWithApp(<StreamTable results={results} doc={doc} />, doc);
    expect(within(screen.getByRole("row", { name: /Solid calcite/ })).getAllByRole("cell").map((c) => c.textContent)).toEqual(expect.arrayContaining(["0.3000", "0.0000"]));
  });
});
