import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { memo } from "react";
import { BaseEdge, EdgeLabelRenderer, Position, getSmoothStepPath, useViewport } from "@xyflow/react";
import { cn } from "@/lib/utils";
/** Tags grow against the zoom, so a large flowsheet that is zoomed out can still be read. */
export const tagScale = (zoom) => Math.min(1.5, Math.max(1, 0.85 / zoom));
/** A stream: pipe, number in a square tag, and the values chosen in the command bar (T164). */
function StreamEdgeView({ id, data, selected, style, markerEnd, ...ends }) {
    const scale = tagScale(useViewport().zoom);
    const [path, x, y] = getSmoothStepPath({ ...ends, borderRadius: 3 });
    // The middle of an elbow pipe is its vertical run: the values go beside it, not on it.
    const vertical = ends.sourcePosition === Position.Right && ends.targetPosition === Position.Left
        && ends.targetX - ends.sourceX > 40 && Math.abs(ends.targetY - ends.sourceY) > 40;
    return (_jsxs(_Fragment, { children: [_jsx(BaseEdge, { id: id, path: path, style: style, markerEnd: markerEnd }), _jsx(EdgeLabelRenderer, { children: _jsxs("div", { className: "nodrag nopan pointer-events-auto absolute cursor-pointer", style: { transform: `translate(${x}px, ${y}px) scale(${scale})`, zIndex: selected ? 2 : 1 }, onClick: data?.onSelect, onDoubleClick: data?.onOpen, "data-stream": id, children: [_jsx("span", { className: cn("num absolute -translate-x-1/2 -translate-y-1/2 border bg-surface px-1 text-[10px] font-medium leading-[14px]", selected ? "border-accent text-accent" : "border-text/70 text-text"), children: id }), data && data.values.length > 0 && (_jsx("span", { "data-testid": `values-${id}`, className: cn("num absolute flex flex-col whitespace-nowrap bg-bg/85 px-0.5 text-[9px] leading-[11px] text-muted", vertical ? "left-1 top-2" : "top-2 -translate-x-1/2 text-center"), children: data.values.map((v) => _jsx("span", { children: v }, v)) }))] }) })] }));
}
export const StreamEdge = memo(StreamEdgeView);
