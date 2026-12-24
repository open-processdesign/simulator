import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

export interface HeatLoad {
  id: string;
  unitId: string;
  side: "hot" | "cold";
  low: number;
  high: number;
  duty: number;
}

interface Point {
  duty: number;
  temperature: number;
}

export function processHeatLoads(doc: Flowsheet, results: RunResults): HeatLoad[] {
  const ends = new Map<string, number>();
  for (const stream of doc.streams) {
    const temperature = results.streams[stream.id]?.temperature?.value;
    if (temperature === undefined || !Number.isFinite(temperature)) continue;
    ends.set(`in/${stream.to.unit}/${stream.to.port}`, temperature);
    ends.set(`out/${stream.from.unit}/${stream.from.port}`, temperature);
  }
  const loads: HeatLoad[] = [];
  for (const unit of doc.units) {
    const duty = results.units[unit.id]?.duty?.value;
    if (!duty || !Number.isFinite(duty)) continue;
    const sides = unit.type === "heater" || unit.type === "air_cooler"
      ? [{ side: duty > 0 ? "cold" as const : "hot" as const, inlet: "in", outlet: "out" }]
      : unit.type === "heat_exchanger"
        ? [{ side: "hot" as const, inlet: "hot_in", outlet: "hot_out" },
           { side: "cold" as const, inlet: "cold_in", outlet: "cold_out" }]
        : [];
    for (const { side, inlet, outlet } of sides) {
      const supply = ends.get(`in/${unit.id}/${inlet}`);
      const target = ends.get(`out/${unit.id}/${outlet}`);
      if (supply === undefined || target === undefined) continue;
      // A pressure change can reverse the temperature trend despite heat transfer.
      if ((side === "hot" && target > supply) || (side === "cold" && target < supply)) continue;
      loads.push({ id: `${unit.id}/${side}`, unitId: unit.id, side,
        low: Math.min(supply, target), high: Math.max(supply, target), duty: Math.abs(duty) });
    }
  }
  return loads;
}

function temperatureLevels(loads: HeatLoad[]): number[] {
  return [...new Set(loads.flatMap(({ low, high }) => [low, high]))].sort((a, b) => a - b);
}

function intervalDuty(load: HeatLoad, low: number, high: number): number {
  if (load.high === load.low || load.high <= low || load.low >= high) return 0;
  return load.duty * (high - low) / (load.high - load.low);
}

function composite(loads: HeatLoad[], start: number): Point[] {
  const points: Point[] = [];
  let duty = start;
  let previous: number | undefined;
  for (const temperature of temperatureLevels(loads)) {
    if (previous !== undefined) {
      const lower = previous;
      duty += loads.reduce((sum, load) => sum + intervalDuty(load, lower, temperature), 0);
    }
    points.push({ duty, temperature });
    const latent = loads.reduce((sum, load) => sum + (load.low === temperature && load.high === temperature ? load.duty : 0), 0);
    if (latent > 0) {
      duty += latent;
      points.push({ duty, temperature });
    }
    previous = temperature;
  }
  return points;
}

/** Shifted-temperature problem-table cascade, Linnhoff & Flower (1978), doi:10.1002/aic.690240411. */
export function pinchAnalysis(loads: HeatLoad[], approach: number) {
  const half = approach / 2;
  const shifted = loads.map((load) => {
    const shift = load.side === "hot" ? -half : half;
    return { ...load, low: load.low + shift, high: load.high + shift };
  });
  const cascade: Point[] = [];
  let residual = 0;
  let previous: number | undefined;
  for (const temperature of temperatureLevels(shifted).reverse()) {
    if (previous !== undefined) {
      const higher = previous;
      residual += shifted.reduce((sum, load) => sum + (load.side === "hot" ? 1 : -1)
        * intervalDuty(load, temperature, higher), 0);
    }
    cascade.push({ duty: residual, temperature });
    const latent = shifted.reduce((sum, load) => sum + (load.low === temperature && load.high === temperature
      ? (load.side === "hot" ? load.duty : -load.duty) : 0), 0);
    residual += latent;
    if (latent !== 0) cascade.push({ duty: residual, temperature });
    previous = temperature;
  }
  const minimumHeating = cascade.reduce((heating, point) => Math.max(heating, -point.duty), 0);
  const minimumCooling = Math.max(0, minimumHeating + residual);
  const tolerance = 1e-9 * Math.max(1, ...loads.map((load) => load.duty));
  const pinchTemperatures = [...new Set(cascade.filter((p) => Math.abs(p.duty + minimumHeating) < tolerance)
    .map((p) => p.temperature))].map((temperature) => ({ hot: temperature + half, cold: temperature - half }));
  return { minimumHeating, minimumCooling, pinchTemperatures,
    hot: composite(loads.filter((load) => load.side === "hot"), 0),
    cold: composite(loads.filter((load) => load.side === "cold"), minimumCooling) };
}
