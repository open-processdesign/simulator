import type { TFunction } from "i18next";
import type { Flowsheet, Quantity } from "@/opd/types";
import type { RunResults, RunState } from "@/state/RunProvider";
import type { Asked } from "./findStep";
import { traceName } from "./traceName";

/** The step of a stream that gives each property (T1409); steps of one property differ by method after the name. */
const STEP: Record<string, string> = {
  vapor_fraction: "stream.phases", molar_mass: "stream.molar_mass", mass_flow: "stream.molar_mass", mass_fraction: "stream.molar_mass",
  molar_enthalpy: "stream.enthalpy", enthalpy_flow: "stream.enthalpy", density: "stream.density", volumetric_flow: "stream.density",
  molar_heat_capacity: "stream.heat_capacity",
};

/** Steps of the streams come with a run; a file has none. */
export const streamTraces = (run: RunState) => (run.state === "done" ? run.traces : undefined);

/**
 * Where a number of a stream comes from: its own steps, or those of the unit that it leaves, which sets its state.
 * `component` names a mole fraction.
 */
export function streamAsked(t: TFunction, doc: Flowsheet, results: RunResults, traces: ReturnType<typeof streamTraces>, id: string, name: string, value?: number, component?: string): Asked {
  const stream = doc.streams.find((s) => s.id === id)!;
  const from = doc.units.find((u) => u.id === stream.from.unit);
  const own = traces?.[`stream/${id}`], step = STEP[name];
  const given = component ? stream.state?.mole_fractions?.[component] : (stream.state?.[name as "temperature"] as Quantity | undefined)?.value;
  return {
    id, label: id, name, value,
    entered: from?.type === "feed" && given !== undefined && given === value,
    needsRun: !!step && !own,
    sources: [...(step ? [{ label: traceName(t, `stream/${id}`), trace: own, step }] : []), { label: stream.from.unit, trace: results.traces?.[stream.from.unit] }],
  };
}
