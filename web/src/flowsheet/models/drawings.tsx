import type { Drawing, PortPos } from "../equipment";

const HOT = [9, 17, 25], COLD = [39, 47, 55];
const streamPorts = (): Record<string, PortPos> => Object.fromEntries([1, 2, 3].flatMap((n, i): [string, PortPos][] => [
  [`hot_${n}`, ["left", 8, HOT[i]]], [`hot_${n}_out`, ["right", 56, HOT[i]]],
  [`cold_${n}`, ["right", 56, COLD[i]]], [`cold_${n}_out`, ["left", 8, COLD[i]]],
]));

const COLUMN_PORTS: Record<string, PortPos> = { in: ["left", 22, 46], in2: ["left", 22, 14], in3: ["left", 22, 32], top: ["top", 32, 2], bottom: ["bottom", 32, 62] };
const tower = (p: Parameters<Drawing["body"]>[0]) => (
  <>
    <path d="M22 9 A10 7 0 0 1 42 9 V55 A10 7 0 0 1 22 55 Z" fill={p.paint("column")} />
    <path d="M22 14 H36 M28 20 H42 M22 26 H36 M28 32 H42 M22 38 H36 M28 44 H42 M22 50 H36" {...p.bold} />
  </>
);

/** New drawings of the models of D502; other models use the drawing of a related unit. */
export const DRAWINGS: Record<string, Drawing> = {
  stages: { ports: COLUMN_PORTS, body: (p) => <>{tower(p)}</> },
  reactive_stages: {
    ports: COLUMN_PORTS,
    body: (p) => (
      <>
        {tower(p)}
        <path d="M23 26 L29 38 M29 26 L35 38 M35 26 L41 38 M29 26 L23 38 M35 26 L29 38 M41 26 L35 38" {...p.thin} />
      </>
    ),
  },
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
  header: {
    ports: { in1: ["left", 6, 16], in2: ["left", 6, 32], in3: ["left", 6, 48], out1: ["right", 58, 16], out2: ["right", 58, 32], out3: ["right", 58, 48] },
    body: (p) => (
      <>
        {[16, 32, 48].map((y) => <path key={y} d={`M6 ${y} H28 M36 ${y} H58`} {...p.bold} />)}
        <rect x="27" y="6" width="10" height="52" rx="4" fill={p.paint("mixing")} />
        <path d="M44 13 V19 M44 29 V35 M44 45 V51" {...p.thin} />
      </>
    ),
  },
  trickle: {
    ports: { liquid_in: ["left", 16, 12], gas_in: ["right", 48, 12], vapor: ["right", 48, 48], liquid: ["bottom", 32, 62] },
    body: (p) => (
      <>
        <path d="M16 10 A16 7 0 0 1 48 10 V54 A16 7 0 0 1 16 54 Z" fill={p.paint("reactor")} />
        <path d="M16 20 H48 M16 42 H48" {...p.bold} />
        <path d="M16 42 L27 20 M22 42 L33 20 M28 42 L39 20 M34 42 L45 20 M40 42 L48 26 M16 30 L21 20" {...p.thin} />
        <path d="M24 13 V18 M32 13 V18 M40 13 V18" {...p.cold} />
      </>
    ),
  },
  sparged: {
    ports: { liquid_in: ["left", 14, 18], gas_in: ["left", 14, 52], vapor: ["top", 32, 4], liquid: ["right", 50, 46] },
    body: (p) => (
      <>
        <path d="M14 12 A18 8 0 0 1 50 12 V52 A18 8 0 0 1 14 52 Z" fill={p.paint("reactor")} />
        <path d="M14 24 H50 V52 A18 8 0 0 1 14 52 Z" {...p.liquid} />
        <path d="M14 52 H40" {...p.bold} />
        <path d="M22 46 V45 M30 42 V41 M38 46 V45 M26 36 V35 M34 34 V33 M42 38 V37 M30 29 V28" {...p.bold} />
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
