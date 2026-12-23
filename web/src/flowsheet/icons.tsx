/**
 * Equipment symbols (T167, D067): turns the drawings of `equipment.tsx` into SVG in one of the
 * drawing styles, with the family colours, the user's own colours and the pipe stubs.
 *
 * Colour says the equipment family (column, vessel, reactor, heat, rotating, mixing). Outlines use
 * `currentColor`, so the caller decides (soft black, or accent when selected). Colours come from a
 * `Shades` table: design tokens in the app, fixed values in the report.
 */
import { useId, type SVGProps } from "react";
import { DEFAULT_STYLE, useWorkspace, type SymbolStyle } from "@/state/workspace";
import type { Category } from "./catalog";
import {
  EQUIPMENT, FAMILIES, SYMBOL_SIZE,
  type Drawing, type Family, type Form, type Pen, type PortPos,
} from "./equipment";

export { FAMILIES, SYMBOL_SIZE, subtypesOf, type Family, type PortPos, type Side } from "./equipment";

type Shade = readonly [dark: string, body: string, light: string];
/** Shadow, body and highlight of each family. */
export type Shades = Record<Family, Shade>;
export interface Inks { hot: string; cold: string; liquid: string }

/** Colours used in the app: design tokens. */
export const TOKEN_SHADES = Object.fromEntries(FAMILIES.map((f) =>
  [f, [1, 2, 3].map((n) => `var(--opd-eq-${f}-${n})`)])) as unknown as Shades;
export const TOKEN_INKS: Inks = { hot: "var(--opd-eq-hot)", cold: "var(--opd-eq-cold)", liquid: "var(--opd-eq-liquid)" };

// ---- colours chosen by the user --------------------------------------------------------------

export const isColor = (c: unknown): c is string => typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c);

const channels = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const mix = (a: string, b: string, share: number) => {
  const y = channels(b);
  return `#${channels(a).map((v, i) => Math.round(v * (1 - share) + y[i] * share).toString(16).padStart(2, "0")).join("")}`;
};
/** Shadow and highlight for one colour picked by the user. */
export const shadesOf = (color: string): Shade => [mix(color, "#000000", 0.42), color, mix(color, "#ffffff", 0.82)];

/** The table with the family colours the user changed. */
export const withColors = (shades: Shades, colors: Partial<Record<Family, string>>): Shades =>
  Object.fromEntries(FAMILIES.map((f) => [f, isColor(colors[f]) ? shadesOf(colors[f]) : shades[f]])) as Shades;

/** The family that carries the colour of a unit; other parts (motor, base) keep theirs. */
const MAIN_FAMILY: Record<string, Family> = {
  feed: "feed", product: "product", mixer: "mixing", splitter: "mixing", pipe: "mixing",
  flash: "vessel", decanter: "vessel", three_phase_flash: "vessel",
  absorber: "column", stripper: "column", liquid_liquid_extractor: "column", shortcut_column: "column", distillation_column: "column",
  heater: "heat", heat_exchanger: "heat",
  valve: "rotating", pump: "rotating", compressor: "rotating", polytropic_compressor: "rotating",
  multistage_compressor: "rotating", expander: "rotating",
  conversion_reactor: "reactor", equilibrium_reactor: "reactor", gibbs_reactor: "reactor", cstr: "reactor", pfr: "reactor",
};
export const mainFamily = (key: string): Family => MAIN_FAMILY[key.split(".")[0]] ?? "mixing";

// ---- drawing styles --------------------------------------------------------------------------


interface StyleDef {
  /** Outline and internals, in units of the symbol box. */
  outline: number;
  thin: number;
  /** Gradient stops across a surface, from its three shades. */
  stops: (shade: Shade) => [offset: number, color: string][];
}
const blend = (a: string, share: number, b: string) => `color-mix(in srgb, ${a} ${share}%, ${b})`;
const hard = (parts: [number, string][]) => parts.flatMap(([end, color], i): [number, string][] => [[i ? parts[i - 1][0] : 0, color], [end, color]]);

const STYLES: Record<SymbolStyle, StyleDef> = {
  // Smooth strong shading with a bright reflection.
  gloss: { outline: 1.8, thin: 1.25, stops: ([d, b, l]) => [[0, d], [0.14, b], [0.32, l], [0.5, b], [0.72, b], [1, d]] },
  // The same light in a few hard-edged bands: volume without blur.
  bands: { outline: 2, thin: 1.35, stops: ([d, b, l]) => hard([[0.14, b], [0.34, l], [0.74, b], [1, d]]) },
  // One plain colour and a heavy outline.
  flat: { outline: 2.3, thin: 1.5, stops: ([, b]) => [[0, b], [1, b]] },
  // Steel, only tinted with the family colour.
  metal: {
    outline: 1.7, thin: 1.2,
    stops: ([d, b]) => [[0, blend(d, 25, "#55585c")], [0.3, blend(b, 14, "#f4f5f6")], [0.62, blend(b, 30, "#b3b7bb")], [1, blend(d, 25, "#5b5f63")]],
  },
  // Technical drawing: pale fill, the lines do the work.
  outline: { outline: 2.1, thin: 1.4, stops: ([, b, l]) => [[0, l], [0.7, l], [1, blend(b, 45, "#ffffff")]] },
};

// ---- which drawing ---------------------------------------------------------------------------

/** A symbol key is `type.subtype`; a bare type means its first subtype. */
export function symbolDef(key: string): Drawing | undefined {
  const [type, subtype] = key.split(".");
  const drawings = EQUIPMENT[type];
  return drawings && (subtype ? drawings[subtype] : Object.values(drawings)[0]);
}

/**
 * The symbol to draw for a unit: the subtype the user chose, adjusted to what the calculation
 * says (heat added or removed, condenser and reboiler type).
 */
export function symbolKey(unit: { type: string; specs?: Record<string, { value: number; unit?: string }>;
  options?: Record<string, unknown> },
  results?: Record<string, { value: number }>, chosen?: string): string {
  const drawings = EQUIPMENT[unit.type];
  if (!drawings) return unit.type;
  let subtype = chosen && Object.hasOwn(drawings, chosen) ? chosen : Object.keys(drawings)[0];
  if (unit.type === "heater") {
    const duty = unit.specs?.duty?.value ?? results?.duty?.value;
    if (duty !== undefined && duty < 0 && `${subtype}_cooling` in drawings) subtype += "_cooling";
  }
  if (unit.type === "distillation_column") {
    if (unit.options?.condenser_type === "partial") subtype += "_partial";
    if (unit.options?.reboiler_type === "thermosiphon") subtype += "_thermosiphon";
  }
  return `${unit.type}.${subtype}`;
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

// ---- rendering -------------------------------------------------------------------------------

/** Gradient geometry: upright cylinders are lit from the left, lying ones from above. */
const FORMS: Record<Form, { x2: number; y2: number }> = { up: { x2: 1, y2: 0 }, flat: { x2: 0, y2: 1 }, ball: { x2: 0, y2: 0 } };

export interface SymbolLook {
  look?: SymbolStyle;
  shades?: Shades;
  inks?: Inks;
  /** Colour picked for this unit; replaces the family colour of its main body. */
  color?: string;
}

/** The inside of a symbol with its gradients; `id` must be unique in the document. */
export function SymbolBody({ type, id, look = DEFAULT_STYLE, shades = TOKEN_SHADES, inks = TOKEN_INKS, color, stubs = false, scale = 1 }:
  SymbolLook & { type: string; id: string; stubs?: boolean | string[]; scale?: number }) {
  const def = symbolDef(type);
  if (!def) return null;
  const style = STYLES[look];
  const own = isColor(color) ? mainFamily(type) : null;
  const used = new Map<string, [Family, Form]>();
  const line = (width: number, stroke = "currentColor"): SVGProps<SVGPathElement> => ({ fill: "none", stroke, strokeWidth: width * scale });
  const pen: Pen = {
    paint: (family, form = "up") => {
      used.set(`${family}-${form}`, [family, form]);
      return `url(#${id}-${family}-${form})`;
    },
    thin: line(style.thin),
    bold: line(style.outline),
    hot: line(style.outline * 1.15, inks.hot),
    cold: line(style.outline * 1.15, inks.cold),
    liquid: { fill: inks.liquid, fillOpacity: 0.8, stroke: "none" },
  };
  const body = def.body(pen);
  const drawn = Object.entries(def.ports).filter(([port]) => (Array.isArray(stubs) ? stubs.includes(port) : stubs));
  return (
    <>
      <defs>
        {[...used].map(([key, [family, form]]) => {
          const stops = style.stops(family === own ? shadesOf(color!) : shades[family]);
          // A ball is lit from its upper left: the highlight sits in the middle of the gradient.
          const lit = form === "ball" ? stops.slice(stops.length > 2 ? Math.floor((stops.length - 1) / 2.5) : 0) : stops;
          const from = lit[0][0];
          return form === "ball" ? (
            <radialGradient key={key} id={`${id}-${key}`} cx="0.36" cy="0.32" r="0.75">
              {lit.map(([o, c], i) => <stop key={i} offset={(o - from) / (1 - from)} style={{ stopColor: c }} />)}
            </radialGradient>
          ) : (
            <linearGradient key={key} id={`${id}-${key}`} x1="0" y1="0" {...FORMS[form]}>
              {lit.map(([o, c], i) => <stop key={i} offset={o} style={{ stopColor: c }} />)}
            </linearGradient>
          );
        })}
      </defs>
      <g strokeWidth={style.outline * scale}>
        {drawn.length > 0 && <path d={drawn.map(([, p]) => stub(p, def.height ?? SYMBOL_SIZE)).join(" ")} fill="none" />}
        {body}
      </g>
    </>
  );
}

interface UnitSymbolProps extends SymbolLook {
  type: string;
  className?: string;
  /** Pipe stubs to the box edge: all, none (palette), or only the listed ports (canvas). */
  stubs?: boolean | string[];
  /** Line widths are multiplied by this, so lines stay sharp when the symbol is drawn small. */
  scale?: number;
}

/** One equipment symbol; the outline colour comes from the CSS `color` of the caller. */
export function UnitSymbol({ type, className, ...props }: UnitSymbolProps) {
  const { symbolStyle, colors } = useWorkspace();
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
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <SymbolBody type={type} id={id} look={symbolStyle} shades={withColors(TOKEN_SHADES, colors)} {...props} />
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
