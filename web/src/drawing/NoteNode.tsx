import { memo } from "react";
import type { Node, NodeProps } from "@xyflow/react";
import { cn } from "@/lib/utils";
import { NoteBox } from "./NoteShapes";
import { sizeOf, type DrawingNote } from "./model";

/** A note or callout, or one end of a dimension line. */
export type NoteNodeType = Node<{ note: DrawingNote; end?: "at" | "to" }, "note">;
/** Unit ids have no colon, so the kinds of node never clash. */
export const NOTE_PREFIX = "note:";
/** Side of the square that moves an end of a dimension line. */
export const GRIP = 12;

function NoteNodeView({ data: { note, end }, selected }: NodeProps<NoteNodeType>) {
  const color = selected ? "text-accent-strong" : "text-text";
  if (end) return <div data-note-end={end} title={note.id} className={cn("cursor-move rounded-full border border-current bg-surface", color, !selected && "opacity-40 hover:opacity-100")} style={{ width: GRIP, height: GRIP }} />;
  const { width, height } = sizeOf(note.text);
  return (
    <svg role="img" aria-label={note.text || note.id} data-note-box={note.id} width={width} height={height} className={cn("block cursor-pointer overflow-visible", color)}>
      <NoteBox note={note} />
    </svg>
  );
}

export const NoteNode = memo(NoteNodeView);
