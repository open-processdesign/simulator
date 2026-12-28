import { fireEvent, screen, within } from "@testing-library/react";
import { Suspense } from "react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import type { PlantDimension, PlantItem } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { StreamTable } from "@/results/StreamTable";
import { UnitResultCards } from "@/results/UnitResults";
import type { RunResults } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import flash from "../../../examples/flash-drum.opd.json";
import { merge, paint, TONES } from "./build";
import { drawn } from "./model";
import { mix, paletteAt } from "./palette";
import { openPlant } from "./open";
import { PlantSection } from "./PlantSection";
import { outline } from "./shapes";

const doc = flash as unknown as Flowsheet;
export const dim = (value: number, unit = "m", source: PlantDimension["source"] = "schematic", basis: PlantDimension["basis"] = "typical"): PlantDimension => ({ value, unit, source, basis });
const items: PlantItem[] = [
  { unit: "FEED-1", type: "feed", shape: "terminal", count: 1, dimensions: { diameter: dim(0.3), height: dim(1.2) }, parts: [] },
  { unit: "F-101", type: "flash", shape: "vertical_vessel", count: 1, parts: [],
    dimensions: { diameter: dim(1.4, "m", "calculated", "result"), height: dim(4.2, "m", "entered", "input"), volume: dim(6.465, "m3", "calculated", "geometry") } },
  { unit: "T-1", type: "distillation_column", shape: "column", count: 1, dimensions: { diameter: dim(1.2), height: dim(20), trays: dim(18, "1", "calculated", "result") },
    parts: [{ role: "condenser", shape: "exchanger", count: 3, dimensions: { diameter: dim(0.6), length: dim(3), area: dim(97, "m2", "calculated", "cost_estimate") } }] },
];

it("draws the outline at the dimensions of the table", () => {
  const { faces, tones, edges } = merge(outline(drawn(items)[1]).solids, 64);
  faces.computeBoundingBox();
  const { min, max } = faces.boundingBox!;
  expect(max.y - min.y).toBeCloseTo(4.2, 6);
  expect(max.x - min.x).toBeCloseTo(1.4, 2);
  paint(faces, tones, paletteAt(document.body), "#ff0000");
  expect([...faces.getAttribute("color").array.slice(0, 3)]).toEqual([1, 0, 0]);
  expect(tones.every((k) => TONES[k] === "body")).toBe(true);
  edges.dispose();
});

it("mixes colours", () => expect(mix("#000000", "#ffffff", 0.5)).toBe("#808080"));

it("shows each dimension with its mark, and a message where WebGL is missing (T1541, T1542)", async () => {
  const plant_lines = doc.streams.map((x, k) => ({ stream: x.id, diameter: k ? dim(0.15) : dim(0.08, "m", "entered", "input") }));
  const calculate = vi.fn(async () => ({ ok: true, issues: [], plant_items: items, plant_lines }));
  renderWithApp(<PlantSection doc={doc} results={null} />, doc, () => ({ ...fakeEngine(), calculate }) as unknown as EngineClient);
  const table = within(await screen.findByRole("table", { name: "Dimensions of the equipment" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("WebGL is missing");
  expect(calculate).toHaveBeenCalledWith("plant_dimensions", expect.objectContaining({ results: null }), {});
  const row = (name: RegExp) => within(table.getByRole("rowheader", { name }).closest("tr")!);
  expect(row(/^F-101/).getByText("1.40 m").parentElement).toHaveTextContent("calculated");
  expect(row(/^F-101/).getByText("4.20 m").parentElement).toHaveTextContent("entered");
  expect(row(/^F-101/).getByText("1.40 m").parentElement).toHaveAttribute("title", "From the results of the unit.");
  expect(row(/^FEED-1/).getByText("0.30 m").parentElement).toHaveTextContent("schematic");
  expect(row(/condenser\s*× 3/).getByText("97.0 m²")).toBeInTheDocument();
  expect(row(/^T-1\s*Column/).getByText("18")).toBeInTheDocument();
  const pipes = screen.getByRole("region", { name: "Pipes" });
  expect(pipes).toHaveTextContent("0.08 m entered");
  expect(pipes).toHaveTextContent(`Schematic: ${doc.streams.length - 1} pipes without a given diameter are drawn with 0.15 m.`);
  expect(screen.getByText(/not solved, or has changed/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Dark" }));
  expect(screen.getByRole("button", { name: "Dark" })).toHaveAttribute("aria-pressed", "true");
});

it("moves equipment by buttons, keeps it with the project and puts it back (T1545)", async () => {
  const calculate = vi.fn(async () => ({ ok: true, issues: [], plant_items: items.slice(0, 2) }));
  const Now = () => { const { doc } = useFlowsheet(); return <><PlantSection doc={doc} results={null} /><output>{JSON.stringify(doc.layout?.["F-101"]?.plant ?? null)}</output></>; };
  renderWithApp(<Now />, doc, () => ({ ...fakeEngine(), calculate }) as unknown as EngineClient);
  fireEvent.click(await screen.findByRole("button", { name: "Move equipment" }));
  fireEvent.change(screen.getByRole("combobox", { name: "Equipment" }), { target: { value: "F-101" } });
  const place = () => JSON.parse(screen.getByRole("status", { name: "" }).textContent!);
  expect(place()).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Right" }));
  const first = place();
  fireEvent.click(screen.getByRole("button", { name: "Right" }));
  expect(place()).toEqual({ x: first.x + 0.5, z: first.z });
  fireEvent.click(screen.getByRole("button", { name: "Turn" }));
  expect(place().turn).toBeCloseTo(Math.PI / 2);
  fireEvent.click(screen.getByRole("button", { name: "Put all back" }));
  expect(place()).toBeNull();
  expect(calculate).toHaveBeenCalledTimes(1); // moving needs no engine
});

it("shows the results of what is selected, with the numbers of the tables (T1547)", async () => {
  const calculate = vi.fn(async () => ({ ok: true, issues: [], plant_items: items.slice(0, 2), plant_lines: [{ stream: doc.streams[0].id, diameter: dim(0.15) }] }));
  const id = doc.streams[0].id, results = { engine: "reference", engine_version: "1", converged: true, units: { "F-101": { duty: { value: 123456, unit: "W" } } },
    streams: { [id]: { temperature: { value: 365.4, unit: "K" }, pressure: { value: 101325, unit: "Pa" }, molar_flow: { value: 27.8, unit: "mol/s" } } } } as unknown as RunResults;
  const Both = () => { const { setSelection } = useSelection(); return <><button type="button" onClick={() => setSelection({ kind: "stream", id })}>pick</button>
    <PlantSection doc={doc} results={results} /><div data-testid="cards"><UnitResultCards results={results} doc={doc} /></div><div data-testid="streams"><StreamTable results={results} doc={doc} /></div></>; };
  renderWithApp(<Both />, doc, () => ({ ...fakeEngine(), calculate }) as unknown as EngineClient);
  const table = within(await screen.findByRole("table", { name: "Dimensions of the equipment" }));
  fireEvent.click(table.getByRole("button", { name: /^F-101/ }));
  const panel = () => within(screen.getByRole("region", { name: "Selected in the plant" }));
  const value = [...within(screen.getByTestId("cards")).getByText("Duty").parentElement!.children].map((x) => x.textContent);
  expect([...panel().getByText("Duty").parentElement!.children].map((x) => x.textContent)).toEqual(value);
  expect(panel().getByText("From the results of the unit.", { exact: false })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "pick" }));
  const cells = (within_: ReturnType<typeof within>) => within_.getByRole("rowheader", { name: /^Temperature/ }).closest("tr")!.textContent;
  expect(cells(panel())).toBe(cells(within(screen.getByTestId("streams"))));
  expect(panel().getByText("0.15 m")).toBeInTheDocument();
  fireEvent.click(panel().getByRole("button", { name: "Clear the selection" }));
  expect(screen.queryByRole("region", { name: "Selected in the plant" })).toBeNull();
});

it("says so when the file of the 3D plant is not there, and the page goes on (T1548)", async () => {
  const Plant = openPlant(() => Promise.reject(new TypeError("Failed to fetch dynamically imported module")));
  renderWithApp(<><p>beside</p><Suspense fallback="…"><Plant doc={doc} results={null} /></Suspense></>, doc);
  expect(await screen.findByRole("alert")).toHaveTextContent("The 3D plant could not be loaded");
  expect(screen.getByText("beside")).toBeInTheDocument();
});
