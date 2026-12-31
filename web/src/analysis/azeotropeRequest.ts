import type { StreamState } from "@/opd/types";

export type Split = "extractive" | "decanter";
export const commonFields = ["pressure", "purity", "recovery"] as const;
export const solventFields = ["solvent_temperature", "recycle_rate", "makeup_rate", "distillate_rate", "solvent_stage"] as const;
export const columnFields = ["stages", "feed_stage", "reflux_ratio"] as const;
export const stripperFields = ["stages", "boilup_ratio"] as const;
type Numbers = Partial<Record<string, number>>;
export interface SplitInputs {
  mode: Split;
  key: string;
  other: string;
  solvent: string;
  values: Numbers;
  columns: [Numbers, Numbers];
}

const positive = (v: number) => v > 0;
const integer = (min: number) => (v: number) => Number.isInteger(v) && v >= min;
const limits: Record<string, (v: number) => boolean> = {
  pressure: (v) => v >= 10000 && v <= 1000000,
  purity: (v) => v > 0.5 && v < 1,
  recovery: (v) => v > 0 && v <= 1,
  makeup_rate: (v) => v >= 0,
  solvent_stage: integer(2),
  feed_stage: integer(2),
  stages: integer(2),
};

export function validSplitValue(field: string, value: number | undefined, mode: Split): value is number {
  return value !== undefined && Number.isFinite(value)
    && (field === "stages" && mode === "extractive" ? integer(3) : limits[field] ?? positive)(value);
}

export function splitRequest(input: SplitInputs, source: StreamState | undefined, components: string[]) {
  const { mode, key, other, solvent, values, columns } = input;
  const extraction = mode === "extractive";
  const ids = extraction ? [key, other, solvent] : [key, other];
  if (ids.some((id) => !id || !components.includes(id)) || new Set(ids).size !== ids.length || components.length !== ids.length) {
    return { blocked: extraction ? "need_three" : "need_two" } as const;
  }
  const fractions = source?.mole_fractions;
  const a = fractions?.[key], b = fractions?.[other];
  const thermal = source?.temperature ? { temperature: source.temperature }
    : { vapor_fraction: source?.vapor_fraction?.value === 0 ? source.vapor_fraction : undefined };
  const state = thermal.temperature ?? thermal.vapor_fraction;
  if (!source?.pressure || !source.molar_flow || !state
    || source.pressure.unit !== "Pa" || source.molar_flow.unit !== "mol/s"
    || !validSplitValue("rate", source.molar_flow.value, mode) || !validSplitValue("feed_pressure", source.pressure.value, mode)
    || (thermal.temperature ? state.unit !== "K" || !validSplitValue("temperature", state.value, mode) : state.unit !== "1")
    || Object.keys(source.solids ?? {}).length
    || a === undefined || b === undefined || !(a > 0 && b > 0 && Math.abs(a + b - 1) <= 1e-10)
    || Object.entries(fractions ?? {}).some(([id, x]) => id !== key && id !== other && x !== 0)) {
    return { blocked: "need_feed" } as const;
  }
  const fields = [...commonFields, ...(extraction ? solventFields : ["decanter_temperature"])];
  const perColumn = extraction ? columnFields : stripperFields;
  if (fields.some((field) => !validSplitValue(field, values[field], mode))
    || columns.some((column) => perColumn.some((field) => !validSplitValue(field, column[field], mode)))) {
    return { blocked: "need_settings" } as const;
  }
  if (extraction) {
    if (values.solvent_stage! >= columns[0].feed_stage! || columns.some((c) => c.feed_stage! >= c.stages!)) {
      return { blocked: "tray_order" } as const;
    }
    if (values.distillate_rate! >= Math.min(source.molar_flow.value + values.makeup_rate!, source.molar_flow.value / values.purity!)
      || !Number.isFinite(source.molar_flow.value + values.makeup_rate! + values.recycle_rate!)) {
      return { blocked: "rate_range" } as const;
    }
  }
  const pick = (keys: readonly string[], v: Numbers) => Object.fromEntries(keys.map((k) => [k, v[k]!]));
  return { request: {
    mode, key, ...(extraction ? { solvent } : {}),
    feed: { ...thermal, pressure: source.pressure, molar_flow: source.molar_flow, mole_fractions: { [key]: a, [other]: b } },
    ...pick(fields, values), columns: columns.map((c) => pick(perColumn, c)),
    purity: values.purity!, recovery: values.recovery!,
  } } as const;
}

export type SplitRequest = NonNullable<ReturnType<typeof splitRequest>["request"]>;
