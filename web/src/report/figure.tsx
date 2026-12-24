/**
 * Static flowsheet drawing for reports (T132): the same equipment symbols as the canvas,
 * placed at the saved layout, with elbow pipes between the physical port positions.
 * Colours are fixed (light theme) so the figure prints the same everywhere.
 */
import { renderToStaticMarkup } from "react-dom/server";
import type { Flowsheet } from "@/opd/types";
import { SYMBOL_SIZE, SymbolBody, symbolDef, symbolHeight, symbolKey, withColors, type Inks, type Shades } from "@/flowsheet/icons";
import { PipeItems } from "@/pid/PipeItems";
import { anchor, isRelief, pidOf, reading, type Point } from "@/pid/model";
import { pipesOf, tapsOfUnits } from "@/pid/pipes";
import { BUBBLE, Bubble, ReliefValve } from "@/pid/symbols";
import { NoteBox, NoteLine } from "@/drawing/NoteShapes";
import { drawingOf, layerOf, sizeOf, targetPoint, type Layer } from "@/drawing/model";
import { DEFAULT_WORKSPACE, type Workspace } from "@/state/workspace";
import type { RunResults } from "@/state/RunProvider";

const INK = "#1F1D1A";
const MUTED = "#6B655C";
export const PAPER = "#FFFFFF";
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

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** SVG markup (standalone, with width and height in px) of the flowsheet; as a P&ID with its instruments and valves (T280). */
export function flowsheetSvg(doc: Flowsheet, results?: RunResults,
  { symbolStyle, colors }: Pick<Workspace, "symbolStyle" | "colors"> = DEFAULT_WORKSPACE, drawing?: { value: (name: "temperature" | "pressure" | "molar_flow", si: number) => string }): { svg: string; width: number; height: number } {
  const shades = withColors(SHADES, colors);
  const keyOf = (u: Flowsheet["units"][number]) => symbolKey(u, results?.units[u.id], doc.layout?.[u.id]?.symbol);
  const pos = new Map(doc.units.map((u, i) => [u.id, doc.layout?.[u.id] ?? { x: (i % 5) * 160, y: Math.floor(i / 5) * 140 }]));
  const origin = (id: string): Point => { const p = pos.get(id)!; return { x: p.x + (NODE_W - SYMBOL_SIZE) / 2, y: p.y }; };
  const place = (id: string): Point => pos.get(id)!;
  const shown = (layer: Layer) => !layerOf(doc, layer).hidden;
  const notes = shown("notes") ? drawingOf(doc).notes : [];
  const boxes = notes.flatMap((n) => {
    const { width, height } = sizeOf(n.text);
    if (n.kind !== "dimension") return [{ x: n.at.x, y: n.at.y, right: n.at.x + width, bottom: n.at.y + height }];
    const to = n.to ?? n.at;
    const mid = { x: (n.at.x + to.x) / 2, y: (n.at.y + to.y) / 2 };
    return [n.at, to].map((p) => ({ x: p.x, y: p.y, right: p.x, bottom: p.y }))
      .concat(n.text ? { x: mid.x - width / 2, y: mid.y - height / 2, right: mid.x + width / 2, bottom: mid.y + height / 2 } : []);
  });
  const marks = (drawing && shown("instruments") ? pidOf(doc).instruments : []).map((instrument) => {
    const from = anchor(instrument.measures, doc, place);
    return { instrument, at: { x: from.x + instrument.at.x, y: from.y + instrument.at.y } };
  });

  const xs = [...[...pos.values()].map((p) => p.x), ...marks.map((m) => m.at.x - NODE_W / 2), ...boxes.map((b) => b.x)];
  const ys = [...[...pos.values()].map((p) => p.y), ...marks.map((m) => m.at.y - 34), ...boxes.map((b) => b.y)];
  const bottoms = [...doc.units.map((u) => pos.get(u.id)!.y + symbolHeight(keyOf(u))), ...marks.map((m) => m.at.y), ...boxes.map((b) => b.bottom - 36)];
  const minX = Math.min(0, ...xs) - PAD;
  const minY = Math.min(0, ...ys) - PAD;
  const width = Math.max(...xs.map((x) => x + NODE_W), NODE_W, ...boxes.map((b) => b.right)) + PAD - minX;
  const height = Math.max(...bottoms, SYMBOL_SIZE) + 36 + PAD - minY;

  // The same colours wherever the figure is shown, since a file on its own has no theme.
  const fixed = (markup: string) => markup.replaceAll("var(--opd-surface)", PAPER).replaceAll("var(--opd-text)", INK).replaceAll("currentColor", INK);
  const { valves } = pidOf(doc);
  const routes = pipesOf(doc, place);
  const pipes = routes.map(({ id, path, points, label }) => {
    const end = points[points.length - 1];
    const last = points[points.length - 2] ?? end;
    const angle = (Math.atan2(end.y - last.y, end.x - last.x) * 180) / Math.PI;
    const own = valves.filter((v) => v.stream === id);
    const items = drawing && shown("instruments") ? `<g data-layer="INSTRUMENTS">${fixed(renderToStaticMarkup(<PipeItems path={path} label={label} pid={{
      valves: own, selected: null, onSelect: () => undefined,
      taps: marks.filter((m) => m.instrument.measures.kind === "stream" && m.instrument.measures.id === id).map((m) => ({ id: m.instrument.id, at: m.at })),
      signals: marks.filter((m) => own.some((v) => v.id === m.instrument.valve)).map((m) => ({ id: m.instrument.id, valve: m.instrument.valve!, at: m.at })),
    }} />))}</g>` : "";
    const wide = id.length * 6.2 + 8;
    if (!shown("pipes")) return items;
    return `<path d="${path}" fill="none" stroke="${INK}" stroke-width="1.25"/>`
      + `<polygon points="0,0 -6,-3 -6,3" fill="${INK}" transform="translate(${end.x} ${end.y}) rotate(${angle})"/>${items}`
      + `<rect x="${label.x - wide / 2}" y="${label.y - 7.5}" width="${wide}" height="15" fill="${PAPER}" stroke="${INK}" stroke-width="0.8"/>`
      + `<text x="${label.x}" y="${label.y + 3.5}" font-size="10" text-anchor="middle" fill="${INK}">${esc(id)}</text>`;
  }).join("");

  const nodes = !shown("equipment") ? "" : doc.units.map((u, i) => {
    const h = symbolHeight(keyOf(u));
    const o = origin(u.id);
    const connected = doc.streams.flatMap((s) => [...(s.from.unit === u.id ? [s.from.port] : []), ...(s.to.unit === u.id ? [s.to.port] : [])]);
    const body = renderToStaticMarkup(<SymbolBody type={keyOf(u)} id={`u${i}`} look={symbolStyle} shades={shades} inks={INKS} color={doc.layout?.[u.id]?.color} stubs={connected} />)
      .replaceAll("currentColor", INK);
    // A pipe leaving the bottom would run through a name below, so it goes beside the symbol.
    const beside = Object.values(symbolDef(keyOf(u))?.ports ?? {}).some(([side]) => side === "bottom");
    const [tx, ty, align] = beside ? [o.x + SYMBOL_SIZE - 2, o.y + h - 6, "start"] : [o.x + SYMBOL_SIZE / 2, o.y + h + 14, "middle"];
    const label = `<text x="${tx}" y="${ty}" font-size="11" text-anchor="${align}" fill="${INK}" font-weight="600">${esc(u.id)}</text>`
      + (u.label ? `<text x="${tx}" y="${ty + 13}" font-size="10" text-anchor="${align}" fill="${MUTED}">${esc(u.label)}</text>` : "");
    return `<g transform="translate(${o.x} ${o.y})" fill="${PAPER}" stroke="${INK}" stroke-linejoin="round" stroke-linecap="round">`
      + body + `</g>` + label;
  }).join("");

  const unitBox = (id: string) => {
    const u = doc.units.find((e) => e.id === id);
    return u ? { ...place(id), height: symbolHeight(keyOf(u)) } : null;
  };
  const text = notes.map((n) => fixed(renderToStaticMarkup(<g color={INK}>
    <NoteLine note={n} target={n.target ? targetPoint(n.target, n.at, routes, unitBox) : null} />
    {n.kind !== "dimension" && <g transform={`translate(${n.at.x} ${n.at.y})`}><NoteBox note={n} /></g>}
  </g>))).join("");
  const taps = tapsOfUnits(marks, unitBox).map(({ d }) => `<path d="${d}" fill="none" stroke="${INK}"/>`).join("");
  const instruments = marks.map(({ instrument: i, at }) => {
    const read = reading(i, results?.streams);
    const text = isRelief(i) ? `<text x="${at.x + 16}" y="${at.y - 13}" font-size="9" fill="${INK}">${esc(i.id)}</text>`
      : read ? `<text x="${at.x}" y="${at.y - BUBBLE / 2 - 4}" font-size="9" text-anchor="middle" fill="${MUTED}">${esc(drawing!.value(read.name, read.value))}</text>` : "";
    const symbol = renderToStaticMarkup(isRelief(i) ? <ReliefValve /> : <Bubble letters={i.variable + i.function} number={i.number} place={i.place} shared={i.shared} />)
      .replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "");
    return `<g transform="translate(${at.x} ${at.y})" fill="${PAPER}" stroke="${INK}" stroke-width="1.4" stroke-linejoin="round">${fixed(symbol)}</g>${text}`;
  }).join("");

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${minX} ${minY} ${width} ${height}" font-family="Helvetica, Arial, sans-serif">`
    + `<rect x="${minX}" y="${minY}" width="${width}" height="${height}" fill="${PAPER}"/><g data-layer="PIPES">${pipes}</g><g data-layer="EQUIPMENT">${nodes}</g><g data-layer="INSTRUMENTS">${taps}${instruments}</g>${text ? `<g data-layer="NOTES">${text}</g>` : ""}</svg>`;
  return { svg, width, height };
}

/** PNG of the figure (for Word), drawn through a canvas at `scale` for sharp printing. */
export async function svgToPng(svg: string, width: number, height: number, scale = 2): Promise<Uint8Array> {
  const img = new Image();
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    await new Promise<void>((resolve, reject) => { img.onload = () => resolve(); img.onerror = () => reject(new Error("svg")); img.src = url; });
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const ctx = canvas.getContext("2d")!;
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0, width, height);
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("png"))), "image/png"));
    return new Uint8Array(await blob.arrayBuffer());
  } finally {
    URL.revokeObjectURL(url);
  }
}
