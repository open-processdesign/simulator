import { parseNumber } from "@/lib/format";

export interface Experiment { temperature: number; initial: Record<string, number>; points: { time: number; concentrations: Record<string, number> }[] }
export type KineticData = { species: string[]; experiments: Experiment[]; /** Line with a problem, counted from 1. */ row: number | null };

const cells = (line: string) => (/[\s;]/.test(line.trim()) ? line.trim().split(/[\s;]+/).map((c) => c.replace(/,$/, "")).filter(Boolean) : line.trim().split(","));

/** Reads "T t A B" and one line per sample; a line with t = 0 starts an experiment and "-" is a value that was not measured. */
export function readKinetics(text: string): KineticData {
  const lines = text.split("\n").map((line, k) => ({ line, row: k + 1 })).filter((l) => l.line.trim());
  const experiments: Experiment[] = [];
  const species = lines.length ? cells(lines[0].line).slice(2) : [];
  const bad = (row: number): KineticData => ({ species, experiments: [], row });
  if (lines.length && (!species.length || new Set(species).size !== species.length || species.some((s) => parseNumber(s) !== null))) return bad(lines[0].row);
  for (const { line, row } of lines.slice(1)) {
    const [temperature, time, ...values] = cells(line).map((c) => (c === "-" || c === "–" ? null : parseNumber(c) ?? NaN));
    if (!(temperature! > 0) || time === null || !(time >= 0) || values.length !== species.length || values.some((v) => v !== null && !(v >= 0))) return bad(row);
    const measured = Object.fromEntries(species.flatMap((s, k) => (values[k] === null ? [] : [[s, values[k] as number]])));
    const last = experiments[experiments.length - 1];
    if (time === 0) {
      if (values.includes(null)) return bad(row);
      experiments.push({ temperature: temperature!, initial: measured, points: [] });
    } else if (!last || last.temperature !== temperature || time <= (last.points[last.points.length - 1]?.time ?? 0) || !Object.keys(measured).length) return bad(row);
    else last.points.push({ time, concentrations: measured });
  }
  return { species, experiments: experiments.filter((e) => e.points.length), row: null };
}
