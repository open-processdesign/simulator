import type { Vec3 } from "./model";
import type { Pipe } from "./pipes";

/** Distance between the marks that show the direction, and how fast they move. The speed is that of the drawing and says nothing about the flow. */
export const APART = 3, SPEED = 1.6;
export const MOST = 1500;

export interface Mark { at: Vec3; along: Vec3; radius: number }

/** Marks along the pipes, `moved` metres after the start. */
export function marks(pipes: Pipe[], moved: number): Mark[] {
  const out: Mark[] = [];
  for (const { points, radius } of pipes) {
    const steps = points.slice(1).map((p, k) => p.map((v, n) => v - points[k][n]) as Vec3), lengths = steps.map((s) => Math.hypot(...s)), total = lengths.reduce((a, b) => a + b, 0);
    const count = Math.max(1, Math.round(total / APART)), apart = total / count;
    let k = 0, before = 0;
    for (let n = 0; n < count && out.length < MOST; n++) {
      const s = n * apart + (moved % apart);
      while (k < lengths.length - 1 && s > before + lengths[k]) before += lengths[k++];
      const along = steps[k].map((v) => v / lengths[k]) as Vec3;
      out.push({ at: points[k].map((v, m) => v + along[m] * (s - before)) as Vec3, along, radius });
    }
  }
  return out;
}
