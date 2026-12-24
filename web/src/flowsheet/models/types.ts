import type { SpecGroup, UnitDef } from "../catalog";
import type { Family } from "../equipment";
import type { HintSource } from "../hints";
import type { ThermoPackage } from "@/opd/types";

export type Setting =
  /** A specification beside the groups. */
  | { spec: string; /** Shown only with this option value. */ when?: [option: string, value: string] }
  | { option: string; values: string[]; when?: [option: string, value: string] }
  /** Rows of numbers (`options[table]`), such as the curve of a pump; the first column stands first. A button fills in the example. */
  | { table: string; columns: { key: string; kind: string; optional?: true }[]; example: (number | null)[][]; when?: [option: string, value: string] }
  /** One row for every component of the flowsheet: `options[column.key] = { component: SI value }`. */
  | { perComponent: string; columns: { key: string; kind: string }[]; when?: [option: string, value: string] }
  /** Names one component of the flowsheet. */
  | { component: string };

/** Commercial steel (Moody 1944), in m. */
export const STEEL_ROUGHNESS = 4.6e-5;

/**
 * A flowsheet unit as data (D502), the counterpart of `engine/opd_engine/unit_models`. Texts: `units.<type>`,
 * `hints.units.<type>`, `symbols.<type>.<subtype>`, `flowsheet.specs.<spec or result>`, `unit_models.<option>`
 * and `unit_models.<option>_<value>`, all in `tools.json` when they are new.
 */
export interface UnitModelDef {
  type: string;
  category: UnitDef["category"];
  prefix: string;
  inlets: string[];
  outlets: string[];
  groups: SpecGroup[];
  /** SI unit and kind of every specification that the catalogue does not have. */
  specs: Record<string, [unit: string, kind: string]>;
  settings: Setting[];
  /** Takes the reactions of the kinetic reactors. */
  kinetics?: true;
  /** Kinds of the results that have no kind yet. */
  results: Record<string, string>;
  family: Family;
  /** Drawings by subtype: one of `drawings.tsx`, or `type.subtype` of another unit. */
  drawings: Record<string, string>;
  pictures: Record<string, string>;
  sources: HintSource[];
  /** Belongs to a property method with a program of its own; the engine describes the unit there. */
  method?: ThermoPackage;
  /** See `UnitDef`. */
  start?: UnitDef["start"];
}
