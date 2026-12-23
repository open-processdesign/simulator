/**
 * Static flowsheet drawing for reports (T132): the same equipment symbols as the canvas,
 * placed at the saved layout, with elbow pipes between the physical port positions.
 * Colours are fixed (light theme) so the figure prints the same everywhere.
 */
import { renderToStaticMarkup } from "react-dom/server";
import type { Flowsheet } from "@/opd/types";
import { SYMBOL_SIZE, SymbolBody, symbolDef, symbolHeight, symbolKey, withColors, type Inks, type PortPos, type Shades } from "@/flowsheet/icons";
import { DEFAULT_WORKSPACE, type Workspace } from "@/state/workspace";
import type { RunResults } from "@/state/RunProvider";

const INK = "#1F1D1A";
const MUTED = "#6B655C";
const PAPER = "#FFFFFF";
/** Equipment shades, as in design/tokens.css (a standalone SVG cannot read CSS variables). */
const SHADES: Shades = {
  column: ["#1D6A9E", "#5AABDD", "#E2F3FD"],
  vessel: ["#B27C00", "#F0C02E", "#FFF5CC"],
  reactor: ["#2F7D32", "#66BB4C", "#E6F8DA"],
  heat: ["#8A4A1A", "#D08945", "#FCE6CC"],
  rotating: ["#A2231C", "#E2503F", "#FDD8D0"],
  mixing: ["#4C5D6C", "#93A7B7", "#EEF3F7"],
  feed: ["#B4420F", "#EE7D37", "#FFDCC4"],
  product: ["#1B7A76", "#4DBFB5", "#DAF6F2"],
};
const INKS: Inks = { hot: "#C4260E", cold: "#0F5C9C", liquid: "#3E8FD0" };
const NODE_W = 96; // canvas node width; the symbol sits centred at its top
const PAD = 40;

type Point = { x: number; y: number };

function edge([side, x, y]: PortPos, height: number): Point {
  switch (side) {
    case "left": return { x: 0, y };
    case "right": return { x: SYMBOL_SIZE, y };
    case "top": return { x, y: 0 };
    case "bottom": return { x, y: height };
  }
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** SVG markup (standalone, with width and height in px) of the flowsheet. */
export function flowsheetSvg(doc: Flowsheet, results?: RunResults,
  { symbolStyle, colors }: Pick<Workspace, "symbolStyle" | "colors"> = DEFAULT_WORKSPACE): { svg: string; width: number; height: number } {
  const shades = withColors(SHADES, colors);
  const keyOf = (u: Flowsheet["units"][number]) => symbolKey(u, results?.units[u.id], doc.layout?.[u.id]?.symbol);
  const def = (u: Flowsheet["units"][number]) => symbolDef(keyOf(u));
  const pos = new Map(doc.units.map((u, i) => [u.id, doc.layout?.[u.id] ?? { x: (i % 5) * 160, y: Math.floor(i / 5) * 140 }]));
  const origin = (id: string): Point => { const p = pos.get(id)!; return { x: p.x + (NODE_W - SYMBOL_SIZE) / 2, y: p.y }; };
  const portPoint = (unit: string, port: string): Point | null => {
    const u = doc.units.find((x) => x.id === unit);
    const pp = u && def(u)?.ports[port];
    if (!u || !pp) return null;
    const o = origin(unit);
    const e = edge(pp, symbolHeight(keyOf(u)));
    return { x: o.x + e.x, y: o.y + e.y };
  };

  const xs = [...pos.values()].map((p) => p.x);
  const ys = [...pos.values()].map((p) => p.y);
  const bottoms = doc.units.map((u) => pos.get(u.id)!.y + symbolHeight(keyOf(u)));
  const minX = Math.min(0, ...xs) - PAD;
  const minY = Math.min(0, ...ys) - PAD;
  const width = Math.max(...xs, 0) + NODE_W + PAD - minX;
  const height = Math.max(...bottoms, SYMBOL_SIZE) + 36 + PAD - minY;

  const pipes = doc.streams.map((s) => {
    const a = portPoint(s.from.unit, s.from.port);
    const b = portPoint(s.to.unit, s.to.port);
    if (!a || !b) return "";
    const midX = (a.x + b.x) / 2;
    const d = `M${a.x} ${a.y} H${midX} V${b.y} H${b.x}`;
    const lx = midX + 4;
    const ly = (a.y + b.y) / 2 - 4;
    return `<path d="${d}" fill="none" stroke="${INK}" stroke-width="1.25"/>`
      + `<polygon points="${b.x},${b.y} ${b.x - 6},${b.y - 3} ${b.x - 6},${b.y + 3}" fill="${INK}"/>`
      + `<text x="${lx}" y="${ly}" font-size="10" fill="${MUTED}">${esc(s.id)}</text>`;
  }).join("");

  const nodes = doc.units.map((u, i) => {
    const h = symbolHeight(keyOf(u));
    const o = origin(u.id);
    const connected = doc.streams.flatMap((s) => [...(s.from.unit === u.id ? [s.from.port] : []), ...(s.to.unit === u.id ? [s.to.port] : [])]);
    const body = renderToStaticMarkup(<SymbolBody type={keyOf(u)} id={`u${i}`} look={symbolStyle} shades={shades} inks={INKS} color={doc.layout?.[u.id]?.color} stubs={connected} />)
      .replaceAll("currentColor", INK);
    const label = `<text x="${o.x + SYMBOL_SIZE / 2}" y="${o.y + h + 14}" font-size="11" text-anchor="middle" fill="${INK}" font-weight="600">${esc(u.id)}</text>`
      + (u.label ? `<text x="${o.x + SYMBOL_SIZE / 2}" y="${o.y + h + 27}" font-size="10" text-anchor="middle" fill="${MUTED}">${esc(u.label)}</text>` : "");
    return `<g transform="translate(${o.x} ${o.y})" fill="${PAPER}" stroke="${INK}" stroke-linejoin="round" stroke-linecap="round">`
      + body + `</g>` + label;
  }).join("");

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${minX} ${minY} ${width} ${height}" font-family="Helvetica, Arial, sans-serif">`
    + `<rect x="${minX}" y="${minY}" width="${width}" height="${height}" fill="${PAPER}"/>${pipes}${nodes}</svg>`;
  return { svg, width, height };
}

/** PNG of the figure (for Word), drawn through a canvas at 2× for sharp printing. */
export async function svgToPng(svg: string, width: number, height: number): Promise<Uint8Array> {
  const img = new Image();
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    await new Promise<void>((resolve, reject) => { img.onload = () => resolve(); img.onerror = () => reject(new Error("svg")); img.src = url; });
    const canvas = document.createElement("canvas");
    canvas.width = width * 2;
    canvas.height = height * 2;
    const ctx = canvas.getContext("2d")!;
    ctx.scale(2, 2);
    ctx.drawImage(img, 0, 0, width, height);
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("png"))), "image/png"));
    return new Uint8Array(await blob.arrayBuffer());
  } finally {
    URL.revokeObjectURL(url);
  }
}
