import { memo } from "react";
import type { Node, NodeProps } from "@xyflow/react";
import { cn } from "@/lib/utils";
import { BUBBLE, Bubble, ReliefValve } from "./symbols";
import { isRelief, type Instrument } from "./model";

export type InstrumentNodeType = Node<{ instrument: Instrument; value?: string }, "instrument">;
/** Unit ids have no colon, so the two kinds of node never clash. */
export const NODE_PREFIX = "pid:";

function InstrumentNodeView({ data: { instrument: i, value }, selected }: NodeProps<InstrumentNodeType>) {
  return (
    <div data-instrument={i.id} role="img" aria-label={i.id} title={i.id} className={cn("relative cursor-pointer", selected ? "text-accent-strong" : "text-text")}
      style={{ width: BUBBLE, height: BUBBLE }}>
      {isRelief(i) ? <ReliefValve /> : <Bubble letters={i.variable + i.function} number={i.number} place={i.place} shared={i.shared} />}
      {(value || isRelief(i)) && (
        <span className={cn("num pointer-events-none absolute whitespace-nowrap bg-bg/85 px-0.5 text-[9px] leading-[11px]",
          isRelief(i) ? "left-9 -top-1 font-medium" : "bottom-full left-1/2 mb-0.5 -translate-x-1/2 text-muted")}>{isRelief(i) ? i.id : value}</span>
      )}
    </div>
  );
}

export const InstrumentNode = memo(InstrumentNodeView);
