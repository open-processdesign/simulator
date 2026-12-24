import type { Drawing, PortPos } from "../equipment";

const HOT = [9, 17, 25], COLD = [39, 47, 55];
const streamPorts = (): Record<string, PortPos> => Object.fromEntries([1, 2, 3].flatMap((n, i): [string, PortPos][] => [
  [`hot_${n}`, ["left", 8, HOT[i]]], [`hot_${n}_out`, ["right", 56, HOT[i]]],
  [`cold_${n}`, ["right", 56, COLD[i]]], [`cold_${n}_out`, ["left", 8, COLD[i]]],
]));

/** New drawings of the models of D502; other models use the drawing of a related unit. */
export const DRAWINGS: Record<string, Drawing> = {
  cold_box: {
    ports: streamPorts(),
    body: (p) => (
      <>
        <rect x="8" y="3" width="48" height="58" rx="2" fill={p.paint("heat", "flat")} />
        <path d={HOT.map((y) => `M8 ${y} H56`).join(" ")} {...p.hot} />
        <path d={COLD.map((y) => `M56 ${y} H8`).join(" ")} {...p.cold} />
        <path d="M20 3 V61 M32 3 V61 M44 3 V61" {...p.thin} />
      </>
    ),
  },
  effects: {
    ports: { in: ["left", 4, 32], vapor: ["right", 60, 14], condensate: ["right", 60, 32], concentrate: ["right", 60, 50] },
    body: (p) => (
      <>
        {[4, 24, 44].map((x) => (
          <g key={x}>
            <path d={`M${x} 16 A8 8 0 0 1 ${x + 16} 16 V48 A8 8 0 0 1 ${x} 48 Z`} fill={p.paint("vessel")} />
            <path d={`M${x} 34 H${x + 16} V48 A8 8 0 0 1 ${x} 48 Z`} {...p.liquid} />
            <path d={`M${x + 4} 36 V47 M${x + 8} 36 V47 M${x + 12} 36 V47`} {...p.thin} />
          </g>
        ))}
        <path d="M12 8 V4 H22 V41 H24 M32 8 V4 H42 V41 H44" {...p.bold} />
      </>
    ),
  },
};
