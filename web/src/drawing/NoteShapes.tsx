import type { Point } from "@/pid/model";
import { LINE, linesOf, sizeOf, type DrawingNote } from "./model";

const SURFACE = "var(--opd-surface)";

function Arrow({ at, angle }: { at: Point; angle: number }) {
  return <polygon points="0,0 -7,-3 -7,3" fill="currentColor" stroke="none" transform={`translate(${at.x} ${at.y}) rotate(${angle})`} />;
}

const Text = ({ lines, x, y, middle }: { lines: string[]; x: number; y: number; middle?: boolean }) => <>
  {lines.map((line, k) => <text key={k} x={x} y={y + k * LINE} fontSize={11} fill="currentColor" stroke="none" textAnchor={middle ? "middle" : "start"}>{line}</text>)}
</>;

/** Box with the text of a note or a callout, drawn from its top left corner. */
export function NoteBox({ note }: { note: DrawingNote }) {
  const { width, height } = sizeOf(note.text);
  return <>
    <rect width={width} height={height} rx={2} fill={SURFACE} stroke="currentColor" strokeWidth={note.kind === "callout" ? 1 : 0.6}
      {...(note.kind === "note" ? { strokeDasharray: "3 2" } : {})} />
    <Text lines={linesOf(note.text)} x={7} y={LINE + 1} />
  </>;
}

/** Line of a callout to what it points at (`target`), or a dimension line with its text; in drawing coordinates. */
export function NoteLine({ note, target }: { note: DrawingNote; target: Point | null }) {
  if (note.kind === "dimension" && note.to) {
    const { at: a, to: b } = note;
    const angle = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
    const length = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    const across = { x: (-(b.y - a.y) / length) * 7, y: ((b.x - a.x) / length) * 7 };
    const { width, height } = sizeOf(note.text);
    const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    return <g data-note={note.id}>
      <path d={`M${a.x} ${a.y}L${b.x} ${b.y}`} fill="none" stroke="currentColor" />
      {[a, b].map((p, k) => <path key={k} d={`M${p.x - across.x} ${p.y - across.y}L${p.x + across.x} ${p.y + across.y}`} fill="none" stroke="currentColor" />)}
      <Arrow at={b} angle={angle} />
      <Arrow at={a} angle={angle + 180} />
      {note.text && <>
        <rect x={mid.x - width / 2 + 3} y={mid.y - height / 2 + 3} width={width - 6} height={height - 6} fill={SURFACE} stroke="none" />
        <Text lines={linesOf(note.text)} x={mid.x} y={mid.y - height / 2 + LINE + 1} middle />
      </>}
    </g>;
  }
  if (!target) return null;
  const { width, height } = sizeOf(note.text);
  // The line leaves the box where it is nearest to the target.
  const from = { x: Math.min(note.at.x + width, Math.max(note.at.x, target.x)), y: Math.min(note.at.y + height, Math.max(note.at.y, target.y)) };
  return <g data-note={note.id}>
    <path d={`M${from.x} ${from.y}L${target.x} ${target.y}`} fill="none" stroke="currentColor" />
    <Arrow at={target} angle={(Math.atan2(target.y - from.y, target.x - from.x) * 180) / Math.PI} />
  </g>;
}
