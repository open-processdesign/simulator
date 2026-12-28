import type { Quantity } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { mix } from "./palette";

/** What the colours can show (T1548). */
export const SHOWN = ["temperature", "pressure", "molar_flow"] as const;
export type Shown = (typeof SHOWN)[number];

/** From low to high. Blue and orange stay apart for people who see red and green alike. */
export const RAMP = ["#3E74A6", "#8E9AA0", "#D9853B", "#9C2F12"];

export function ramp(share: number): string {
  const at = Math.min(1, Math.max(0, share)) * (RAMP.length - 1), k = Math.min(RAMP.length - 2, Math.floor(at));
  return mix(RAMP[k], RAMP[k + 1], at - k);
}

export interface Colouring { low: number; high: number; streams: Record<string, string>; units: Record<string, string> }

/** Colours of the pipes from the streams, and of a unit where its results have the value themselves; everything else keeps its grey. */
export function colouring(results: RunResults, shown: Shown): Colouring | null {
  const read = (all: Record<string, unknown>) => Object.entries(all).flatMap(([id, x]) => {
    const value = (x as Record<string, Quantity | undefined>)[shown]?.value;
    return typeof value === "number" && Number.isFinite(value) ? [[id, value] as const] : [];
  });
  const streams = read(results.streams), units = shown === "molar_flow" ? [] : read(results.units), values = [...streams, ...units].map(([, v]) => v);
  if (!streams.length) return null;
  const low = Math.min(...values), high = Math.max(...values), paint = (list: (readonly [string, number])[]) =>
    Object.fromEntries(list.map(([id, v]) => [id, ramp(high > low ? (v - low) / (high - low) : 0.5)]));
  return { low, high, streams: paint(streams), units: paint(units) };
}
