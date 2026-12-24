import { createContext, memo, useContext, useMemo } from "react";
import { BaseEdge, EdgeLabelRenderer, useViewport, type Edge, type EdgeProps } from "@xyflow/react";
import { cn } from "@/lib/utils";
import { PipeItems, type PipePid } from "@/pid/PipeItems";
import { boxesNear, pathOf, routePipe, type Box } from "./route";

export type StreamEdgeData = { values: string[]; onSelect: () => void; onOpen: () => void; pid?: PipePid };
export type StreamEdgeType = Edge<StreamEdgeData, "stream">;

/** Where the equipment is now, also while a unit is dragged. */
export const Obstacles = createContext<Box[]>([]);

/** Tags grow against the zoom, so a large flowsheet that is zoomed out can still be read. */
export const tagScale = (zoom: number) => Math.min(1.5, Math.max(1, 0.85 / zoom));

/** A stream: pipe, number in a square tag, and the values chosen in the command bar (T164). */
function StreamEdgeView({ id, data, selected, style, markerEnd, sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition }: EdgeProps<StreamEdgeType>) {
  const scale = tagScale(useViewport().zoom);
  // While a unit is dragged, only the pipes near it look for a new way.
  const near = JSON.stringify(boxesNear({ x: sourceX, y: sourceY }, { x: targetX, y: targetY }, useContext(Obstacles)));
  const { points, label: { x, y } } = useMemo(
    () => routePipe({ x: sourceX, y: sourceY, position: sourcePosition }, { x: targetX, y: targetY, position: targetPosition }, JSON.parse(near) as Box[]),
    [sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition, near]);
  // On a vertical run the values go beside the pipe, not on it.
  const vertical = points.slice(1).some((b, k) => {
    const a = points[k];
    return a.x === b.x && Math.abs(x - a.x) < 1 && Math.abs(b.y - a.y) > 40 && y > Math.min(a.y, b.y) && y < Math.max(a.y, b.y);
  });
  return (
    <>
      <BaseEdge id={id} path={pathOf(points, 3)} style={style} markerEnd={markerEnd} />
      {data?.pid && <PipeItems path={pathOf(points)} label={{ x, y }} pid={data.pid} />}
      <EdgeLabelRenderer>
        <div className="nodrag nopan pointer-events-auto absolute cursor-pointer"
          style={{ transform: `translate(${x}px, ${y}px) scale(${scale})`, zIndex: selected ? 2 : 1 }} onClick={data?.onSelect} onDoubleClick={data?.onOpen}
          data-stream={id}>
          <span className={cn("num absolute -translate-x-1/2 -translate-y-1/2 border bg-surface px-1 text-[10px] font-medium leading-[14px]",
            selected ? "border-accent text-accent-strong" : "border-text/70 text-text")}>{id}</span>
          {data && data.values.length > 0 && (
            <span data-testid={`values-${id}`} className={cn("num absolute flex flex-col whitespace-nowrap bg-bg/85 px-0.5 text-[9px] leading-[11px] text-muted",
              vertical ? "left-1 top-2" : "top-2 -translate-x-1/2 text-center")}>
              {data.values.map((v) => <span key={v}>{v}</span>)}
            </span>
          )}
        </div>
      </EdgeLabelRenderer>
    </>
  );
}

export const StreamEdge = memo(StreamEdgeView);
