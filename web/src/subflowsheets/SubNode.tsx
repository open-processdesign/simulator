import { memo, useEffect } from "react";
import { Handle, Position, useUpdateNodeInternals, useViewport, type Node, type NodeProps } from "@xyflow/react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { tagScale } from "@/flowsheet/StreamEdge";
import { STATUS_DOT, type NodeStatus } from "@/flowsheet/UnitNode";
import { SUB_WIDTH, portTop, subHeight, type OpenPort, type Subflowsheet } from "./model";

export type SubNodeType = Node<{ sub: Subflowsheet; ports: OpenPort[]; count: number; status: NodeStatus }, "sub">;
/** The other end of a stream that leaves this sheet. */
export type OutsideNodeType = Node<{ unit: string; side: "in" | "out" }, "outside">;
/** Unit ids have no colon, so the kinds of node never clash. */
export const SUB_PREFIX = "sub:";
export const OUTSIDE_PREFIX = "outside:";
export const OUTSIDE = { width: 88, height: 24 };

/** A subflowsheet as one block (T275): inlets at the left, outlets at the right. */
function SubNodeView({ id, data: { sub, ports, count, status }, selected }: NodeProps<SubNodeType>) {
  const { t } = useTranslation();
  const { zoom } = useViewport();
  const height = subHeight(ports);
  const moved = useUpdateNodeInternals();
  const key = ports.map((p) => p.unit + p.port + p.side).join();
  useEffect(() => moved(id), [id, key, moved]);
  const statusText = t(`flowsheet.status.${status}`);
  return (
    <div className={cn("relative rounded-md border-2 bg-surface", selected ? "border-accent" : "border-text/70")} style={{ width: SUB_WIDTH, height }}>
      {/* The inner line tells it from equipment: this one opens. */}
      <div className="pointer-events-none absolute inset-[3px] flex flex-col items-center justify-center gap-0.5 rounded-sm border border-border-strong px-3 text-center">
        <span className="line-clamp-2 break-words text-xs font-medium leading-tight">{sub.name}</span>
        <span className="text-[10px] text-muted">{t("menu.units", { n: count })}</span>
      </div>
      {(["in", "out"] as const).flatMap((side) => ports.filter((p) => p.side === side).map((p, n) => {
        const top = portTop(ports, side, n), name = p.name ?? `${p.unit} · ${t(`flowsheet.ports.${p.port}`)}`;
        return [
          <Handle key={`${p.unit}:${p.port}`} id={`${p.unit}:${p.port}`} type={side === "in" ? "target" : "source"} position={side === "in" ? Position.Left : Position.Right}
            title={name} style={{ top }} className={cn("!size-2 !border-border-strong", side === "in" ? "!bg-surface" : "!bg-surface-muted")} />,
          p.name && <span key={`${p.unit}:${p.port}:name`} style={{ top: top - 15 }}
            className={cn("pointer-events-none absolute whitespace-nowrap text-[9px] leading-3 text-muted", side === "in" ? "right-full mr-1.5" : "left-full ml-1.5")}>{p.name}</span>,
        ];
      }))}
      <div className="absolute inset-x-0 top-full flex justify-center pt-0.5">
        <span className={cn("num whitespace-nowrap rounded-full border bg-surface px-1.5 text-[11px] font-medium leading-4", selected ? "border-accent" : "border-text/50")}
          style={{ transform: `scale(${tagScale(zoom)})`, transformOrigin: "center top" }}>
          <span role="img" aria-label={statusText} title={statusText} className={cn("mr-1 inline-block size-[7px] rounded-full align-[1px]", STATUS_DOT[status])} />{sub.id}
        </span>
      </div>
    </div>
  );
}
export const SubNode = memo(SubNodeView);

/** Where a stream enters or leaves the open subflowsheet, with the unit at its other end. */
function OutsideNodeView({ data: { unit, side } }: NodeProps<OutsideNodeType>) {
  const { t } = useTranslation();
  const { width: w, height: h } = OUTSIDE;
  return (
    <div className="relative text-text" style={{ width: w, height: h }} title={t(side === "in" ? "sub.from_unit" : "sub.to_unit", { id: unit })}>
      <svg aria-hidden width={w} height={h} className="absolute inset-0 overflow-visible">
        <path d={`M0.5 0.5H${w - 10}L${w - 0.5} ${h / 2}L${w - 10} ${h - 0.5}H0.5Z`} fill="var(--opd-surface-muted)" stroke="var(--opd-border-strong)" />
      </svg>
      <span className="num absolute inset-y-0 left-0 right-2 truncate px-1 text-center text-[11px] leading-6">{unit}</span>
      <Handle id="p" type={side === "in" ? "source" : "target"} position={side === "in" ? Position.Right : Position.Left} isConnectable={false} className="!size-1 !border-0 !bg-transparent" />
    </div>
  );
}
export const OutsideNode = memo(OutsideNodeView);
