import { memo } from "react";
import { BaseEdge, EdgeLabelRenderer, Position, getSmoothStepPath, useViewport, type Edge, type EdgeProps } from "@xyflow/react";
import { cn } from "@/lib/utils";
import { PipeItems, type PipePid } from "@/pid/PipeItems";

export type StreamEdgeData = { values: string[]; onSelect: () => void; onOpen: () => void; pid?: PipePid };
export type StreamEdgeType = Edge<StreamEdgeData, "stream">;

/** Tags grow against the zoom, so a large flowsheet that is zoomed out can still be read. */
export const tagScale = (zoom: number) => Math.min(1.5, Math.max(1, 0.85 / zoom));

/** A stream: pipe, number in a square tag, and the values chosen in the command bar (T164). */
function StreamEdgeView({ id, data, selected, style, markerEnd, ...ends }: EdgeProps<StreamEdgeType>) {
  const scale = tagScale(useViewport().zoom);
  const [path, x, y] = getSmoothStepPath({ ...ends, borderRadius: 3 });
  // The middle of an elbow pipe is its vertical run: the values go beside it, not on it.
  const vertical = ends.sourcePosition === Position.Right && ends.targetPosition === Position.Left
    && ends.targetX - ends.sourceX > 40 && Math.abs(ends.targetY - ends.sourceY) > 40;
  return (
    <>
      <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} />
      {data?.pid && <PipeItems path={getSmoothStepPath({ ...ends, borderRadius: 0 })[0]} label={{ x, y }} pid={data.pid} />}
      <EdgeLabelRenderer>
        <div className="nodrag nopan pointer-events-auto absolute cursor-pointer"
          style={{ transform: `translate(${x}px, ${y}px) scale(${scale})`, zIndex: selected ? 2 : 1 }} onClick={data?.onSelect} onDoubleClick={data?.onOpen}
          data-stream={id}>
          <span className={cn("num absolute -translate-x-1/2 -translate-y-1/2 border bg-surface px-1 text-[10px] font-medium leading-[14px]",
            selected ? "border-accent text-accent" : "border-text/70 text-text")}>{id}</span>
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
