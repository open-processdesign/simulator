import type { EngineClient } from "@/engine/client";
import type { Flowsheet, Quantity, StreamResult } from "@/opd/types";

export const supported = ["hda-benzene-plant-template.opd.json", "benzene-toluene-column.opd.json"];

export function base(doc: Flowsheet) {
  const column = doc.units.find(u => u.type === "shortcut_column")!;
  const capacity = doc.streams.find(s => s.id === "S1")!.state!.molar_flow!.value;
  const recovery = column.specs!.hk_recovery.value;
  const factor = column.specs!.reflux_ratio_factor.value;
  return { capacity, recovery, factor, column: column.id };
}

export type Request = { capacity: number; recovery: number; factor: number; purity: number; velocity: number };

export async function size(doc: Flowsheet, input: Request, engine: Pick<EngineClient, "simulate">) {
  const project = structuredClone(doc);
  const original = base(project);
  const { capacity, recovery, factor, purity, velocity } = input;
  if (!(capacity > 0 && capacity <= original.capacity)) throw Error("capacityRange");
  if (!(purity > 0 && purity <= 1)) throw Error("purityRange");
  if (!(factor > 1 && factor <= original.factor)) throw Error("factorRange");
  if (!(recovery > 0 && recovery < 1)) throw Error("recoveryRange");
  if (!(Number.isFinite(velocity) && velocity > 0)) throw Error("velocityRange");
  // Fresh feeds and tear-stream initial estimates scale together.
  for (const stream of project.streams) {
    if (stream.state?.molar_flow) stream.state.molar_flow.value *= capacity / original.capacity;
  }
  const specs = project.units.find(u => u.id === original.column)!.specs!;
  specs.hk_recovery.value = recovery;
  specs.reflux_ratio_factor.value = factor;
  delete project.results;
  const { result } = await engine.simulate(project);
  if (!result.converged) throw Error("failed");
  const output = result.document.results as {
    units: Record<string, Record<string, Quantity>>; streams: Record<string, StreamResult>;
  };
  const top = project.streams.find(s => s.from.unit === original.column && s.from.port === "distillate")!;
  const product = output.streams[top.id];
  const actual = product.mole_fractions?.benzene;
  const unit = output.units[original.column];
  const stages = unit.stages.value;
  const duty = unit.reboiler_duty.value;
  // Total condenser, saturated distillate. Ideal gas estimate at distillate temperature.
  const flow = product.molar_flow!.value * (1 + unit.reflux_ratio.value);
  const volume = flow * 8.31446261815324 * product.temperature!.value / unit.pressure.value;
  const diameter = Math.sqrt(4 * volume / (Math.PI * velocity));
  if (actual == null || !(actual >= 0 && actual <= 1) || !Number.isFinite(duty)
      || ![diameter, stages].every(x => Number.isFinite(x) && x > 0)) throw Error("failed");
  return { actual, diameter, stages, duty, project: actual >= purity ? project : null };
}
