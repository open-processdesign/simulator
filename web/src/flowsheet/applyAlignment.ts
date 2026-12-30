import type { Node } from "@xyflow/react";
import type { Flowsheet } from "@/opd/types";
import type { FlowsheetAction } from "@/state/flowsheet";
import { editSub } from "@/subflowsheets/model";
import { SUB_PREFIX } from "@/subflowsheets/SubNode";
import type { Objects } from "@/lib/commands";
import { alignBoxes, distributeBoxes, type Alignment, type Axis } from "./align";

export function applyAlignment(doc: Flowsheet, getNode: (id: string) => Node | undefined,
  dispatch: (action: FlowsheetAction) => void, objects: Objects, direction: Alignment | Axis) {
  const boxes = objects.flatMap(({ id, kind }) => {
    const node = getNode(kind === "sub" ? SUB_PREFIX + id : id);
    return node?.measured?.width && node.measured.height
      ? [{ id: node.id, ...node.position, width: node.measured.width, height: node.measured.height }] : [];
  });
  if (boxes.length !== objects.length) return;
  const moves = direction === "horizontal" || direction === "vertical"
    ? distributeBoxes(boxes, direction) : alignBoxes(boxes, direction);
  let moved = doc;
  for (const { id, x, y } of moves) {
    if (id.startsWith(SUB_PREFIX)) moved = editSub(moved, id.slice(SUB_PREFIX.length), { at: { x, y } });
    else dispatch({ type: "move_unit", id, x, y });
  }
  if (moved !== doc) dispatch({ type: "set_subflowsheets", subflowsheets: moved.subflowsheets });
}
