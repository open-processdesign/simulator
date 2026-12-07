import { memo } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { unitDef } from "./catalog";
import { UnitSymbol, handleOffset, symbolDef, type Side } from "./icons";
import type { UnitStatus } from "./useIssues";

export type NodeStatus = UnitStatus | "solved";
export type UnitNodeData = { unitType: string; label?: string; status: NodeStatus; symbol?: string };
export type UnitNodeType = Node<UnitNodeData, "unit">;

const STATUS_DOT: Record<NodeStatus, string> = {
  solved: "bg-ok",
  ok: "bg-surface ring-1 ring-ok",
  missing: "bg-warn",
  error: "bg-error",
  unknown: "bg-border-strong",
};

const POSITION: Record<Side, Position> = {
  left: Position.Left, right: Position.Right, top: Position.Top, bottom: Position.Bottom,
};

/** Spread handles evenly along one side (fallback for a unit type without a symbol). */
const offset = (index: number, count: number) => `${((index + 1) / (count + 1)) * 100}%`;

function UnitNodeView({ id, data, selected }: NodeProps<UnitNodeType>) {
  const { t } = useTranslation();
  const def = unitDef(data.unitType);
  const symbol = symbolDef(data.symbol ?? data.unitType);
  const inlets = def?.inlets ?? [];
  const outlets = def?.outlets ?? [];
  const statusText = t(`flowsheet.status.${data.status}`);
  // A pipe leaving the bottom would run through a label below, so it goes beside the symbol.
  const labelBeside = Object.values(symbol?.ports ?? {}).some(([side]) => side === "bottom");

  // Ports sit where the pipes connect physically on the symbol (T103).
  const handle = (port: string, type: "source" | "target", index: number, count: number) => {
    const pos = symbol?.ports[port];
    return (
      <Handle
        key={port}
        id={port}
        type={type}
        position={pos ? POSITION[pos[0]] : type === "target" ? Position.Left : Position.Right}
        style={pos ? handleOffset(pos) : { top: offset(index, count) }}
        className={cn("!size-2 !border-border-strong", type === "target" ? "!bg-surface" : "!bg-surface-muted")}
        title={t(`flowsheet.ports.${port}`)}
      />
    );
  };

  return (
    <div className="relative flex w-24 flex-col items-center gap-0.5 text-center">
      <div
        className={cn(
          "relative size-16 rounded-md",
          selected ? "text-accent ring-1 ring-accent/40" : "text-text",
        )}
      >
        <UnitSymbol type={data.symbol ?? data.unitType} stubs className="size-16" />
        <span
          role="img"
          aria-label={statusText}
          title={statusText}
          className={cn("absolute -right-1 -top-1 size-2 rounded-full", STATUS_DOT[data.status])}
        />
        {inlets.map((port, i) => handle(port, "target", i, inlets.length))}
        {outlets.map((port, i) => handle(port, "source", i, outlets.length))}
      </div>
      <div
        data-testid="unit-label"
        className={cn("flex flex-col", labelBeside && "absolute left-[calc(50%+2.25rem)] top-11 items-start whitespace-nowrap text-left")}
      >
        <span className="num text-xs font-medium leading-tight">{id}</span>
        {data.label && <span className="text-[11px] leading-tight text-muted">{data.label}</span>}
      </div>
    </div>
  );
}

export const UnitNode = memo(UnitNodeView);
