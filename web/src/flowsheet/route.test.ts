import { Position } from "@xyflow/react";
import { expect, it } from "vitest";
import { EXAMPLES } from "@/examples";
import { corners } from "@/pid/model";
import { pipesOf } from "@/pid/pipes";
import { defaultPosition } from "@/state/flowsheet";
import { blocked, boxesOfUnits, pathOf, routePipe, type Box, type End } from "./route";

const a: End = { x: 0, y: 0, position: Position.Right }, b: End = { x: 300, y: 0, position: Position.Left };
const square = (points: { x: number; y: number }[]) => points.slice(1).every((p, k) => p.x === points[k].x || p.y === points[k].y);

it("keeps the usual elbow when nothing is in the way", () => {
  expect(routePipe(a, { ...b, y: 80 }, []).points).toEqual([{ x: 0, y: 0 }, { x: 150, y: 0 }, { x: 150, y: 80 }, { x: 300, y: 80 }]);
});

it("goes around a unit on the straight line, by the shorter side (T274)", () => {
  const box: Box = { left: 120, right: 184, top: -20, bottom: 80 };
  const { points, label } = routePipe(a, b, [box]);
  expect(blocked(points, [box])).toBe(false);
  expect(square(points)).toBe(true);
  expect(points[0]).toEqual({ x: 0, y: 0 });
  expect(points[points.length - 1]).toEqual({ x: 300, y: 0 });
  expect(Math.min(...points.map((p) => p.y))).toBe(-34);
  expect(label.y).toBe(-34);
});

it("takes a recycle around the units it comes from and goes to", () => {
  const boxes: Box[] = [{ left: 0, right: 64, top: 0, bottom: 64 }, { left: 240, right: 304, top: 0, bottom: 64 }];
  const { points } = routePipe({ x: 304, y: 32, position: Position.Right }, { x: 0, y: 32, position: Position.Left }, boxes);
  expect(blocked(points, boxes)).toBe(false);
  expect(points[1].x).toBeGreaterThan(304);
  expect(points[points.length - 2].x).toBeLessThan(0);
});

it("crosses a name rather than equipment when there is no free way", () => {
  const unit: Box = { left: 120, right: 184, top: -20, bottom: 80 };
  const names: Box = { left: 40, right: 100, top: -900, bottom: 900, text: true };
  const { points } = routePipe(a, b, [unit, { ...names, left: 5 }]);
  expect(blocked(points, [unit])).toBe(false);
});

it("falls back to the elbow when a port is walled in", () => {
  const { points } = routePipe(a, b, [{ left: 5, right: 200, top: -500, bottom: 500 }]);
  expect(points).toEqual([{ x: 0, y: 0 }, { x: 300, y: 0 }]);
});

it("rounds the corners without moving the ends", () => {
  const points = [{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 10, y: 10 }];
  expect(pathOf(points, 3)).toBe("M0 0L7 0Q10 0 10 3L10 10");
  expect(corners(pathOf(points))).toEqual(points);
});

it.each(EXAMPLES.map((e) => [e.file, e.doc] as const))("draws no pipe of %s through equipment, and only crosses names it cannot avoid", (_, doc) => {
  const place = (id: string) => doc.layout?.[id] ?? defaultPosition(doc.units.findIndex((u) => u.id === id));
  const boxes = boxesOfUnits(doc.units, place, (id) => doc.layout?.[id]?.symbol);
  const crossing = (kept: Box[]) => pipesOf(doc, place).filter((p) => blocked(p.points, kept)).map((p) => p.id);
  expect(crossing(boxes.filter((o) => !o.text))).toEqual([]);
  expect(crossing(boxes).length).toBeLessThanOrEqual(1);
});
