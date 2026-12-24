import { parseNumber } from "@/lib/format";
import type { KValue } from "@/opd/types";

/** Pairs "temperature in K, K-value", one per line; between them a tab, a semicolon or spaces, so that a decimal comma stays readable. */
export function parseKTable(text: string): { points: NonNullable<KValue["points"]>; bad: number[] } {
  const points: NonNullable<KValue["points"]> = [];
  const bad: number[] = [];
  text.split("\n").forEach((line, n) => {
    if (!line.trim()) return;
    const cells = line.trim().split(/[\t; ]+/).map(parseNumber);
    const [temperature, k] = cells;
    if (cells.length !== 2 || temperature == null || k == null || temperature <= 0 || k <= 0 || points.some((p) => p.temperature === temperature)) bad.push(n + 1);
    else points.push({ temperature, k });
  });
  return { points: points.sort((a, b) => a.temperature - b.temperature), bad };
}

export const showKTable = (points: KValue["points"]) => (points ?? []).map((p) => `${p.temperature}\t${p.k}`).join("\n");
