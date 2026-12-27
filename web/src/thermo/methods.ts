/** What each property method can do (T1412). The engine reads the same file; its fields are explained in `engine/opd_engine/methods/__init__.py`. */
import data from "../../../engine/opd_engine/methods/methods.json";
import type { ThermoPackage } from "@/opd/types";

export interface MethodLimit { code: string; effect: string; source: string; families?: string[]; components?: string[]; pressure_max?: number; percent?: number }
export interface Method { id: ThermoPackage; kind: string; vapour: string; liquids: number; range: { temperature: [number, number] | null; pressure_max: number | null; source: string | null }; limits: MethodLimit[] }

/** In the order in which the site offers them. */
export const METHODS = data.methods as unknown as Method[];
export const FAMILIES = data.families;
export const SOURCES = data.sources as Record<string, { text: string; url?: string }>;

export const limitOf = (id: ThermoPackage, code: string) => METHODS.find((m) => m.id === id)?.limits.find((l) => l.code === code);
