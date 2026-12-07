/**
 * Equipment symbols (T103): our own line art in the familiar ISO 10628 / P&ID shapes, drawn
 * for this project (no artwork copied from other products). Each symbol sits in a 64 × 64 box;
 * every port has a nozzle point on the outline, and a short pipe stub runs from the nozzle to the
 * edge of the box, where the canvas handle sits. Strokes use `currentColor` so the caller picks
 * the colour from design tokens (soft black on the canvas, category colour in the palette,
 * accent when selected); fills use the panel token, so light and dark themes both work.
 */
import type { ReactNode } from "react";
import type { Category } from "./catalog";

export type Side = "left" | "right" | "top" | "bottom";
/** Port side and nozzle point (x, y) in the 64 × 64 symbol box. */
export type PortPos = readonly [Side, number, number];

export const SYMBOL_SIZE = 64;

interface SymbolDef {
  body: ReactNode;
  ports: Record<string, PortPos>;
}

/** Vertical vessel with elliptical heads, x 22–42, y 10–54 (tangent lines at 16 and 48). */
const VESSEL = "M22 16 A10 6 0 0 1 42 16 V48 A10 6 0 0 1 22 48 Z";
const SEPARATOR_BODY = (
  <>
    <path d={VESSEL} />
    <path d="M22 38 H42" strokeDasharray="3 2" fill="none" />
  </>
);

const CONTACT_COLUMN: SymbolDef = {
  body: <><path d={VESSEL} /><path d="M22 22 H36 M28 28 H42 M22 34 H36 M28 40 H42" fill="none" /></>,
  ports: { liquid_in: ["left", 22, 18], gas_in: ["left", 22, 45],
    vapor: ["top", 32, 10], liquid: ["bottom", 32, 54] },
};

const LIQUID_OUTLETS = { light_liquid: ["right", 42, 37], heavy_liquid: ["bottom", 32, 54] } as const;

/**
 * Column drawn with its condenser and reboiler (T103b): shell x 16–28, y 9–55; overhead vapour to
 * the condenser (circle at 44,10), reflux drum (x 38–54, y 18–26) with reflux back at y 22 and the
 * distillate leaving its right end; bottoms liquid to the reboiler (circle at 44,52), vapour back
 * at y 44 and the bottoms product leaving the reboiler. Every column the engines solve has both.
 */
const COLUMN_FULL = "M16 14 A6 5 0 0 1 28 14 V50 A6 5 0 0 1 16 50 Z";
const TRAYS_FULL = [18, 24, 30, 36, 42, 48].map((y, i) => (i % 2 === 0 ? `M16 ${y} H24` : `M20 ${y} H28`)).join(" ");
function ColumnEnds({ partial = false, thermosiphon = false }) {
  return (
    <>
      <path d="M22 9 V4 H44 V6 M44 14 V18 M38 22 H28" fill="none" />
      <circle cx="44" cy="10" r="4" />
      <path d="M41 13 L47 7" fill="none" />
      {partial ? (
        <>
          <path d="M41 18 H47 A3 4 0 0 1 47 26 H41 A3 4 0 0 1 41 18 Z" />
          <path d="M47 18 V15 H54 V22 M39 23 H49" fill="none" />
        </>
      ) : <path d="M41 18 H51 A3 4 0 0 1 51 26 H41 A3 4 0 0 1 41 18 Z" />}
      {thermosiphon ? (
        <>
          <path d="M22 55 V60 H44 V58 M44 46 V44 H28 M28 49 H36 V52 H48" fill="none" />
          <rect x="41" y="46" width="6" height="12" rx="2" />
          <path d="M44 56 V48 M42.5 50 L44 48 L45.5 50" fill="none" />
        </>
      ) : (
        <>
          <path d="M22 55 V60 H44 V56 M44 48 V44 H28" fill="none" />
          <circle cx="44" cy="52" r="4" />
          <path d="M41 55 L47 49" fill="none" />
        </>
      )}
    </>
  );
}
const COLUMN_PORTS: Record<string, PortPos> = {
  in: ["left", 16, 32], distillate: ["right", 54, 22], bottoms: ["right", 48, 52],
};

/** The rigorous column also takes two extra feeds (T115B), above and below the main one. */
const RIGOROUS_COLUMN_PORTS: Record<string, PortPos> = {
  ...COLUMN_PORTS, in2: ["left", 16, 22], in3: ["left", 16, 42],
  liquid_side_draw: ["right", 35, 40], vapor_side_draw: ["right", 35, 24],
};

function rigorousColumn(partial: boolean, thermosiphon: boolean): SymbolDef {
  return {
    body: (
      <>
        <path d={COLUMN_FULL} />
        <path d={TRAYS_FULL} fill="none" />
        <path d="M28 24 H35 M28 40 H35" fill="none" />
        <ColumnEnds partial={partial} thermosiphon={thermosiphon} />
      </>
    ),
    ports: RIGOROUS_COLUMN_PORTS,
  };
}

export const SYMBOLS: Record<string, SymbolDef> = {
  absorber: CONTACT_COLUMN,
  stripper: CONTACT_COLUMN,
  liquid_liquid_extractor: {
    body: CONTACT_COLUMN.body,
    ports: { heavy_liquid_in: ["left", 22, 18], light_liquid_in: ["left", 22, 45],
      light_liquid: ["top", 32, 10], heavy_liquid: ["bottom", 32, 54] },
  },
  feed: {
    body: <polygon points="10,22 42,22 54,32 42,42 10,42" />,
    ports: { out: ["right", 54, 32] },
  },
  product: {
    body: <polygon points="10,22 46,22 54,32 46,42 10,42 18,32" />,
    ports: { in: ["left", 18, 32] },
  },
  mixer: {
    body: <polygon points="14,12 50,32 14,52" />,
    ports: { in1: ["left", 14, 16], in2: ["left", 14, 32], in3: ["left", 14, 48], out: ["right", 50, 32] },
  },
  splitter: {
    body: <polygon points="14,32 50,12 50,52" />,
    ports: { in: ["left", 14, 32], out1: ["right", 50, 16], out2: ["right", 50, 32], out3: ["right", 50, 48] },
  },
  flash: {
    body: SEPARATOR_BODY,
    ports: { in: ["left", 22, 30], vapor: ["top", 32, 10], liquid: ["bottom", 32, 54] },
  },
  decanter: {
    body: SEPARATOR_BODY,
    ports: { in: ["left", 22, 30], ...LIQUID_OUTLETS },
  },
  three_phase_flash: {
    body: SEPARATOR_BODY,
    ports: { in: ["left", 22, 30], vapor: ["top", 32, 10], ...LIQUID_OUTLETS },
  },
  heater: {
    body: (
      <>
        <circle cx="32" cy="32" r="16" />
        <path d="M22 38 L27 26 L32 38 L37 26 L42 38" fill="none" />
      </>
    ),
    ports: { in: ["left", 16, 32], out: ["right", 48, 32] },
  },
  heat_exchanger: {
    // Shell side (hot) top to bottom, tube side (cold) left to right.
    body: (
      <>
        <circle cx="32" cy="32" r="18" />
        <path d="M14 32 H20 L26 22 L32 42 L38 22 L44 32 H50" fill="none" />
      </>
    ),
    ports: { hot_in: ["top", 32, 14], cold_in: ["left", 14, 32], hot_out: ["bottom", 32, 50], cold_out: ["right", 50, 32] },
  },
  valve: {
    body: (
      <>
        <polygon points="14,22 32,32 14,42" />
        <polygon points="50,22 32,32 50,42" />
        <path d="M32 32 V20 M26 20 H38" fill="none" />
      </>
    ),
    ports: { in: ["left", 14, 32], out: ["right", 50, 32] },
  },
  pump: {
    // Centrifugal pump: casing, tangential discharge at the top, base.
    body: (
      <>
        <path d="M24 50 L20 56 H44 L40 50" fill="none" />
        <circle cx="32" cy="38" r="14" />
        <path d="M32 24 H50" fill="none" />
      </>
    ),
    ports: { in: ["left", 18, 38], out: ["right", 50, 24] },
  },
  compressor: {
    body: <polygon points="16,14 48,24 48,40 16,50" />,
    ports: { in: ["left", 16, 32], out: ["right", 48, 32] },
  },
  pipe: {
    body: <rect x="11" y="28" width="42" height="8" />,
    ports: { in: ["left", 11, 32], out: ["right", 53, 32] },
  },
  conversion_reactor: {
    // Vessel with a fixed bed (crossed lines).
    body: (
      <>
        <path d={VESSEL} />
        <path d="M22 24 H42 M22 40 H42 M22 24 L42 40 M42 24 L22 40" fill="none" />
      </>
    ),
    ports: { in: ["left", 22, 18], out: ["right", 42, 46] },
  },
  equilibrium_reactor: {
    // Vessel with an equilibrium sign.
    body: (
      <>
        <path d={VESSEL} />
        <path d="M26 29 H38 L34 25 M38 35 H26 L30 39" fill="none" />
      </>
    ),
    ports: { in: ["left", 22, 18], out: ["right", 42, 46] },
  },
  cstr: {
    // Stirred tank: vessel, shaft and impeller.
    body: (
      <>
        <path d={VESSEL} />
        <path d="M32 4 V40 M25 40 H39 M25 37 V43 M39 37 V43" fill="none" />
      </>
    ),
    ports: { in: ["left", 22, 22], out: ["right", 42, 46] },
  },
  pfr: {
    // Horizontal tube with packing.
    body: (
      <>
        <rect x="10" y="24" width="44" height="16" rx="6" />
        <path d="M20 24 L26 40 M30 24 L36 40 M40 24 L46 40" fill="none" />
      </>
    ),
    ports: { in: ["left", 10, 32], out: ["right", 54, 32] },
  },
  shortcut_column: {
    // Shortcut model: no trays drawn (dashed centre line); condenser, reflux drum and reboiler.
    body: (
      <>
        <path d={COLUMN_FULL} />
        <path d="M22 13 V51" strokeDasharray="3 3" fill="none" />
        <ColumnEnds />
      </>
    ),
    ports: COLUMN_PORTS,
  },
  distillation_column: rigorousColumn(false, false),
};

/**
 * Symbol variants (T103b), keyed `type.variant`, chosen from the unit's own data by
 * `symbolKey`. Keep port coordinates stable when a unit changes variant.
 */
export const VARIANTS: Record<string, SymbolDef> = {
  "distillation_column.partial": rigorousColumn(true, false),
  "distillation_column.thermosiphon": rigorousColumn(false, true),
  "distillation_column.partial_thermosiphon": rigorousColumn(true, true),
  // A heater that removes heat: the same exchanger circle with the heat arrow leaving it.
  "heater.cooler": {
    body: (
      <>
        <circle cx="32" cy="32" r="16" />
        <path d="M22 38 L27 26 L32 38 L37 26 L42 38" fill="none" />
        <path d="M32 16 V4 M28 8 L32 4 L36 8" fill="none" />
      </>
    ),
    ports: { in: ["left", 16, 32], out: ["right", 48, 32] },
  },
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

/** Where the handle sits on the box edge, as CSS percentages. */
SYMBOLS.expander = SYMBOLS.compressor;
SYMBOLS.polytropic_compressor = SYMBOLS.compressor;
SYMBOLS.multistage_compressor = SYMBOLS.compressor;

SYMBOLS.gibbs_reactor = SYMBOLS.equilibrium_reactor;

export function handleOffset([side, x, y]: PortPos): { top?: string; left?: string } {
  const pct = (v: number) => `${(v / SYMBOL_SIZE) * 100}%`;
  return side === "left" || side === "right" ? { top: pct(y) } : { left: pct(x) };
}

/** Pipe stub from the nozzle to the box edge. */
function stub([side, x, y]: PortPos): string {
  switch (side) {
    case "left": return `M0 ${y} H${x}`;
    case "right": return `M${x} ${y} H${SYMBOL_SIZE}`;
    case "top": return `M${x} 0 V${y}`;
    case "bottom": return `M${x} ${y} V${SYMBOL_SIZE}`;
  }
}

interface UnitSymbolProps {
  type: string;
  className?: string;
  /** Draw the pipe stubs to the box edge (canvas), or not (palette). */
  stubs?: boolean;
  strokeWidth?: number;
}

// Small sizes (palette) keep a readable stroke with the `opd-symbol-small` class (index.css).

/** One equipment symbol; stroke colour comes from the CSS `color` of the caller. */
export function UnitSymbol({ type, className, stubs = false, strokeWidth = 1.75 }: UnitSymbolProps) {
  const def = symbolDef(type);
  if (!def) return null;
  return (
    <svg
      viewBox={`0 0 ${SYMBOL_SIZE} ${SYMBOL_SIZE}`}
      aria-hidden
      className={className}
      data-symbol={type}
      fill="var(--opd-surface)"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      {stubs && <path d={Object.values(def.ports).map(stub).join(" ")} fill="none" />}
      {def.body}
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
