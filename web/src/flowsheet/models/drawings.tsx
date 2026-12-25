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
  membrane_module: {
    ports: { in: ["left", 4, 32], retentate: ["right", 60, 32], permeate: ["bottom", 32, 48] },
    body: (p) => (
      <>
        <path d="M10 18 H54 A6 14 0 0 1 54 46 H10 A6 14 0 0 1 10 18 Z" fill={p.paint("vessel")} />
        <path d="M10 42 L54 22" {...p.bold} strokeDasharray="4 3" />
        <path d="M32 46 V48" {...p.bold} />
      </>
    ),
  },
  membrane_module_liquid: {
    ports: { in: ["left", 4, 32], concentrate: ["right", 60, 32], permeate: ["bottom", 32, 48] },
    body: (p) => (
      <>
        <path d="M10 18 H54 A6 14 0 0 1 54 46 H10 A6 14 0 0 1 10 18 Z" fill={p.paint("vessel")} />
        <path d="M10 42 L54 22 V44 H10 Z" {...p.liquid} />
        <path d="M10 42 L54 22" {...p.bold} strokeDasharray="4 3" />
        <path d="M32 46 V48" {...p.bold} />
      </>
    ),
  },
  adsorption_beds: {
    ports: { in: ["left", 4, 54], treated: ["right", 60, 10], regeneration_in: ["left", 4, 10], regeneration_out: ["right", 60, 54] },
    body: (p) => (
      <>
        {[10, 37].map((x) => (
          <g key={x}>
            <path d={`M${x} 18 A8.5 6 0 0 1 ${x + 17} 18 V46 A8.5 6 0 0 1 ${x} 46 Z`} fill={p.paint("vessel")} />
            <path d={`M${x} 23 H${x + 17} M${x} 42 H${x + 17}`} {...p.bold} />
            <path d={`M${x + 4} 28 V27 M${x + 9} 28 V27 M${x + 13} 28 V27 M${x + 6} 33 V32 M${x + 11} 33 V32 M${x + 4} 38 V37 M${x + 9} 38 V37 M${x + 13} 38 V37`} {...p.bold} />
          </g>
        ))}
        <path d="M4 54 H18.5 V51 M18.5 13 V7 H60 V10 M4 10 V4 H45.5 V13 M45.5 51 V54 H60" {...p.bold} />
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
  cyclone: {
    ports: { in: ["left", 13, 17], gas: ["top", 32, 3], dust: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M17 11 H47 V30 L36 56 H28 L17 30 Z" fill={p.paint("vessel")} />
        <path d="M27 11 V3 H37 V11 M13 13 H17 M13 21 H17 M28 56 V61 H36 V56" {...p.bold} />
        <path d="M17 30 H47 M27 11 V22 H37 V11 M22 27 L42 33 M25 37 L39 42" {...p.thin} />
      </>
    ),
  },
  bags: {
    ports: { in: ["left", 10, 36], gas: ["right", 54, 10], dust: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M10 5 H54 V42 L36 58 H28 L10 42 Z" fill={p.paint("vessel")} />
        <path d="M10 15 H54 M10 42 H54" {...p.thin} />
        <path d="M16 15 V34 A3 3 0 0 0 22 34 V15 M29 15 V34 A3 3 0 0 0 35 34 V15 M42 15 V34 A3 3 0 0 0 48 34 V15" {...p.bold} />
        <path d="M28 58 V61 H36 V58" {...p.bold} />
      </>
    ),
  },
  plates: {
    ports: { in: ["left", 4, 24], gas: ["right", 60, 24], dust: ["bottom", 32, 60] },
    body: (p) => (
      <>
        <path d="M4 18 L12 8 H52 L60 18 V30 L52 40 L36 56 H28 L12 40 L4 30 Z" fill={p.paint("vessel")} />
        <path d="M18 11 V37 M27 11 V37 M37 11 V37 M46 11 V37" {...p.bold} />
        <path d="M22.5 13 V35 M32 13 V35 M41.5 13 V35" {...p.hot} />
        <path d="M12 40 H52 M28 56 V60 H36 V56" {...p.thin} />
      </>
    ),
  },
  hydrocyclone: {
    ports: { in: ["left", 16, 18], overflow: ["right", 46, 6], underflow: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M21 12 H43 V25 L35 58 H29 L21 25 Z" fill={p.paint("vessel")} />
        <path d="M16 15 H21 M16 21 H21 M28 12 V6 H46 M36 12 V10 H46 M29 58 V61 H35 V58" {...p.bold} />
        <path d="M21 25 H43 M28 12 V21 H36 V12" {...p.thin} />
        <path d="M24 28 L39 32 M26 37 L37 41 M28 46 L35 49" {...p.cold} />
      </>
    ),
  },
  centrifuge: {
    ports: { in: ["left", 4, 32], centrate: ["right", 60, 22], cake: ["bottom", 46, 56] },
    body: (p) => (
      <>
        <rect x="10" y="12" width="44" height="40" rx="4" fill={p.paint("rotating", "flat")} />
        <path d="M4 32 H34 M54 22 H60 M46 52 V56" {...p.bold} />
        <path d="M16 18 H48 V46 H16 Z M16 25 H48 M16 39 H48" {...p.thin} />
        <path d="M24 32 L20 28 M24 32 L20 36 M34 32 L30 28 M34 32 L30 36" {...p.cold} />
      </>
    ),
  },
  thickener: {
    ports: { in: ["top", 32, 8], overflow: ["right", 60, 22], underflow: ["bottom", 32, 60] },
    body: (p) => (
      <>
        <path d="M6 16 H58 V36 L36 54 H28 L6 36 Z" fill={p.paint("vessel")} />
        <path d="M6 22 H58 V36 L36 54 H28 L6 36 Z" {...p.liquid} />
        <path d="M32 8 V46 M14 38 L32 46 L50 38 M28 54 V60 H36 V54 M58 22 H60" {...p.bold} />
        <path d="M26 13 V26 M38 13 V26" {...p.thin} />
      </>
    ),
  },
  washing: {
    ports: { in: ["left", 3, 16], wash_in: ["right", 61, 16], overflow: ["left", 3, 30], underflow: ["right", 61, 50] },
    body: (p) => (
      <>
        {[3, 23, 43].map((x) => (
          <g key={x}>
            <path d={`M${x} 12 H${x + 18} V32 L${x + 11} 42 H${x + 7} L${x} 32 Z`} fill={p.paint("vessel")} />
            <path d={`M${x} 18 H${x + 18} V32 L${x + 11} 42 H${x + 7} L${x} 32 Z`} {...p.liquid} />
            <path d={`M${x + 9} 9 V34`} {...p.thin} />
          </g>
        ))}
        <path d="M12 42 V50 H22 V24 M32 42 V50 H42 V24 M52 42 V50 H61" {...p.bold} />
      </>
    ),
  },
  crusher: {
    ports: { in: ["left", 8, 14], out: ["right", 56, 52] },
    body: (p) => (
      <>
        <path d="M8 8 H56 V24 L46 46 V56 H18 V46 L8 24 Z" fill={p.paint("rotating", "flat")} />
        <circle cx="23" cy="34" r="8" fill={p.paint("mixing", "ball")} />
        <circle cx="41" cy="34" r="8" fill={p.paint("mixing", "ball")} />
        <path d="M23 34 V28 M41 34 V28 M46 52 H56" {...p.bold} />
        <path d="M22 14 L26 11 L30 15 L27 19 L22 18 Z M34 13 L39 12 L41 17 L36 19 Z M30 50 H31 M34 53 H35 M27 53 H28" {...p.thin} />
      </>
    ),
  },
  mill: {
    ports: { in: ["left", 4, 30], out: ["right", 60, 30] },
    body: (p) => (
      <>
        <path d="M12 20 L16 12 H48 L52 20 V40 L48 48 H16 L12 40 Z" fill={p.paint("rotating", "flat")} />
        <path d="M4 30 H12 M52 30 H60 M20 48 V56 M44 48 V56 M15 56 H25 M39 56 H49" {...p.bold} />
        <path d="M16 12 V48 M48 12 V48" {...p.thin} />
        {[[22, 43], [29, 43], [36, 43], [42, 43], [25, 37], [32, 37], [38, 37]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r="3" fill={p.paint("mixing", "ball")} />)}
      </>
    ),
  },
  screen: {
    ports: { in: ["left", 6, 16], oversize: ["right", 58, 42], undersize: ["bottom", 24, 60] },
    body: (p) => (
      <>
        <path d="M6 10 L58 26 V50 L32 50 L28 56 H20 L16 50 L6 44 Z" fill={p.paint("mixing", "flat")} />
        <path d="M6 24 L58 40" {...p.bold} strokeDasharray="4 3" />
        <path d="M24 56 V60" {...p.bold} />
        <path d="M18 20 L22 18 L25 22 L20 24 Z M34 25 L38 24 L40 28 L36 30 Z M18 36 H19 M27 40 H28 M38 44 H39 M22 44 H23" {...p.thin} />
      </>
    ),
  },
  freeze_out: {
    ports: { in: ["left", 14, 26], vapor: ["top", 32, 4], liquid: ["right", 50, 38], frozen: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M14 14 A18 9 0 0 1 50 14 V40 L36 56 H28 L14 40 Z" fill={p.paint("vessel")} />
        <path d="M14 34 H50 V40 L36 56 H28 L14 40 Z" {...p.liquid} />
        <path d="M28 56 V61 H36 V56" {...p.bold} />
        <path d="M32 11 V29 M24.2 15.5 L39.8 24.5 M39.8 15.5 L24.2 24.5" {...p.cold} />
        <path d="M24 41 L27 44 L24 47 L21 44 Z M39 41 L42 44 L39 47 L36 44 Z M32 47 L35 50 L32 53 L29 50 Z" {...p.thin} />
      </>
    ),
  },
  crystallizer: {
    ports: { in: ["left", 12, 26], vapor: ["top", 32, 4], slurry: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M12 16 A20 10 0 0 1 52 16 V38 L36 56 H28 L12 38 Z" fill={p.paint("vessel")} />
        <path d="M12 22 H52 V38 L36 56 H28 L12 38 Z" {...p.liquid} />
        <path d="M32 6 V42 M24 42 H40 M28 56 V61 H36 V56" {...p.bold} />
        <path d="M20 30 L23 33 L20 36 L17 33 Z M43 28 L46 31 L43 34 L40 31 Z M25 46 L28 49 L25 52 Z" {...p.thin} />
      </>
    ),
  },
  brine_evaporator: {
    ports: { in: ["left", 12, 40], vapor: ["top", 32, 4], out: ["bottom", 32, 61] },
    body: (p) => (
      <>
        <path d="M18 14 A14 9 0 0 1 46 14 V40 L36 56 H28 L18 40 Z" fill={p.paint("vessel")} />
        <path d="M18 30 H46 V40 L36 56 H28 L18 40 Z" {...p.liquid} />
        <path d="M12 40 H18 M32 4 V6 M32 56 V61" {...p.bold} />
        <path d="M50 34 H22 V38 H42 V42 H24 V46 H50" {...p.hot} />
        <path d="M27 26 V20 M32 26 V17 M37 26 V20" {...p.thin} />
      </>
    ),
  },
  brine_crystallizer: {
    ports: { in: ["left", 6, 24], out: ["right", 58, 50] },
    body: (p) => (
      <>
        <path d="M12 12 H52 V44 L36 54 H28 L12 44 Z" fill={p.paint("vessel")} />
        <path d="M12 20 H52 V44 L36 54 H28 L12 44 Z" {...p.liquid} />
        <path d="M32 5 V40 M24 40 H40 M6 24 H12 M32 54 V58 H54 V50 H58" {...p.bold} />
        <path d="M19 32 L22 35 L19 38 L16 35 Z M45 27 L48 30 L45 33 L42 30 Z M25 45 L28 48 L25 51 Z M39 44 L42 47 L39 50 Z" {...p.thin} />
      </>
    ),
  },
  rotary: {
    ports: { in: ["left", 4, 22], gas_in: ["right", 60, 24], solid: ["right", 60, 46], gas: ["left", 4, 40] },
    body: (p) => (
      <>
        <path d="M8 16 L56 24 V44 L8 36 Z" fill={p.paint("heat", "flat")} />
        <path d="M4 22 H8 M4 40 V34 H8 M56 26 H60 M56 42 H60 V46 M18 38 V48 M46 43 V50 M13 48 H23 M41 50 H51" {...p.bold} />
        <path d="M18 18 V38 M46 22 V42" {...p.thin} />
        <path d="M50 32 L16 26 M20 24 L16 26 L19 30" {...p.hot} />
      </>
    ),
  },
  belt: {
    ports: { in: ["left", 4, 30], gas_in: ["right", 60, 18], solid: ["right", 60, 42], gas: ["left", 4, 14] },
    body: (p) => (
      <>
        <rect x="6" y="8" width="52" height="44" rx="2" fill={p.paint("heat", "flat")} />
        <path d="M14 34 H50 M14 42 H50 M4 30 H12 M54 42 H60" {...p.bold} />
        <circle cx="14" cy="38" r="4" fill={p.paint("mixing", "ball")} />
        <circle cx="50" cy="38" r="4" fill={p.paint("mixing", "ball")} />
        <path d="M18 33 L21 29 L24 33 M28 33 L31 29 L34 33 M38 33 L41 29 L44 33" {...p.thin} />
        <path d="M52 18 H14 M18 15 L14 18 L18 21" {...p.hot} />
      </>
    ),
  },
  trays: {
    ports: { in: ["left", 8, 44], gas_in: ["left", 8, 18], solid: ["right", 56, 44], gas: ["right", 56, 18] },
    body: (p) => (
      <>
        <rect x="8" y="5" width="48" height="54" rx="2" fill={p.paint("heat", "flat")} />
        <path d="M16 18 H48 M16 30 H48 M16 42 H48 M16 53 H48" {...p.bold} />
        <path d="M19 17 L22 14 H42 L45 17 M19 29 L22 26 H42 L45 29 M19 41 L22 38 H42 L45 41 M19 52 L22 49 H42 L45 52" {...p.thin} />
        <path d="M12 22 H52 M12 34 H52" {...p.hot} />
      </>
    ),
  },
};
