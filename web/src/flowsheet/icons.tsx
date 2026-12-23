/**
 * Equipment symbols (T167, D067): our own shaded drawings in the familiar equipment shapes, drawn
 * for this project (no artwork copied or traced from other products). A symbol sits in a box 64
 * wide and 64 high (columns are taller); every port has a nozzle point on the outline, and a short
 * pipe stub runs from the nozzle to the edge of the box, where the canvas handle sits.
 *
 * Colour says the equipment family (column, vessel, reactor, heat, rotating, mixing). Outlines use
 * `currentColor`, so the caller decides (soft black, or accent when selected). Shading comes from
 * gradients built from a `Shades` table: design tokens in the app, fixed values in the report.
 */
import { useId, type ReactNode } from "react";
import type { Category } from "./catalog";

export type Side = "left" | "right" | "top" | "bottom";
/** Port side and nozzle point (x, y) in the symbol box. */
export type PortPos = readonly [Side, number, number];

export const SYMBOL_SIZE = 64;
export const COLUMN_HEIGHT = 112;

export const FAMILIES = ["column", "vessel", "reactor", "heat", "rotating", "mixing", "feed", "product"] as const;
export type Family = (typeof FAMILIES)[number];
/** Shadow, body and highlight of each family. */
export type Shades = Record<Family, readonly [string, string, string]>;

/** Colours used in the app: design tokens. */
export const TOKEN_SHADES = Object.fromEntries(FAMILIES.map((f) =>
  [f, [1, 2, 3].map((n) => `var(--opd-eq-${f}-${n})`)])) as unknown as Shades;

/** How a surface is lit: upright cylinder, lying cylinder, or ball. */
type Form = "up" | "flat" | "ball";
/** Returns the fill for a family and form; the gradients are defined once per drawing. */
export type Paint = (family: Family, form?: Form) => string;

interface SymbolDef {
  body: (paint: Paint) => ReactNode;
  ports: Record<string, PortPos>;
  height?: number;
}

const THIN = { strokeWidth: 0.9, strokeOpacity: 0.55, fill: "none" } as const;

/** Upright vessel with dished heads; the arcs are the weld seams. */
function upright(fill: string, x1: number, x2: number, y1: number, y2: number, head: number) {
  const r = (x2 - x1) / 2;
  return (
    <>
      <path d={`M${x1} ${y1 + head} A${r} ${head} 0 0 1 ${x2} ${y1 + head} V${y2 - head} A${r} ${head} 0 0 1 ${x1} ${y2 - head} Z`} fill={fill} />
      <path d={`M${x1} ${y1 + head} A${r} 2.5 0 0 0 ${x2} ${y1 + head} M${x1} ${y2 - head} A${r} 2.5 0 0 0 ${x2} ${y2 - head}`} {...THIN} />
    </>
  );
}

/** Lying drum with dished heads. */
function lying(fill: string, x1: number, x2: number, y1: number, y2: number, head: number) {
  const r = (y2 - y1) / 2;
  return (
    <>
      <path d={`M${x1 + head} ${y1} H${x2 - head} A${head} ${r} 0 0 1 ${x2 - head} ${y2} H${x1 + head} A${head} ${r} 0 0 1 ${x1 + head} ${y1} Z`} fill={fill} />
      <path d={`M${x1 + head} ${y1} A2.5 ${r} 0 0 1 ${x1 + head} ${y2} M${x2 - head} ${y1} A2.5 ${r} 0 0 1 ${x2 - head} ${y2}`} {...THIN} />
    </>
  );
}

const level = (d: string) => <path d={d} strokeWidth={1} strokeOpacity={0.7} strokeDasharray="3 2" fill="none" />;

/** Reactor vessel: x 16–48, y 5–59. */
const reactorVessel = (paint: Paint) => upright(paint("reactor"), 16, 48, 5, 59, 8);
const REACTOR_PORTS: Record<string, PortPos> = { in: ["left", 16, 18], out: ["right", 48, 46] };

/** Drum for liquid–liquid splits: x 7–57, y 18–44. */
const DRUM_PORTS = { in: ["left", 7, 31], light_liquid: ["right", 57, 31], heavy_liquid: ["bottom", 32, 52] } as const;
function settler(paint: Paint) {
  return (
    <>
      <path d="M27 42 H37 V49 A5 3 0 0 1 27 49 Z" fill={paint("vessel")} />
      {lying(paint("vessel", "flat"), 7, 57, 18, 44, 7)}
      <path d="M44 44 V29" fill="none" strokeWidth={1.2} />
      {level("M9 36 H44")}
    </>
  );
}

/** Contact column: x 21–43, y 5–91, two packed beds. */
const CONTACT_HEIGHT = 96;
const contactColumn = (paint: Paint) => (
  <>
    {upright(paint("column"), 21, 43, 5, 91, 7)}
    <path d="M21 26 H43 M21 44 H43 M21 52 H43 M21 70 H43" {...THIN} strokeOpacity={0.8} />
    <path d="M21 26 L43 44 M43 26 L21 44 M21 52 L43 70 M43 52 L21 70" {...THIN} />
  </>
);

/**
 * Column with its condenser, reflux drum and reboiler (T103b): shell x 13–33, y 9–103. Every
 * column the engines solve has a condenser and a reboiler, so they are part of the symbol.
 */
const COLUMN_PORTS: Record<string, PortPos> = {
  in: ["left", 13, 56], distillate: ["right", 58, 30], bottoms: ["right", 53, 96],
};
/** The rigorous column also takes two extra feeds (T115B) and two side draws (T115C). */
const RIGOROUS_COLUMN_PORTS: Record<string, PortPos> = {
  ...COLUMN_PORTS, in2: ["left", 13, 38], in3: ["left", 13, 74],
  liquid_side_draw: ["right", 33, 70], vapor_side_draw: ["right", 33, 48],
};

function column({ trays, partial = false, thermosiphon = false }: { trays: boolean; partial?: boolean; thermosiphon?: boolean }) {
  return (paint: Paint) => (
    <>
      <path d="M23 9 V4 H46 V7 M46 19 V25 M39 30 H33" fill="none" strokeWidth={1.2} />
      {upright(paint("column"), 13, 33, 9, 103, 6)}
      {trays
        ? <path d={Array.from({ length: 11 }, (_, i) => `M${i % 2 ? 18 : 13} ${23 + i * 6.6} H${i % 2 ? 33 : 28}`).join(" ")} {...THIN} strokeOpacity={0.75} />
        : <path d="M23 20 V92" {...THIN} strokeDasharray="4 3" />}
      <circle cx="46" cy="13" r="6" fill={paint("heat", "ball")} />
      <path d="M41.5 17.5 L51 8 M47.5 8 H51 V11.5" fill="none" strokeWidth={1.2} />
      {lying(paint("vessel", "flat"), 38, 58, 25, 35, 3)}
      {partial && <path data-part="vapour-outlet" d="M51 25 V21 H61 V30" fill="none" strokeWidth={1.2} />}
      {thermosiphon ? (
        <g data-part="thermosiphon">
          <path d="M23 103 V109 H47 V106 M47 86 V82 H33 M33 92 H38 V96 H53" fill="none" strokeWidth={1.2} />
          <rect x="43" y="86" width="8" height="20" rx="2" fill={paint("heat")} />
          <path d="M47 102 V90 M45 92.5 L47 90 L49 92.5" fill="none" strokeWidth={1.1} />
        </g>
      ) : (
        <>
          <path d="M23 103 V109 H46 V103 M46 89 V84 H33" fill="none" strokeWidth={1.2} />
          <circle cx="46" cy="96" r="7" fill={paint("heat", "ball")} />
          <path d="M41 101 L51 91 M47.5 91 H51 V94.5" fill="none" strokeWidth={1.2} />
        </>
      )}
    </>
  );
}

/** Round exchanger with the heat arrow through it: up and red for heating, down and blue for cooling. */
const roundExchanger = (cooling: boolean) => (paint: Paint) => (
  <>
    <circle cx="32" cy="32" r="18" fill={paint("heat", "ball")} />
    <path d="M21 36 L26 27 L32 37 L38 27 L43 36" fill="none" strokeWidth={1.3} />
    <path data-part={cooling ? "heat-out" : "heat-in"} style={{ stroke: cooling ? "var(--opd-eq-cold, #2F6E9E)" : "var(--opd-eq-hot, #B4381F)" }}
      d={cooling ? "M50 10 L13 51 M13 44 V51 H20" : "M14 54 L51 13 M44 13 H51 V20"} fill="none" strokeWidth={2} />
  </>
);
const ROUND_PORTS: Record<string, PortPos> = { in: ["left", 14, 32], out: ["right", 50, 32] };

const compressorBody = (paint: Paint) => (
  <>
    <path d="M8 32 H56" fill="none" strokeWidth={2.5} strokeOpacity={0.6} />
    <polygon points="14,10 50,22 50,42 14,54" fill={paint("rotating", "flat")} />
  </>
);
const ROTATING_PORTS: Record<string, PortPos> = { in: ["left", 14, 32], out: ["right", 50, 32] };

export const SYMBOLS: Record<string, SymbolDef> = {
  feed: {
    body: (paint) => <polygon points="4,24 36,24 36,16 58,32 36,48 36,40 4,40" fill={paint("feed", "flat")} />,
    ports: { out: ["right", 58, 32] },
  },
  product: {
    body: (paint) => <polygon points="6,24 38,24 38,16 60,32 38,48 38,40 6,40" fill={paint("product", "flat")} />,
    ports: { in: ["left", 6, 32] },
  },
  mixer: {
    body: (paint) => (
      <>
        <polygon points="12,8 52,32 12,56" fill={paint("mixing", "flat")} />
        <path d="M18 20 L36 32 L18 44 M18 32 H36" {...THIN} />
      </>
    ),
    ports: { in1: ["left", 12, 16], in2: ["left", 12, 32], in3: ["left", 12, 48], out: ["right", 52, 32] },
  },
  splitter: {
    body: (paint) => (
      <>
        <polygon points="12,32 52,8 52,56" fill={paint("mixing", "flat")} />
        <path d="M46 20 L28 32 L46 44 M28 32 H46" {...THIN} />
      </>
    ),
    ports: { in: ["left", 12, 32], out1: ["right", 52, 16], out2: ["right", 52, 32], out3: ["right", 52, 48] },
  },
  flash: {
    body: (paint) => <>{upright(paint("vessel"), 17, 47, 5, 59, 8)}{level("M17 40 H47")}</>,
    ports: { in: ["left", 17, 28], vapor: ["top", 32, 5], liquid: ["bottom", 32, 59] },
  },
  decanter: { body: settler, ports: DRUM_PORTS },
  three_phase_flash: {
    body: (paint) => <>{settler(paint)}{level("M9 28 H55")}</>,
    ports: { ...DRUM_PORTS, vapor: ["top", 32, 18] },
  },
  absorber: {
    body: contactColumn, height: CONTACT_HEIGHT,
    ports: { liquid_in: ["left", 21, 18], gas_in: ["left", 21, 78], vapor: ["top", 32, 5], liquid: ["bottom", 32, 91] },
  },
  stripper: {
    body: contactColumn, height: CONTACT_HEIGHT,
    ports: { liquid_in: ["left", 21, 18], gas_in: ["left", 21, 78], vapor: ["top", 32, 5], liquid: ["bottom", 32, 91] },
  },
  liquid_liquid_extractor: {
    // Two liquids: droplets between the plates instead of packing.
    body: (paint) => (
      <>
        {upright(paint("column"), 21, 43, 5, 91, 7)}
        <path d="M21 28 H37 M27 40 H43 M21 52 H37 M27 64 H43" {...THIN} strokeOpacity={0.8} />
        {[[27, 34], [36, 34], [30, 46], [39, 46], [26, 58], [35, 58]].map(([x, y]) =>
          <ellipse key={`${x}-${y}`} cx={x} cy={y} rx="1.6" ry="1.6" {...THIN} strokeOpacity={0.8} />)}
      </>
    ),
    height: CONTACT_HEIGHT,
    ports: { heavy_liquid_in: ["left", 21, 18], light_liquid_in: ["left", 21, 78],
      light_liquid: ["top", 32, 5], heavy_liquid: ["bottom", 32, 91] },
  },
  heater: { body: roundExchanger(false), ports: ROUND_PORTS },
  heat_exchanger: {
    // Shell-and-tube: shell side (hot) top to bottom, tube side (cold) left to right.
    body: (paint) => (
      <>
        {lying(paint("heat", "flat"), 6, 58, 20, 44, 6)}
        <path d="M15 18 V46 M49 18 V46" strokeWidth={2.4} fill="none" />
        <path d="M15 27 H49 M15 32 H49 M15 37 H49" {...THIN} strokeOpacity={0.8} />
        <path d="M24 20 V34 M32 44 V30 M40 20 V34" {...THIN} strokeOpacity={0.8} />
      </>
    ),
    ports: { hot_in: ["top", 21, 20], cold_in: ["left", 6, 32], hot_out: ["bottom", 43, 44], cold_out: ["right", 58, 32] },
  },
  valve: {
    body: (paint) => (
      <>
        <path d="M32 32 V20" fill="none" strokeWidth={2} />
        <path d="M22 20 A10 9 0 0 1 42 20 Z" fill={paint("rotating")} />
        <polygon points="11,20 32,32 11,44" fill={paint("rotating", "flat")} />
        <polygon points="53,20 32,32 53,44" fill={paint("rotating", "flat")} />
      </>
    ),
    ports: { in: ["left", 11, 32], out: ["right", 53, 32] },
  },
  pump: {
    // Centrifugal pump: base, tangential discharge at the top, casing with its suction eye.
    body: (paint) => (
      <>
        <path d="M21 48 L14 59 H48 L41 48 Z" fill={paint("rotating", "flat")} />
        <path d="M31 17 H54 V27 H38" fill={paint("rotating", "flat")} />
        <circle cx="31" cy="35" r="18" fill={paint("rotating", "ball")} />
        <circle cx="31" cy="35" r="6" {...THIN} strokeOpacity={0.9} />
      </>
    ),
    ports: { in: ["left", 13, 35], out: ["right", 54, 22] },
  },
  compressor: { body: compressorBody, ports: ROTATING_PORTS },
  polytropic_compressor: {
    body: (paint) => <>{compressorBody(paint)}<path d="M26 14 V50 M38 18 V46" {...THIN} strokeOpacity={0.85} /></>,
    ports: ROTATING_PORTS,
  },
  expander: {
    // Gas expands, so the casing opens towards the outlet.
    body: (paint) => (
      <>
        <path d="M8 32 H56" fill="none" strokeWidth={2.5} strokeOpacity={0.6} />
        <polygon points="14,22 50,10 50,54 14,42" fill={paint("rotating", "flat")} />
      </>
    ),
    ports: ROTATING_PORTS,
  },
  multistage_compressor: {
    // Two casings with the intercooler between them.
    body: (paint) => (
      <>
        <path d="M8 38 H56 M23 27 V12 H26 M38 12 H41 V24" fill="none" strokeWidth={1.4} />
        <polygon points="8,20 28,28 28,48 8,56" fill={paint("rotating", "flat")} />
        <polygon points="36,22 56,28 56,48 36,54" fill={paint("rotating", "flat")} />
        <circle cx="32" cy="12" r="6" fill={paint("heat", "ball")} />
      </>
    ),
    ports: { in: ["left", 8, 38], out: ["right", 56, 38] },
  },
  pipe: {
    body: (paint) => (
      <>
        <rect x="10" y="26" width="44" height="12" fill={paint("mixing", "flat")} />
        <path d="M10 22 V42 M54 22 V42" strokeWidth={3} fill="none" />
      </>
    ),
    ports: { in: ["left", 10, 32], out: ["right", 54, 32] },
  },
  conversion_reactor: {
    // Fixed bed (crossed lines).
    body: (paint) => <>{reactorVessel(paint)}<path d="M16 21 H48 M16 43 H48 M16 21 L48 43 M48 21 L16 43" {...THIN} strokeOpacity={0.8} /></>,
    ports: REACTOR_PORTS,
  },
  equilibrium_reactor: {
    body: (paint) => <>{reactorVessel(paint)}<path d="M23 29 H41 L36 24 M41 35 H23 L28 40" fill="none" strokeWidth={1.7} /></>,
    ports: REACTOR_PORTS,
  },
  gibbs_reactor: {
    // Minimum of the Gibbs energy curve.
    body: (paint) => (
      <>
        {reactorVessel(paint)}
        <path d="M22 23 C26 46 38 46 42 23" fill="none" strokeWidth={1.7} />
        <ellipse cx="32" cy="40" rx="2.2" ry="2.2" fill="currentColor" stroke="none" />
      </>
    ),
    ports: REACTOR_PORTS,
  },
  cstr: {
    // Stirred tank: motor, shaft and impeller.
    body: (paint) => (
      <>
        <rect x="26" y="1" width="12" height="7" rx="1.5" fill={paint("mixing")} />
        {upright(paint("reactor"), 14, 50, 11, 59, 7)}
        <path d="M32 8 V44" fill="none" strokeWidth={1.7} />
        <path d="M22 41 L32 44 L42 41 V47 L32 44 L22 47 Z" fill={paint("mixing", "flat")} strokeWidth={1.1} />
        {level("M14 26 H50")}
      </>
    ),
    ports: { in: ["left", 14, 21], out: ["right", 50, 48] },
  },
  pfr: {
    // Tube with packing.
    body: (paint) => (
      <>
        {lying(paint("reactor", "flat"), 5, 59, 21, 43, 5)}
        <path d="M16 21 L24 43 M24 21 L32 43 M32 21 L40 43 M40 21 L48 43" {...THIN} strokeOpacity={0.8} />
      </>
    ),
    ports: { in: ["left", 5, 32], out: ["right", 59, 32] },
  },
  // The shortcut model has no trays to draw: a dashed centre line instead.
  shortcut_column: { body: column({ trays: false }), ports: COLUMN_PORTS, height: COLUMN_HEIGHT },
  distillation_column: { body: column({ trays: true }), ports: RIGOROUS_COLUMN_PORTS, height: COLUMN_HEIGHT },
};

/**
 * Symbol variants (T103b), keyed `type.variant`, chosen from the unit's own data by
 * `symbolKey`. Keep port coordinates stable when a unit changes variant.
 */
export const VARIANTS: Record<string, SymbolDef> = {
  "distillation_column.partial": { ...SYMBOLS.distillation_column, body: column({ trays: true, partial: true }) },
  "distillation_column.thermosiphon": { ...SYMBOLS.distillation_column, body: column({ trays: true, thermosiphon: true }) },
  "distillation_column.partial_thermosiphon": { ...SYMBOLS.distillation_column, body: column({ trays: true, partial: true, thermosiphon: true }) },
  // A heater that removes heat: the same exchanger with the heat arrow leaving it.
  "heater.cooler": { body: roundExchanger(true), ports: ROUND_PORTS },
};

/** The symbol to draw for a unit: a variant when its specs or last results call for one. */
export function symbolKey(unit: { type: string; specs?: Record<string, { value: number; unit?: string }>;
  options?: Record<string, unknown> },
  results?: Record<string, { value: number }>): string {
  if (unit.type === "heater") {
    const duty = unit.specs?.duty?.value ?? results?.duty?.value;
    if (duty !== undefined && duty < 0) return "heater.cooler";
  }
  if (unit.type === "distillation_column") {
    const partial = unit.options?.condenser_type === "partial";
    const thermosiphon = unit.options?.reboiler_type === "thermosiphon";
    if (partial && thermosiphon) return "distillation_column.partial_thermosiphon";
    if (partial) return "distillation_column.partial";
    if (thermosiphon) return "distillation_column.thermosiphon";
  }
  return unit.type;
}

export function symbolDef(key: string): SymbolDef | undefined {
  return SYMBOLS[key] ?? VARIANTS[key];
}

/** Height of the symbol box; every symbol is `SYMBOL_SIZE` wide. */
export const symbolHeight = (key: string) => symbolDef(key)?.height ?? SYMBOL_SIZE;

/** Where the handle sits on the box edge, as CSS percentages. */
export function handleOffset([side, x, y]: PortPos, height = SYMBOL_SIZE): { top?: string; left?: string } {
  return side === "left" || side === "right" ? { top: `${(y / height) * 100}%` } : { left: `${(x / SYMBOL_SIZE) * 100}%` };
}

/** Pipe stub from the nozzle to the box edge. */
function stub([side, x, y]: PortPos, height: number): string {
  switch (side) {
    case "left": return `M0 ${y} H${x}`;
    case "right": return `M${x} ${y} H${SYMBOL_SIZE}`;
    case "top": return `M${x} 0 V${y}`;
    case "bottom": return `M${x} ${y} V${height}`;
  }
}

/** Gradient geometry: upright cylinders are lit from the left, lying ones from above. */
const FORMS: Record<Form, { x2: number; y2: number }> = { up: { x2: 1, y2: 0 }, flat: { x2: 0, y2: 1 }, ball: { x2: 0, y2: 0 } };

/** The inside of a symbol with its gradients; `id` must be unique in the document. */
export function SymbolBody({ type, id, shades = TOKEN_SHADES, stubs = false }: { type: string; id: string; shades?: Shades; stubs?: boolean | string[] }) {
  const def = symbolDef(type);
  if (!def) return null;
  const used = new Map<string, [Family, Form]>();
  const paint: Paint = (family, form = "up") => {
    used.set(`${family}-${form}`, [family, form]);
    return `url(#${id}-${family}-${form})`;
  };
  const body = def.body(paint);
  const drawn = Object.entries(def.ports).filter(([port]) => (Array.isArray(stubs) ? stubs.includes(port) : stubs));
  return (
    <>
      <defs>
        {[...used].map(([key, [family, form]]) => {
          const [dark, mid, light] = shades[family];
          const stop = (offset: string, color: string) => <stop key={offset} offset={offset} style={{ stopColor: color }} />;
          return form === "ball" ? (
            <radialGradient key={key} id={`${id}-${key}`} cx="0.36" cy="0.32" r="0.75">
              {stop("0", light)}{stop("0.45", mid)}{stop("1", dark)}
            </radialGradient>
          ) : (
            <linearGradient key={key} id={`${id}-${key}`} x1="0" y1="0" {...FORMS[form]}>
              {stop("0", mid)}{stop("0.3", light)}{stop("0.62", mid)}{stop("1", dark)}
            </linearGradient>
          );
        })}
      </defs>
      {drawn.length > 0 && <path d={drawn.map(([, p]) => stub(p, def.height ?? SYMBOL_SIZE)).join(" ")} fill="none" />}
      {body}
    </>
  );
}

interface UnitSymbolProps {
  type: string;
  className?: string;
  /** Pipe stubs to the box edge: all, none (palette), or only the listed ports (canvas). */
  stubs?: boolean | string[];
  strokeWidth?: number;
}

// Small sizes (palette) keep a readable stroke with the `opd-symbol-small` class (index.css).

/** One equipment symbol; the outline colour comes from the CSS `color` of the caller. */
export function UnitSymbol({ type, className, stubs = false, strokeWidth = 1.4 }: UnitSymbolProps) {
  const id = `sym${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  if (!symbolDef(type)) return null;
  return (
    <svg
      viewBox={`0 0 ${SYMBOL_SIZE} ${symbolHeight(type)}`}
      aria-hidden
      className={className}
      data-symbol={type}
      fill="var(--opd-surface)"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <SymbolBody type={type} id={id} stubs={stubs} />
    </svg>
  );
}

/** Category colours are used for palette icons only (DESIGN_SYSTEM.md). */
export const CATEGORY_COLOR: Record<Category, string> = {
  io: "var(--opd-text-muted)",
  mixing: "var(--opd-cat-mixing)",
  separation: "var(--opd-cat-separation)",
  heat: "var(--opd-cat-heat)",
  pressure: "var(--opd-cat-pressure)",
  reaction: "var(--opd-cat-reaction)",
};
