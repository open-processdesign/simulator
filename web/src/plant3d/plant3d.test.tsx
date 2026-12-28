import { fireEvent, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import type { PlantDimension, PlantItem } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import flash from "../../../examples/flash-drum.opd.json";
import { arrange } from "./arrange";
import { merge, paint, TONES } from "./build";
import { drawn } from "./model";
import { mix, paletteAt } from "./palette";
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

it("places every item once, without an overlap", () => {
  const placed = arrange(drawn(items));
  expect(placed.map((p) => p.item.id)).toEqual(["FEED-1", "F-101", "T-1", "T-1/condenser"]);
  for (const a of placed) for (const b of placed) if (a !== b)
    expect(Math.abs(a.at[0] - b.at[0]) >= (a.shape.footprint[0] + b.shape.footprint[0]) / 2 || Math.abs(a.at[1] - b.at[1]) >= (a.shape.footprint[1] + b.shape.footprint[1]) / 2).toBe(true);
});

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
  const calculate = vi.fn(async () => ({ ok: true, issues: [], plant_items: items }));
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
  expect(screen.getByText(/not solved, or has changed/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Dark" }));
  expect(screen.getByRole("button", { name: "Dark" })).toHaveAttribute("aria-pressed", "true");
});
