import { describe, expect, it } from "vitest";
import { EXAMPLES } from "@/examples";
import { addInstrument, addValve, EMPTY_PID } from "@/pid/model";
import { flowsheetSvg } from "./figure";
import { flatten, matrixOf, outside, svgToDxf } from "./dxf";

const wrap = (body: string) => `<svg xmlns="http://www.w3.org/2000/svg">${body}</svg>`;
const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;

describe("drawing files (T280)", () => {
  it("flattens straight and relative path commands exactly", () => {
    expect(flatten("M0 0 H10 V5 l-4 2 z m1,1 h2")).toEqual([
      { points: [[0, 0], [10, 0], [10, 5], [6, 7]], closed: true },
      { points: [[1, 1], [3, 1]], closed: false },
    ]);
    expect(flatten("M0 0 10 0 10 10")[0].points).toEqual([[0, 0], [10, 0], [10, 10]]);
  });

  it("keeps arcs on their circle and curves on their ends", () => {
    const [half] = flatten("M-5 0 A5 5 0 0 1 5 0");
    for (const [x, y] of half.points) expect(Math.hypot(x, y)).toBeCloseTo(5, 9);
    expect(half.points.some(([, y]) => y < -4.9)).toBe(true); // sweep 1 goes over the top on a screen
    expect(flatten("M-5 0a5 5 0 1010 0")[0].points.some(([, y]) => y > 4.9)).toBe(true); // flags without spaces
    const curve = flatten("M0 0 Q5 10 10 0 T20 0")[0].points;
    expect(curve[12]).toEqual([10, 0]);
    expect(curve[18][1]).toBeCloseTo(-5, 9); // T mirrors the control point
  });

  it("applies transforms in order", () => {
    const [a, b, c, d, e, f] = matrixOf("translate(10 20) rotate(90)");
    expect([a * 1 + c * 0 + e, b * 1 + d * 0 + f]).toEqual([expect.closeTo(10, 9), expect.closeTo(21, 9)]);
    expect(() => matrixOf("skewX(3)")).toThrow();
  });

  it("writes stroked outlines and texts, turned upright", () => {
    const dxf = svgToDxf(wrap(`<g data-layer="EQUIPMENT" stroke="#000"><rect x="1" y="2" width="3" height="4"/><path d="M0 0H9" stroke="none"/></g><text x="5" y="6" text-anchor="middle">Isı</text>`));
    expect(dxf.match(/\r\nPOLYLINE\r\n/g)).toHaveLength(1);
    expect(dxf).toContain("VERTEX\r\n8\r\nEQUIPMENT\r\n10\r\n1\r\n20\r\n-2\r\n");
    expect(dxf).toContain("Is\\U+0131\r\n72\r\n1\r\n11\r\n5\r\n21\r\n-6");
    expect(dxf.endsWith("0\r\nEOF\r\n")).toBe(true);
  });

  it("hides the part of a line behind a tag, not a line along its edge", () => {
    const box: [number, number][] = [[4, -1], [6, -1], [6, 1], [4, 1]];
    expect(outside({ points: [[0, 0], [10, 0]], closed: false }, box).map((l) => l.points)).toEqual([[[0, 0], [4, 0]], [[6, 0], [10, 0]]]);
    const edge = { points: [[0, 1], [10, 1]] as [number, number][], closed: false };
    expect(outside(edge, box)).toEqual([edge]);
  });

  it("holds the instruments of the P&ID only when asked", () => {
    const drum = flash.units.find((u) => u.type === "flash")!.id;
    const pipe = flash.streams.find((s) => s.from.unit === drum)!.id;
    const loop = addInstrument(EMPTY_PID, { kind: "unit", id: drum }, "P", "IC");
    const doc = { ...flash, pid: addValve(loop.pid, pipe, "control", loop.id).pid };
    expect(flowsheetSvg(doc).svg).not.toContain("PV-101");
    const { svg } = flowsheetSvg(doc, undefined, undefined, { value: String });
    expect(svg).toContain("PIC");
    expect(svg).toContain(">PV-101<");
    expect(svg).not.toContain("var(--");
    expect(svgToDxf(svg)).toContain("DASHED\r\n66");
  });

  it("converts every example", () => {
    for (const { doc } of EXAMPLES) expect(svgToDxf(flowsheetSvg(doc).svg)).not.toContain("NaN");
  });
});
