import type { ToolName } from "@/engine/bootstrap";

export type FormValue = number | string | boolean | null | undefined;
export type Form = Record<string, FormValue>;
type When = { /** Shown and sent only if this holds. */ when?: (form: Form) => boolean };

/** A number with its unit kind; the SI value `start`, or empty. An empty field is left out of the request. */
export type NumberField = When & { key: string; kind: string; start?: number; /** Whole numbers only. */ whole?: boolean };
export type ChoiceField = When & { key: string; options: string[]; start: string };
export type CheckField = When & { key: string; check: true; start?: boolean };
/** One number for every component of the process: `request[key] = { component: value }`. */
export type ComponentField = When & { key: string; kind: string; components: true; start?: number };
/** One component of the process; the first one until another is chosen. */
export type ComponentChoiceField = When & { key: string; component: true };
export type RowColumn = { key: string; kind?: string; options?: string[]; /** One of the names in the rows of this other field, after the `options` if there are any. */ of?: string; /** One of the components (stacked rows). */ component?: true; optional?: boolean; /** Shown and sent only if this holds for the row (stacked rows). */ when?: (row: Form) => boolean };
/** Rows the user adds and removes; `request[key]` is the list of rows. `stacked` gives every row a block of its own fields instead of a line of a table. */
export type RowsField = When & { key: string; stacked?: boolean; columns: RowColumn[]; rows: Record<string, number | string | null>[]; named?: boolean; /** Fewest rows, 1 if left out. */ least?: number; /** Values of a new row; those of the last row above if left out. */ blank?: Record<string, number | string | null> };
/** Several lines of text, such as reactions or a table of measurements. */
export type TextField = When & { key: string; text: number; start: string };
export type Heading = When & { heading: string };
export type Field = NumberField | ChoiceField | CheckField | ComponentField | ComponentChoiceField | RowsField | TextField | Heading;

/** [key of the value, unit kind, digits] */
export type Figure = [key: string, kind: string, digits?: number];
/** A `y` that ends in `*` stands for every column that starts so. */
export interface Chart { key: string; x: string; xKind: string; y: string[]; yKind: string; /** Range of y that is always shown. */ from?: number }

/**
 * A calculator of `opd_engine.calc` as data: what to ask and what to show (D500). Labels are
 * `analysis.<tool>.<key>`, or else the shared `quantities.<key>`; a key `hot.density` is sent inside `hot`
 * and labelled as `density`.
 */
export interface ModelDef {
  tool: ToolName;
  /** Takes the solved flowsheet: a unit of one of these types, or a stream (`gas` and `liquid`: only of that phase). */
  from?: { units: string[] } | { stream: "any" | "gas" | "liquid" };
  /** The user can type the numbers instead of choosing from the flowsheet (then `typed` is true in the form). */
  typed?: boolean;
  /** Sends the document although nothing of a solved flowsheet is needed (components, property method). */
  document?: boolean;
  /** Fewest components of the process. */
  components?: number;
  fields: Field[];
  figures: Figure[];
  /** Values of the hot and the cold side. */
  sides?: Figure[];
  charts?: Chart[];
  /** Last changes to the request before it is sent. */
  request?: (request: Record<string, unknown>, form: Form) => Record<string, unknown>;
}
