import { corners, tapPath, valveSpots, type PidValve, type Point } from "./model";
import { ACTUATOR, BUBBLE, ValveBody } from "./symbols";

export interface PipePid {
  valves: PidValve[];
  /** Centres of the instruments that measure this pipe. */
  taps: { id: string; at: Point }[];
  /** Centres of the controllers that move a valve of this pipe. */
  signals: { id: string; valve: string; at: Point }[];
  selected: string | null;
  onSelect: (id: string) => void;
}

const LINE = { fill: "none", stroke: "var(--opd-text)" } as const;

/** Pipes that run left or up keep their valves upright; only a check valve shows the direction. */
export function turn(angle: number): { rotate: number; flip: boolean } {
  const a = ((Math.round(angle) % 360) + 360) % 360;
  return a >= 135 && a < 315 ? { rotate: a - 180, flip: true } : { rotate: a >= 315 ? a - 360 : a, flip: false };
}

const upright = (angle: number) => Math.abs(turn(angle).rotate) >= 45;

/** Valves, measuring points and signals of one pipe (T271). */
export function PipeItems({ path, label, pid }: { path: string; label: Point; pid: PipePid }) {
  const points = corners(path);
  const spots = valveSpots(points, pid.valves, [label]);
  return (
    <g data-testid="pipe-items">
      {pid.taps.map((tap) => <path key={tap.id} data-tap={tap.id} d={tapPath(points, tap.at, BUBBLE / 2)} {...LINE} strokeWidth={1} />)}
      {pid.signals.map(({ id, valve, at }) => {
        const spot = spots.get(valve);
        if (!spot) return null;
        const across = upright(spot.angle);
        const hand = at.x < spot.x ? -1 : 1;
        const top = spot.y - ACTUATOR;
        // With one corner to the end of the actuator, or to its side from a controller at the height of the pipe or below.
        const d = across ? `M${at.x} ${at.y} V${spot.y} H${spot.x + hand * ACTUATOR}`
          : at.y < top ? `M${at.x} ${at.y} H${spot.x} V${top}` : `M${at.x} ${at.y} V${spot.y - 18} H${spot.x + hand * 9}`;
        return <path key={id} data-signal={id} d={d} {...LINE} strokeWidth={1} strokeDasharray="5 3" />;
      })}
      {pid.valves.map((v) => {
        const { x, y, angle } = spots.get(v.id)!;
        const { rotate: pipe, flip } = turn(angle);
        const side = upright(angle);
        const controller = pid.signals.find((s) => s.valve === v.id);
        // In a pipe that runs up or down the actuator points to its controller, and the tag is on the other side.
        const left = side && !!controller && controller.at.x < x;
        const rotate = left ? pipe - 180 : pipe;
        const active = pid.selected === v.id;
        return (
          <g key={v.id} data-valve={v.id} role="img" aria-label={v.id} className="nopan" onClick={(e) => { e.stopPropagation(); pid.onSelect(v.id); }}
            style={{ cursor: "pointer", pointerEvents: "all", color: active ? "var(--opd-accent)" : "var(--opd-text)" }} transform={`translate(${x} ${y})`}>
            <rect x={-14} y={-24} width={28} height={34} fill="none" transform={`rotate(${rotate})`} />
            <g transform={`rotate(${rotate})${flip && v.type === "check" ? " scale(-1 1)" : ""}`}><ValveBody type={v.type} fail={v.fail} /></g>
            <text x={side ? (left ? 11 : -11) : 0} y={side ? 3 : 18} textAnchor={side ? (left ? "start" : "end") : "middle"} fontSize={9} fontWeight={500} fill="currentColor">{v.id}</text>
          </g>
        );
      })}
    </g>
  );
}
