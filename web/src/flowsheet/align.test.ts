import { expect, it } from "vitest";
import { alignBoxes, distributeBoxes, snapTo, type Alignment, type Box } from "./align";

it("aligns boxes of different sizes to the selection bounds and returns only movers", () => {
  const boxes: Box[] = [
    { id: "a", x: 10, y: 20, width: 40, height: 40 },
    { id: "b", x: 60, y: 50, width: 80, height: 100 },
  ];
  expect(alignBoxes(boxes, "left")).toEqual([{ id: "b", x: 10, y: 50 }]);
  expect(alignBoxes(boxes, "center")).toEqual([
    { id: "a", x: 55, y: 20 },
    { id: "b", x: 35, y: 50 },
  ]);
  expect(alignBoxes(boxes, "right")).toEqual([{ id: "a", x: 100, y: 20 }]);
  expect(alignBoxes(boxes, "top")).toEqual([{ id: "b", x: 60, y: 20 }]);
  expect(alignBoxes(boxes, "middle")).toEqual([
    { id: "a", x: 10, y: 65 },
    { id: "b", x: 60, y: 35 },
  ]);
  expect(alignBoxes(boxes, "bottom")).toEqual([{ id: "a", x: 10, y: 110 }]);
  expect(alignBoxes([boxes[1], boxes[0]], "center")).toEqual(alignBoxes(boxes, "center"));
});

it("handles negative coordinates, equal positions and small selections when aligning", () => {
  const negative: Box[] = [
    { id: "a", x: -100, y: -60, width: 40, height: 40 },
    { id: "b", x: -20, y: 20, width: 60, height: 80 },
  ];
  expect(alignBoxes(negative, "left")).toEqual([{ id: "b", x: -100, y: 20 }]);
  expect(alignBoxes(negative, "center")).toEqual([
    { id: "a", x: -50, y: -60 },
    { id: "b", x: -60, y: 20 },
  ]);
  expect(alignBoxes(negative, "right")).toEqual([{ id: "a", x: 0, y: -60 }]);
  expect(alignBoxes(negative, "middle")).toEqual([
    { id: "a", x: -100, y: 0 },
    { id: "b", x: -20, y: -20 },
  ]);

  const same: Box[] = [
    { id: "a", x: 10, y: 20, width: 40, height: 40 },
    { id: "b", x: 10, y: 20, width: 40, height: 40 },
  ];
  for (const how of ["left", "center", "right", "top", "middle", "bottom"] as Alignment[]) {
    expect(alignBoxes(same, how)).toEqual([]);
  }
  expect(alignBoxes([], "left")).toEqual([]);
  expect(alignBoxes([same[0]], "left")).toEqual([]);
});

it("distributes boxes with equal free gaps regardless of input order", () => {
  const a: Box = { id: "a", x: 0, y: 0, width: 20, height: 20 };
  const b: Box = { id: "b", x: 10, y: 5, width: 20, height: 20 };
  const c: Box = { id: "c", x: 20, y: 10, width: 40, height: 20 };
  const d: Box = { id: "d", x: 140, y: 15, width: 20, height: 20 };
  const expected = [
    { id: "b", x: 40, y: 5 },
    { id: "c", x: 80, y: 10 },
  ];
  expect(distributeBoxes([a, b, c, d], "horizontal")).toEqual(expected);
  expect(distributeBoxes([d, b, a, c], "horizontal")).toEqual(expected);
  expect(distributeBoxes([a, { ...b, x: 40 }, { ...c, x: 80 }, d], "horizontal")).toEqual([]);

  const vertical: Box[] = [
    { id: "a", x: 5, y: -100, width: 20, height: 20 },
    { id: "b", x: 15, y: -90, width: 20, height: 40 },
    { id: "c", x: 25, y: 0, width: 20, height: 20 },
  ];
  expect(distributeBoxes(vertical, "vertical")).toEqual([{ id: "b", x: 15, y: -60 }]);
  expect(distributeBoxes([], "horizontal")).toEqual([]);
  expect(distributeBoxes(vertical.slice(0, 2), "vertical")).toEqual([]);
});

it("distributes overlapping boxes and tied positions by equal centre distance", () => {
  const overlap: Box[] = [
    { id: "a", x: 0, y: 0, width: 40, height: 20 },
    { id: "b", x: 10, y: 5, width: 80, height: 20 },
    { id: "c", x: 80, y: 10, width: 40, height: 20 },
  ];
  expect(distributeBoxes(overlap, "horizontal")).toEqual([{ id: "b", x: 20, y: 5 }]);

  const verticalOverlap: Box[] = [
    { id: "a", x: 0, y: 0, width: 20, height: 60 },
    { id: "b", x: 0, y: 5, width: 20, height: 60 },
    { id: "c", x: 0, y: 10, width: 20, height: 60 },
    { id: "d", x: 0, y: 90, width: 20, height: 60 },
  ];
  expect(distributeBoxes(verticalOverlap, "vertical")).toEqual([
    { id: "b", x: 0, y: 30 },
    { id: "c", x: 0, y: 60 },
  ]);

  const same: Box[] = [
    { id: "c", x: 50, y: 0, width: 40, height: 20 },
    { id: "a", x: 50, y: 0, width: 40, height: 20 },
    { id: "b", x: 50, y: 0, width: 40, height: 20 },
  ];
  expect(distributeBoxes(same, "horizontal")).toEqual([]);

  const tiedSizes: Box[] = [
    { id: "c", x: 0, y: 0, width: 100, height: 20 },
    { id: "b", x: 0, y: 0, width: 40, height: 20 },
    { id: "a", x: 0, y: 0, width: 20, height: 20 },
  ];
  expect(distributeBoxes(tiedSizes, "horizontal")).toEqual([{ id: "b", x: 10, y: 0 }]);
  expect(distributeBoxes([tiedSizes[1], tiedSizes[2], tiedSizes[0]], "horizontal")).toEqual([{ id: "b", x: 10, y: 0 }]);
});

it("snaps moves to a grid deterministically without reversing order", () => {
  const moves = [
    { id: "b", x: 25, y: -25 },
    { id: "a", x: -1, y: 9 },
  ];
  expect(snapTo(moves, 16)).toEqual([
    { id: "a", x: 0, y: 16 },
    { id: "b", x: 32, y: -32 },
  ]);
  expect(snapTo([moves[1], moves[0]], 16)).toEqual(snapTo(moves, 16));
  expect(snapTo([
    { id: "a", x: 1, y: 0 },
    { id: "b", x: 7, y: 0 },
    { id: "c", x: 15, y: 0 },
  ], 16)).toEqual([
    { id: "a", x: 0, y: 0 },
    { id: "b", x: 0, y: 0 },
    { id: "c", x: 16, y: 0 },
  ]);
  expect(snapTo(moves, 0)).toEqual([]);
  expect(snapTo(moves, -8)).toEqual([]);
});

it("returns nothing for NaN or infinite inputs", () => {
  const good: Box[] = [
    { id: "a", x: 0, y: 0, width: 20, height: 20 },
    { id: "b", x: 40, y: 0, width: 20, height: 20 },
    { id: "c", x: 80, y: 0, width: 20, height: 20 },
  ];
  for (const bad of [NaN, Infinity, -Infinity]) {
    const withBad = [good[0], { ...good[1], x: bad }, good[2]];
    expect(alignBoxes(withBad, "left")).toEqual([]);
    expect(distributeBoxes(withBad, "horizontal")).toEqual([]);
    expect(alignBoxes([good[0], { ...good[1], width: bad }], "right")).toEqual([]);
    expect(snapTo([{ id: "a", x: bad, y: 0 }], 16)).toEqual([]);
    expect(snapTo([{ id: "a", x: 10, y: 0 }], bad)).toEqual([]);
  }
});
