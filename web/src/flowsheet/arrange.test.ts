import { expect, it } from "vitest";
import { emptyFlowsheet } from "@/opd/types";
import { arrange, besideOthers } from "./arrange";
import { clampPanel } from "@/state/workspace";

it("places sources, branches, recycle loops and disconnected units once each", () => {
  const doc = emptyFlowsheet("Layout");
  doc.units = ["A","B","C","D","E","F"].map(id => ({ id, type: "mixer" }));
  doc.streams = ["AB","AC","BC","CB","DE","ED"].map(([a,b]) => ({
    id: a + b, from: { unit: a, port: "out" }, to: { unit: b, port: "in" },
  }));
  const points = arrange(doc);
  expect(points).toHaveLength(6);
  expect(new Set(points.map(p => p.x + "," + p.y)).size).toBe(6);
  expect(points.find(p => p.id === "A")!.x).toBeLessThan(points.find(p => p.id === "B")!.x);
  expect(arrange(doc)).toEqual(points);
});

it("bounds both panel widths and rejects invalid preferences", () => {
  expect(clampPanel(-1, "left")).toBe(224);
  expect(clampPanel(1200, "right")).toBe(480);
  expect(clampPanel(NaN, "right")).toBe(336);
});

it("puts units added one after the other beside each other", () => {
  const placed: { x: number; y: number }[] = [];
  for (let n = 0; n < 20; n++) placed.push(besideOthers({ x: 200, y: 150 }, placed));
  expect(placed[0]).toEqual({ x: 200, y: 150 });
  expect(placed[1].x).toBeGreaterThan(290); // a symbol is 96 wide
  placed.forEach((a, i) => placed.slice(i + 1).forEach((b) => expect(Math.abs(a.x - b.x) >= 128 || Math.abs(a.y - b.y) >= 112).toBe(true)));
});
