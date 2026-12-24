import type { UnitDef } from "../catalog";
import { COLUMN_MODELS } from "./columns";
import { HEAT_MODELS } from "./heat";
import { REACTOR_MODELS } from "./reactors";
import { PRESSURE_MODELS } from "./pressure";
import { SOLIDS_MODELS } from "./solids";
import { MEMBRANE_MODELS } from "./membranes";
import type { UnitModelDef } from "./types";

export const UNIT_MODELS: UnitModelDef[] = [...HEAT_MODELS, ...REACTOR_MODELS, ...PRESSURE_MODELS, ...COLUMN_MODELS, ...SOLIDS_MODELS, ...MEMBRANE_MODELS];
export const unitModel = (type: string) => UNIT_MODELS.find((m) => m.type === type);

const each = <T>(value: (m: UnitModelDef) => T): Record<string, T> => Object.fromEntries(UNIT_MODELS.map((m) => [m.type, value(m)]));

// What the lists of the flowsheet editor take from the models.
export const MODEL_UNITS: UnitDef[] = UNIT_MODELS.map(({ type, category, prefix, inlets, outlets, groups, start }) => ({ type, category, prefix, inlets, outlets, groups, available: true, start }));
export const MODEL_SPEC_UNITS: Record<string, string> = Object.fromEntries(UNIT_MODELS.flatMap((m) => Object.entries(m.specs).map(([name, [unit]]) => [name, unit])));
export const MODEL_KINDS: Record<string, string> = Object.fromEntries(UNIT_MODELS.flatMap((m) => [...Object.entries(m.specs).map(([name, [, kind]]) => [name, kind]), ...Object.entries(m.results)]));
export const MODEL_FAMILIES = each((m) => m.family);
export const MODEL_PICTURES = each((m) => m.pictures);
export const MODEL_SOURCES = each((m) => m.sources);
export const MODEL_DRAWINGS = each((m) => m.drawings);
