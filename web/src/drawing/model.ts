import { SYMBOL_SIZE } from "@/flowsheet/icons";
import type { Flowsheet } from "@/opd/types";
import { nearest, type PidTarget, type Point } from "@/pid/model";
import type { Pipe } from "@/pid/pipes";

/** Layers and notes of the drawing (T277, T278, D206): saved with the flowsheet, never process data. */
export const LAYERS = ["equipment", "pipes", "instruments", "notes"] as const;
export type Layer = (typeof LAYERS)[number];
export interface LayerState { hidden?: boolean; locked?: boolean }

export const NOTE_KINDS = ["note", "callout", "dimension"] as const;
export type NoteKind = (typeof NOTE_KINDS)[number];
/** Text on the drawing. `at` is the top left of its box, or the start of a dimension line. */
export interface DrawingNote {
  id: string;
  kind: NoteKind;
  at: Point;
  text: string;
  /** What a callout points at. */
  target?: PidTarget;
  /** End of a dimension line. */
  to?: Point;
  /** The subflowsheet it is drawn in; the main sheet without one. */
  sheet?: string;
}
export interface DrawingRecord {
  notes: DrawingNote[];
  layers?: Partial<Record<Layer, LayerState>>;
  /** Browser preference for following the property-method suggestion. */
  auto_thermo?: true;
  charts?: import("@/results/chartSource").ChartBook;
}

const EMPTY: DrawingRecord = { notes: [] };
export const drawingOf = (doc: Pick<Flowsheet, "drawing">): DrawingRecord => doc.drawing ?? EMPTY;
export const layerOf = (doc: Pick<Flowsheet, "drawing">, layer: Layer): LayerState => drawingOf(doc).layers?.[layer] ?? {};
/** A hidden or locked layer is not moved or deleted on the drawing. */
export const fixedLayer = (doc: Pick<Flowsheet, "drawing">, layer: Layer) => { const s = layerOf(doc, layer); return !!(s.hidden || s.locked); };

export function setLayer(drawing: DrawingRecord, layer: Layer, change: LayerState): DrawingRecord {
  const next = { ...drawing.layers?.[layer], ...change };
  const state: LayerState = { ...(next.hidden ? { hidden: true } : {}), ...(next.locked ? { locked: true } : {}) };
  const { [layer]: _old, ...others } = drawing.layers ?? {};
  return { ...drawing, layers: Object.keys(state).length ? { ...others, [layer]: state } : others };
}

export function addNote(drawing: DrawingRecord, note: Omit<DrawingNote, "id">): { drawing: DrawingRecord; id: string } {
  let n = 1;
  while (drawing.notes.some((e) => e.id === `N-${n}`)) n += 1;
  const id = `N-${n}`;
  return { drawing: { ...drawing, notes: [...drawing.notes, { id, ...note }] }, id };
}
export const editNote = (drawing: DrawingRecord, id: string, change: Partial<Omit<DrawingNote, "id">>): DrawingRecord =>
  ({ ...drawing, notes: drawing.notes.map((n) => (n.id === id ? { ...n, ...change } : n)) });
export const removeNote = (drawing: DrawingRecord, id: string): DrawingRecord => ({ ...drawing, notes: drawing.notes.filter((n) => n.id !== id) });

/** A callout whose unit or stream is gone stays as a plain note, so that its text is not lost. */
export function pruneNotes(doc: Flowsheet): Flowsheet {
  if (!doc.drawing?.notes.some((n) => n.target)) return doc;
  const exists = ({ kind, id }: PidTarget) => (kind === "unit" ? doc.units : doc.streams).some((e) => e.id === id);
  return { ...doc, drawing: { ...doc.drawing, notes: doc.drawing.notes.map((n) => {
    if (!n.target || exists(n.target)) return n;
    const { target: _gone, ...rest } = n;
    return { ...rest, kind: "note" };
  }) } };
}

// ---- geometry ----

const WIDE = 34; // characters in a line
const CHAR = 6.1; // average width of a character at 11 px
export const LINE = 14;
const INSIDE = 12;

/** Text broken at spaces and at the line ends the user typed; the same on the canvas and in files. */
export function linesOf(text: string): string[] {
  return text.split("\n").flatMap((row) => {
    const lines = [""];
    for (const word of row.split(" ").flatMap((w) => w.match(new RegExp(`.{1,${WIDE}}`, "gu")) ?? [""])) {
      const last = lines[lines.length - 1];
      if (!last) lines[lines.length - 1] = word;
      else if (last.length + word.length < WIDE) lines[lines.length - 1] = `${last} ${word}`;
      else lines.push(word);
    }
    return lines;
  });
}

export function sizeOf(text: string): { width: number; height: number } {
  const lines = linesOf(text);
  return { width: Math.max(24, Math.max(...lines.map((l) => l.length)) * CHAR + 14), height: lines.length * LINE + 10 };
}

/** The point a callout points at, on the edge of the unit's symbol or on the pipe; null when that is not drawn. */
export function targetPoint(target: PidTarget, from: Point, pipes: Pipe[], unit: (id: string) => (Point & { height: number }) | null): Point | null {
  if (target.kind === "stream") {
    const pipe = pipes.find((p) => p.id === target.id);
    if (!pipe) return null;
    const { x, y } = nearest(pipe.points, from);
    return { x, y };
  }
  const box = unit(target.id);
  if (!box) return null;
  // Most symbols are narrower than their place, so the point lies a little inside it.
  const left = box.x + 16 + INSIDE, top = box.y + INSIDE / 2;
  return { x: Math.min(left + SYMBOL_SIZE - 2 * INSIDE, Math.max(left, from.x)), y: Math.min(box.y + box.height - INSIDE / 2, Math.max(top, from.y)) };
}
