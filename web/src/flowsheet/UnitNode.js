import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { memo, useEffect } from "react";
import { Handle, Position, useUpdateNodeInternals, useViewport } from "@xyflow/react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { unitDef } from "./catalog";
import { SYMBOL_SIZE, UnitSymbol, handleOffset, symbolDef, symbolHeight } from "./icons";
import { useWorkspace } from "@/state/workspace";
import { tagScale } from "./StreamEdge";
export const STATUS_DOT = {
    solved: "bg-ok",
    ok: "bg-surface ring-1 ring-ok",
    missing: "bg-warn",
    error: "bg-error",
    unknown: "bg-border-strong",
};
const POSITION = {
    left: Position.Left, right: Position.Right, top: Position.Top, bottom: Position.Bottom,
};
/** Lines grow a little as the flowsheet is zoomed out, so outlines stay sharp. */
const lineScale = (zoom) => Math.min(1.7, Math.max(1, 0.85 / zoom));
/** Spread handles evenly along one side (fallback for a unit type without a symbol). */
const offset = (index, count) => `${((index + 1) / (count + 1)) * 100}%`;
function UnitNodeView({ id, data, selected }) {
    const { t } = useTranslation();
    const { names } = useWorkspace();
    const { zoom } = useViewport();
    const def = unitDef(data.unitType);
    const key = data.symbol ?? data.unitType;
    const symbol = symbolDef(key);
    const height = symbolHeight(key);
    const inlets = def?.inlets ?? [];
    const outlets = def?.outlets ?? [];
    // Pipes follow when another drawing has its ports elsewhere.
    const moved = useUpdateNodeInternals();
    useEffect(() => moved(id), [id, key, moved]);
    const statusText = t(`flowsheet.status.${data.status}`);
    // A pipe leaving the bottom would run through a label below, so it goes beside the symbol.
    const labelBeside = Object.values(symbol?.ports ?? {}).some(([side]) => side === "bottom");
    // Ports sit where the pipes connect physically on the symbol (T103).
    const handle = (port, type, index, count) => {
        const pos = symbol?.ports[port];
        return (_jsx(Handle, { id: port, type: type, position: pos ? POSITION[pos[0]] : type === "target" ? Position.Left : Position.Right, style: pos ? handleOffset(pos, height) : { top: offset(index, count) }, className: cn("!size-2 !border-border-strong", type === "target" ? "!bg-surface" : "!bg-surface-muted"), title: t(`flowsheet.ports.${port}`) }, port));
    };
    return (_jsxs("div", { className: "relative flex w-24 flex-col items-center gap-0.5 text-center", children: [_jsxs("div", { className: cn("relative w-16 rounded-sm", selected ? "text-accent outline-1 outline-offset-2 outline-dashed outline-accent" : "text-text"), style: { height: (height / SYMBOL_SIZE) * 64 }, children: [_jsx(UnitSymbol, { type: key, color: data.color, scale: lineScale(zoom), stubs: data.connected ?? true, className: "size-full" }), inlets.map((port, i) => handle(port, "target", i, inlets.length)), outlets.map((port, i) => handle(port, "source", i, outlets.length))] }), _jsxs("div", { "data-testid": "unit-label", className: cn("flex flex-col", labelBeside ? "absolute left-[calc(50%+1.75rem)] w-32 items-start text-left" : "items-center"), style: labelBeside ? { top: height - 16 } : undefined, children: [_jsxs("span", { className: cn("num whitespace-nowrap rounded-full border bg-surface px-1.5 text-[11px] font-medium leading-4", selected ? "border-accent" : "border-text/50"), style: { transform: `scale(${tagScale(zoom)})`, transformOrigin: labelBeside ? "left top" : "center top" }, children: [_jsx("span", { role: "img", "aria-label": statusText, title: statusText, className: cn("mr-1 inline-block size-[7px] rounded-full align-[1px]", STATUS_DOT[data.status]) }), id] }), names && zoom >= 0.55 && data.label && _jsx("span", { className: "text-[11px] leading-tight text-muted", children: data.label })] })] }));
}
export const UnitNode = memo(UnitNodeView);
