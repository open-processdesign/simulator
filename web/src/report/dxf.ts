/**
 * Drawing file for CAD programs (T280): the lines and texts of the SVG figure as DXF R12, the oldest
 * version that every program reads. Fills are left out; curves become short straight pieces.
 */
import { PAPER } from "./figure";

type P = [number, number];
/** x' = a x + c y + e, y' = b x + d y + f */
type Matrix = [number, number, number, number, number, number];
export interface Polyline { points: P[]; closed: boolean }

const times = (m: Matrix, n: Matrix): Matrix => [
  m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
  m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
];
const apply = (m: Matrix, [x, y]: P): P => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];

/** The SVG `transform` attribute; a kind that is not known is an error, not a wrong drawing. */
export function matrixOf(transform: string | null): Matrix {
  let m: Matrix = [1, 0, 0, 1, 0, 0];
  for (const [, kind, args] of (transform ?? "").matchAll(/(\w+)\s*\(([^)]*)\)/g)) {
    const v = args.trim().split(/[\s,]+/).map(Number);
    if (kind === "translate") m = times(m, [1, 0, 0, 1, v[0], v[1] ?? 0]);
    else if (kind === "scale") m = times(m, [v[0], 0, 0, v[1] ?? v[0], 0, 0]);
    else if (kind === "matrix") m = times(m, v as Matrix);
    else if (kind === "rotate") {
      const [c, s] = [Math.cos((v[0] * Math.PI) / 180), Math.sin((v[0] * Math.PI) / 180)];
      const [x, y] = [v[1] ?? 0, v[2] ?? 0];
      m = times(times(times(m, [1, 0, 0, 1, x, y]), [c, s, -s, c, 0, 0]), [1, 0, 0, 1, -x, -y]);
    } else throw new Error(`transform ${kind}`);
  }
  return m;
}

const STEPS = 12;

/** Points of an elliptical arc after its start (SVG 2, appendix B.2.4). */
function arc([x1, y1]: P, rx: number, ry: number, tilt: number, large: number, sweep: number, [x2, y2]: P): P[] {
  if (!rx || !ry || (x1 === x2 && y1 === y2)) return [[x2, y2]];
  const phi = (tilt * Math.PI) / 180;
  const [cos, sin] = [Math.cos(phi), Math.sin(phi)];
  const [dx, dy] = [(x1 - x2) / 2, (y1 - y2) / 2];
  const [u, v] = [cos * dx + sin * dy, -sin * dx + cos * dy];
  const grow = Math.max(1, Math.sqrt((u / rx) ** 2 + (v / ry) ** 2));
  const [a, b] = [Math.abs(rx) * grow, Math.abs(ry) * grow];
  const under = Math.max(0, (a * a * b * b - a * a * v * v - b * b * u * u) / (a * a * v * v + b * b * u * u));
  const k = (large === sweep ? -1 : 1) * Math.sqrt(under);
  const [cu, cv] = [(k * a * v) / b, (-k * b * u) / a];
  const start = Math.atan2((v - cv) / b, (u - cu) / a);
  let turn = Math.atan2((-v - cv) / b, (-u - cu) / a) - start;
  if (sweep && turn < 0) turn += 2 * Math.PI;
  if (!sweep && turn > 0) turn -= 2 * Math.PI;
  const [cx, cy] = [cos * cu - sin * cv + (x1 + x2) / 2, sin * cu + cos * cv + (y1 + y2) / 2];
  const n = Math.max(2, Math.ceil((Math.abs(turn) / (2 * Math.PI)) * 4 * STEPS));
  return Array.from({ length: n }, (_, i): P => {
    if (i === n - 1) return [x2, y2];
    const t = start + (turn * (i + 1)) / n;
    return [cx + cos * a * Math.cos(t) - sin * b * Math.sin(t), cy + sin * a * Math.cos(t) + cos * b * Math.sin(t)];
  });
}

const COUNT: Record<string, number> = { M: 2, L: 2, H: 1, V: 1, Q: 4, T: 2, C: 6, S: 4, A: 7, Z: 0 };

/** Straight pieces of an SVG path. */
export function flatten(d: string): Polyline[] {
  const out: Polyline[] = [];
  let at: P = [0, 0];
  let first: P = [0, 0];
  let control: P | null = null; // the last control point, for the short forms S and T
  let before = "";
  const add = (points: P[]) => {
    if (!out.length || out[out.length - 1].closed) out.push({ points: [at], closed: false });
    out[out.length - 1].points.push(...points);
    at = points[points.length - 1];
  };
  for (const [, letter, rest] of d.matchAll(/([a-zA-Z])([^a-zA-Z]*(?:e-?\d+[^a-zA-Z]*)*)/g)) {
    let op = letter.toUpperCase();
    if (!(op in COUNT)) throw new Error(`path ${letter}`);
    const relative = letter !== op;
    // The two flags of an arc may be written without a space after them.
    const text = op === "A" ? rest.replace(/((?:[-\d.e]+[\s,]+){3})([01])[\s,]*([01])[\s,]*/g, "$1$2 $3 ") : rest;
    const v = (text.match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi) ?? []).map(Number);
    if (op === "Z") {
      if (out.length) out[out.length - 1].closed = true;
      at = first; control = null; before = op;
      continue;
    }
    for (let i = 0; i + COUNT[op] <= v.length; i += COUNT[op]) {
      const p = (k: number): P => (relative ? [at[0] + v[i + k], at[1] + v[i + k + 1]] : [v[i + k], v[i + k + 1]]);
      let next: P | null = null;
      if (op === "M") { at = first = p(0); out.push({ points: [at], closed: false }); op = "L"; i += 2 - COUNT.L; before = "M"; continue; }
      if (op === "L") add([p(0)]);
      else if (op === "H") add([[relative ? at[0] + v[i] : v[i], at[1]]]);
      else if (op === "V") add([[at[0], relative ? at[1] + v[i] : v[i]]]);
      else if (op === "A") add(arc(at, v[i], v[i + 1], v[i + 2], v[i + 3], v[i + 4], p(5)));
      else {
        const smooth: P = control && ("QT".includes(op) ? "QT" : "CS").includes(before) ? [2 * at[0] - control[0], 2 * at[1] - control[1]] : at;
        const bezier: P[] = op === "Q" ? [at, p(0), p(2)] : op === "T" ? [at, smooth, p(0)] : op === "C" ? [at, p(0), p(2), p(4)] : [at, smooth, p(0), p(2)];
        next = bezier[bezier.length - 2];
        add(Array.from({ length: STEPS }, (_, k) => {
          let points = bezier;
          const s = (k + 1) / STEPS;
          while (points.length > 1) points = points.slice(1).map((q, j): P => [points[j][0] * (1 - s) + q[0] * s, points[j][1] * (1 - s) + q[1] * s]);
          return points[0];
        }));
      }
      control = next;
      before = op;
    }
  }
  return out.filter((l) => l.points.length > 1);
}

function outline(e: Element): Polyline[] {
  const n = (name: string) => Number(e.getAttribute(name) ?? 0);
  switch (e.tagName.toLowerCase()) {
    case "path": return flatten(e.getAttribute("d") ?? "");
    case "line": return [{ points: [[n("x1"), n("y1")], [n("x2"), n("y2")]], closed: false }];
    case "rect": {
      const [x, y, w, h] = [n("x"), n("y"), n("width"), n("height")];
      const rx = Math.min(w / 2, Number(e.getAttribute("rx") ?? e.getAttribute("ry") ?? 0));
      const ry = Math.min(h / 2, Number(e.getAttribute("ry") ?? e.getAttribute("rx") ?? 0));
      return flatten(rx && ry
        ? `M${x + rx} ${y} H${x + w - rx} A${rx} ${ry} 0 0 1 ${x + w} ${y + ry} V${y + h - ry} A${rx} ${ry} 0 0 1 ${x + w - rx} ${y + h} H${x + rx} A${rx} ${ry} 0 0 1 ${x} ${y + h - ry} V${y + ry} A${rx} ${ry} 0 0 1 ${x + rx} ${y} Z`
        : `M${x} ${y} H${x + w} V${y + h} H${x} Z`);
    }
    case "circle": case "ellipse": {
      const [x, y, a, b] = [n("cx"), n("cy"), n("rx") || n("r"), n("ry") || n("r")];
      return flatten(`M${x - a} ${y} A${a} ${b} 0 0 1 ${x + a} ${y} A${a} ${b} 0 0 1 ${x - a} ${y} Z`);
    }
    case "polygon": case "polyline": {
      const v = (e.getAttribute("points") ?? "").trim().split(/[\s,]+/).map(Number);
      return [{ points: Array.from({ length: Math.floor(v.length / 2) }, (_, k): P => [v[2 * k], v[2 * k + 1]]), closed: e.tagName.toLowerCase() === "polygon" }];
    }
    default: return [];
  }
}

/** Distance of `p` from the piece a–b. */
function distance([x, y]: P, a: P, b: P): number {
  const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
  const t = Math.min(1, Math.max(0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy);
}

/** The parts of a line that stay visible beside a filled shape drawn over it; the edge itself stays. */
export function outside(line: Polyline, shape: P[]): Polyline[] {
  const edges = shape.map((a, i): [P, P] => [a, shape[(i + 1) % shape.length]]);
  const hidden = (p: P) => {
    if (edges.some(([a, b]) => distance(p, a, b) < 0.1)) return false;
    return edges.filter(([a, b]) => (a[1] > p[1]) !== (b[1] > p[1]) && p[0] < a[0] + ((p[1] - a[1]) / (b[1] - a[1])) * (b[0] - a[0])).length % 2 === 1;
  };
  const points = line.closed ? [...line.points, line.points[0]] : line.points;
  const out: Polyline[] = [];
  let open = false;
  let cut = false;
  for (let i = 1; i < points.length; i++) {
    const [a, b] = [points[i - 1], points[i]];
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
    const at = edges.flatMap(([c, d]) => {
      const [ex, ey] = [d[0] - c[0], d[1] - c[1]];
      const det = dx * ey - dy * ex;
      if (Math.abs(det) < 1e-12) return [];
      const t = ((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / det;
      const u = ((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / det;
      return t > 0 && t < 1 && u >= 0 && u <= 1 ? [t] : [];
    });
    const stops = [0, ...at.sort((p, q) => p - q), 1];
    for (let k = 1; k < stops.length; k++) {
      const on = (t: number): P => (t === 0 ? a : t === 1 ? b : [a[0] + t * dx, a[1] + t * dy]);
      if (hidden(on((stops[k - 1] + stops[k]) / 2))) { open = false; cut = true; continue; }
      if (!open) out.push({ points: [on(stops[k - 1])], closed: false });
      out[out.length - 1].points.push(on(stops[k]));
      open = true;
    }
  }
  return cut ? out : [line];
}

export const LAYERS = ["PIPES", "EQUIPMENT", "INSTRUMENTS", "NOTES", "TEXT"] as const;

/** DXF R12 of an SVG drawing; groups name their layer in `data-layer`. */
export function svgToDxf(svg: string): string {
  const root = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
  const out: string[] = [];
  const put = (...pairs: (string | number)[]) => {
    for (let i = 0; i < pairs.length; i += 2) out.push(String(pairs[i]), typeof pairs[i + 1] === "number" ? String(Number((pairs[i + 1] as number).toFixed(3))) : String(pairs[i + 1]));
  };
  // Characters outside ASCII are written by their code, which CAD programs show as the letter.
  const safe = (s: string) => [...s.replace(/\s+/g, " ")].map((c) => {
    const code = c.codePointAt(0)!;
    return code < 127 ? c : code <= 0xffff ? `\\U+${code.toString(16).toUpperCase().padStart(4, "0")}` : "?";
  }).join("");
  type Drawn = Polyline & { layer: string; dashed: boolean };
  let lines: Drawn[] = [];
  type Style = { matrix: Matrix; fill: string; stroke: string; dash: string; size: number; anchor: string; layer: string };
  const walk = (e: Element, from: Style) => {
    if (["defs", "title", "style"].includes(e.tagName.toLowerCase())) return;
    const own: Style = {
      matrix: times(from.matrix, matrixOf(e.getAttribute("transform"))), fill: e.getAttribute("fill") ?? from.fill,
      stroke: e.getAttribute("stroke") ?? from.stroke,
      dash: e.getAttribute("stroke-dasharray") ?? from.dash, size: Number(e.getAttribute("font-size") ?? from.size),
      anchor: e.getAttribute("text-anchor") ?? from.anchor, layer: e.getAttribute("data-layer") ?? from.layer,
    };
    if (e.tagName.toLowerCase() === "text") {
      const [x, y] = apply(own.matrix, [Number(e.getAttribute("x") ?? 0), Number(e.getAttribute("y") ?? 0)]);
      const align = own.anchor === "middle" ? 1 : own.anchor === "end" ? 2 : 0;
      const text = safe(e.textContent ?? "");
      if (text) put(0, "TEXT", 8, "TEXT", 10, x, 20, -y, 30, 0, 40, own.size * 0.72, 1, text, ...(align ? [72, align, 11, x, 21, -y, 31, 0] : []));
      return;
    }
    const shapes = outline(e).map(({ points, closed }) => ({ points: points.map((p) => apply(own.matrix, p)), closed }));
    // Paper-coloured shapes hide the lines behind them, such as a pipe behind its tag.
    if (own.fill === PAPER && own.layer !== "EQUIPMENT") {
      for (const { points } of shapes.filter((l) => l.closed)) lines = lines.flatMap((l) => outside(l, points).map((part) => ({ ...l, ...part })));
    }
    if (own.stroke !== "none") lines.push(...shapes.map((l) => ({ ...l, layer: own.layer, dashed: !!own.dash && own.dash !== "none" })));
    for (const child of Array.from(e.children)) walk(child, own);
  };
  put(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 0, "ENDSEC");
  put(0, "SECTION", 2, "TABLES");
  put(0, "TABLE", 2, "LTYPE", 70, 2, 0, "LTYPE", 2, "CONTINUOUS", 70, 0, 3, "Solid line", 72, 65, 73, 0, 40, 0,
    0, "LTYPE", 2, "DASHED", 70, 0, 3, "Dashed line", 72, 65, 73, 2, 40, 8, 49, 5, 49, -3, 0, "ENDTAB");
  put(0, "TABLE", 2, "LAYER", 70, LAYERS.length);
  LAYERS.forEach((name) => put(0, "LAYER", 2, name, 70, 0, 62, 7, 6, "CONTINUOUS"));
  put(0, "ENDTAB", 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES");
  walk(root, { matrix: [1, 0, 0, 1, 0, 0], fill: "none", stroke: "none", dash: "", size: 10, anchor: "start", layer: "PIPES" });
  for (const { points, closed, layer, dashed } of lines) {
    put(0, "POLYLINE", 8, layer, ...(dashed ? [6, "DASHED"] : []), 66, 1, 10, 0, 20, 0, 30, 0, 70, closed ? 1 : 0);
    for (const [x, y] of points) put(0, "VERTEX", 8, layer, 10, x, 20, -y, 30, 0);
    put(0, "SEQEND", 8, layer);
  }
  put(0, "ENDSEC", 0, "EOF");
  return out.join("\r\n") + "\r\n";
}
