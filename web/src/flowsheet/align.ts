export interface Box {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Move {
  id: string;
  x: number;
  y: number;
}

export type Alignment = "left" | "center" | "right" | "top" | "middle" | "bottom";
export type Axis = "horizontal" | "vertical";

const byId = (a: { id: string }, b: { id: string }) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
// Avoid -0 so equality checks and saved coordinates stay clean.
const clean = (n: number) => (n === 0 ? 0 : n);
const validBox = (b: Box) =>
  Number.isFinite(b.x) && Number.isFinite(b.y) && Number.isFinite(b.width) && Number.isFinite(b.height);

export function alignBoxes(boxes: readonly Box[], how: Alignment): Move[] {
  if (boxes.length < 2 || !boxes.every(validBox)) return [];
  const minX = Math.min(...boxes.map((b) => b.x));
  const maxX = Math.max(...boxes.map((b) => b.x + b.width));
  const minY = Math.min(...boxes.map((b) => b.y));
  const maxY = Math.max(...boxes.map((b) => b.y + b.height));
  if (!Number.isFinite(maxX) || !Number.isFinite(maxY)) return [];
  // Divide before adding so large opposite-sign bounds cannot overflow.
  const midX = minX / 2 + maxX / 2;
  const midY = minY / 2 + maxY / 2;
  const moves: Move[] = [];
  for (const b of [...boxes].sort(byId)) {
    let { x, y } = b;
    switch (how) {
      case "left": x = minX; break;
      case "center": x = midX - b.width / 2; break;
      case "right": x = maxX - b.width; break;
      case "top": y = minY; break;
      case "middle": y = midY - b.height / 2; break;
      case "bottom": y = maxY - b.height; break;
    }
    if (x !== b.x || y !== b.y) moves.push({ id: b.id, x: clean(x), y: clean(y) });
  }
  return moves;
}

export function distributeBoxes(boxes: readonly Box[], axis: Axis): Move[] {
  if (boxes.length < 3 || !boxes.every(validBox)) return [];
  const horizontal = axis === "horizontal";
  const pos = (b: Box) => (horizontal ? b.x : b.y);
  const size = (b: Box) => (horizontal ? b.width : b.height);
  const ordered = [...boxes].sort((a, b) => pos(a) - pos(b) || byId(a, b));
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  const start = pos(first);
  const span = pos(last) + size(last) - start;
  const totalSize = ordered.reduce((sum, b) => sum + size(b), 0);
  if (!Number.isFinite(span) || !Number.isFinite(totalSize)) return [];
  const moves: Move[] = [];
  if (totalSize <= span) {
    const gap = (span - totalSize) / (ordered.length - 1);
    let cursor = start + size(first) + gap;
    for (let i = 1; i < ordered.length - 1; i++) {
      const b = ordered[i];
      if (cursor !== pos(b)) {
        moves.push({ id: b.id, x: horizontal ? clean(cursor) : clean(b.x), y: horizontal ? clean(b.y) : clean(cursor) });
      }
      cursor += size(b) + gap;
    }
  } else {
    const firstCenter = start + size(first) / 2;
    const lastCenter = pos(last) + size(last) / 2;
    const step = (lastCenter - firstCenter) / (ordered.length - 1);
    for (let i = 1; i < ordered.length - 1; i++) {
      const b = ordered[i];
      const next = firstCenter + step * i - size(b) / 2;
      if (next !== pos(b)) {
        moves.push({ id: b.id, x: horizontal ? clean(next) : clean(b.x), y: horizontal ? clean(b.y) : clean(next) });
      }
    }
  }
  return moves.sort(byId);
}

export function snapTo(moves: readonly Move[], grid: number): Move[] {
  if (!Number.isFinite(grid) || grid <= 0) return [];
  if (!moves.every((m) => Number.isFinite(m.x) && Number.isFinite(m.y))) return [];
  const round = (n: number) => clean(Math.round(n / grid) * grid);
  return [...moves].sort(byId).map((m) => ({ id: m.id, x: round(m.x), y: round(m.y) }));
}
