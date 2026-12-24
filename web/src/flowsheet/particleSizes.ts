import type { SolidFlow } from "@/opd/types";

export type Sizes = NonNullable<SolidFlow["psd"]>;

/** Rows in order of size that the file format takes: shares rise to exactly one. Null when they do not. */
export function validSizes(rows: Partial<Sizes[number]>[]): Sizes | null {
  if (!rows.length || rows.some((r) => !(r.size! > 0) || !(r.passing! >= 0) || r.passing! > 1 + 1e-9)) return null;
  const sorted = rows.map((r) => ({ size: r.size!, passing: Math.min(r.passing!, 1) })).sort((a, b) => a.size - b.size);
  if (sorted.some((r, k) => k > 0 && (r.size === sorted[k - 1].size || r.passing < sorted[k - 1].passing))) return null;
  const last = sorted[sorted.length - 1];
  if (Math.abs(last.passing - 1) > 1e-6) return null;
  last.passing = 1;
  return sorted;
}

/** Size that a share of the mass is finer than, as in `unit_models/particles.py`: linear in ln(size) inside a class. */
export function passingSize(psd: Sizes, share: number): number {
  if (psd.length === 1) return psd[0].size;
  let low = psd[0].size / 4, below = 0;
  for (const p of psd) {
    if (p.passing >= share) return p.passing === below ? p.size : low * (p.size / low) ** ((share - below) / (p.passing - below));
    [low, below] = [p.size, p.passing];
  }
  return psd[psd.length - 1].size;
}

/** Normal distribution function (Abramowitz and Stegun, 7.1.26: error below 1.5e-7). */
function normal(z: number): number {
  const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x);
  const erf = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return z < 0 ? (1 - erf) / 2 : (1 + erf) / 2;
}

/** 16 classes of a log-normal distribution (median, geometric standard deviation) or of Rosin and Rammler (63.2 % size, slope). */
export function fromCurve(kind: "lognormal" | "rrsb", middle: number, spread: number): Sizes {
  const passing = (z: number) => (kind === "lognormal" ? normal(z) : 1 - Math.exp(-Math.exp(z)));
  const [first, last] = kind === "lognormal" ? [-2.6, 3] : [-4, 2];
  return Array.from({ length: 16 }, (_, k) => {
    const z = first + ((last - first) * k) / 15;
    return { size: Number((kind === "lognormal" ? middle * spread ** z : middle * Math.exp(z / spread)).toPrecision(6)), passing: k === 15 ? 1 : Number(passing(z).toPrecision(6)) };
  });
}
