import type { PlantDimension } from "@/engine/bootstrap";
import { size, type Drawn, type Solid } from "./model";
import { shapeOf } from "./shapes";

/**
 * What stands inside (T1549, D1003). Trays and tubes are as many as the engine calculated or the user entered; a number that is only assumed for
 * the drawing keeps its mark, and theoretical stages are drawn as trays that are marked schematic.
 */
export type View = "closed" | "glass" | "cut";
export interface Inside {
  solids: Solid[];
  /** What is counted, how many there are, how many of them are drawn, and where the number comes from. */
  what?: "trays" | "tubes";
  count?: number;
  drawn?: number;
  source?: PlantDimension["source"];
}

const rod = (at: Solid["at"], r: number, l: number, axis: Solid["axis"] = "y"): Solid => ({ kind: "cylinder", at, size: [r, r, l], axis, tone: "inside" });

/** `n` places on a triangular pitch in a circle of radius `r`, from the middle outwards. */
export function bundle(n: number, r: number): { at: [number, number][]; pitch: number } {
  const pitch = r * Math.sqrt(Math.PI / (n * Math.sqrt(3) / 2)) * 0.97, reach = Math.ceil(r / (pitch * 0.86)) + 1, all: [number, number][] = [];
  for (let j = -reach; j <= reach; j++) for (let i = -reach; i <= reach; i++) all.push([(i + (j % 2 ? 0.5 : 0)) * pitch, (j * pitch * Math.sqrt(3)) / 2]);
  return { pitch, at: all.sort((a, b) => Math.hypot(...a) - Math.hypot(...b)).slice(0, n) };
}

/** The straight shell of the drawing: where its middle is, and how long and wide it is. */
function shellOf(item: Drawn) {
  const long = size(item, "height") ?? size(item, "length");
  return shapeOf({ ...item, count: 1 }).solids.find((s) => s.kind === "cylinder" && s.tone === "body" && (long === undefined || Math.abs(s.size[2] - long) < 1e-9));
}

function trays(item: Drawn): Inside | null {
  const shell = shellOf(item);
  if (!shell) return null;
  const [r, , H] = shell.size, active = Math.min(size(item, "active_height") ?? H * 0.8, H), low = shell.at[1] - active / 2;
  if (item.packed) {
    const beds = Math.max(1, Math.ceil(active / 6)), each = active / beds;
    return { solids: Array.from({ length: beds }, (_, k) => rod([0, low + (k + 0.5) * each, 0], r * 0.9, each * 0.86)) };
  }
  const known = item.dimensions.trays, stages = item.dimensions.stages, count = Math.max(1, Math.round(known?.value ?? stages?.value ?? active / 0.6)), gap = active / count, thin = Math.min(gap * 0.12, 0.05);
  return {
    what: "trays", count, drawn: count, source: known ? known.source : "schematic",
    solids: Array.from({ length: count }, (_, k): Solid[] => {
      const y = low + (k + 0.5) * gap, side = k % 2 ? 1 : -1;
      return [rod([0, y, 0], r * 0.94, thin), { kind: "box", at: [side * r * 0.72, y - gap * 0.32, 0], size: [thin, gap * 0.6, r * 1.25], tone: "trim" }];
    }).flat(),
  };
}

function tubes(item: Drawn, most: number): Inside | null {
  const shell = shellOf(item), known = item.dimensions.tubes;
  if (!shell || !known) return null;
  const count = Math.max(1, Math.round(known.value)), drawn = Math.min(count, most), [r, , L] = shell.size, { at, pitch } = bundle(count, r * 0.92), thick = pitch * 0.375;
  // Fewer than there are: spread over the whole bundle, not only its middle.
  const chosen = Array.from({ length: drawn }, (_, k) => at[Math.floor((k * count) / drawn)]);
  return { what: "tubes", count, drawn, source: known.source, solids: chosen.map(([a, b]) => (shell.axis === "x" ? rod([shell.at[0], shell.at[1] + a, b], thick, L * 0.97, "x") : rod([a, shell.at[1], b], thick, L * 0.97))) };
}

function bed(item: Drawn): Inside | null {
  const shell = shellOf(item);
  return shell ? { solids: [rod(shell.at, shell.size[0] * 0.94, shell.size[2] * 0.72)] } : null;
}

function agitator(item: Drawn): Inside | null {
  const shell = shellOf(item);
  if (!shell) return null;
  const [r, , H] = shell.size, [, y] = shell.at;
  return { solids: [rod([0, y + H * 0.14, 0], r * 0.05, H * 0.82), ...[-0.25, 0.1].flatMap((k): Solid[] => [
    { kind: "box", at: [0, y + k * H, 0], size: [r * 0.95, r * 0.16, r * 0.06], tone: "inside" }, { kind: "box", at: [0, y + k * H, 0], size: [r * 0.06, r * 0.16, r * 0.95], tone: "inside" }])] };
}

/** `most`: tubes that are drawn at most, so that a large plant stays quick. */
export function insideOf(item: Drawn, most = 600): Inside | null {
  switch (item.shape) {
    case "column": return trays(item);
    case "exchanger": case "kettle": return tubes(item, most);
    case "bed": return tubes(item, most) ?? bed(item);
    case "stirred_tank": return agitator(item);
    default: return null;
  }
}
