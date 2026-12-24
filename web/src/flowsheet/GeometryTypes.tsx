import { useTranslation } from "react-i18next";
import { DOUBLE_PIPE } from "@/analysis/models/heat";
import type { ChoiceField, Field, NumberField } from "@/analysis/models/types";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";

type Geometry = { type: string } & Record<string, number | string>;
type Input = NumberField | ChoiceField;

const isInput = (f: Field): f is Input => "key" in f && !f.when && ("kind" in f || "options" in f);
const numbers = (fields: Record<string, [kind: string, start?: number, whole?: true]>): Input[] => Object.entries(fields).map(([key, [kind, start, whole]]) => ({ key, kind, start, whole }));

/** Exchanger types beside Kern's shell-and-tube bundle: their fields, and where the texts of the fields are. */
const TYPES: Record<string, { fields: Input[]; texts: string[] }> = {
  double_pipe: { texts: ["analysis.double_pipe", "quantities"], fields: DOUBLE_PIPE.fields.filter(isInput).filter((f) => f.key !== "max_pressure_drop")
    .map((f) => (f.key === "hairpins" ? { ...f, start: 4 } : f.key === "branches" ? { ...f, start: 1 } : f) as Input) },
  plate: { texts: ["analysis.plate"], fields: numbers({ plates: ["number", 21, true], plate_width: ["length", 0.5], plate_length: ["length", 1.5], chevron_angle: ["number", 45],
    corrugation_depth: ["diameter", 0.003], corrugation_pitch: ["diameter", 0.01], plate_thickness: ["diameter", 0.0006], wall_conductivity: ["conductivity", 16], port_diameter: ["diameter", 0.1],
    fouling_hot: ["fouling", 0], fouling_cold: ["fouling", 0] }) },
  bell_delaware: { texts: ["analysis.shell_tube", "exchanger_types", "flowsheet.geometry_fields"], fields: [
    { key: "tube_side", options: ["cold", "hot"], start: "cold" }, { key: "layout", options: ["triangular", "square"], start: "triangular" },
    ...numbers({ tube_passes: ["number", 1, true], tube_count: ["number", 160, true], shell_inner_diameter: ["length", 0.4], tube_outer_diameter: ["diameter", 0.019], tube_inner_diameter: ["diameter", 0.0148],
      tube_length: ["length", 4], pitch: ["diameter", 0.0254], baffle_spacing: ["length", 0.2], baffle_cut: ["fraction", 0.25], bundle_clearance: ["diameter", 0.015],
      shell_baffle_clearance: ["diameter"], tube_baffle_clearance: ["diameter"], seal_strips: ["number", 0, true], wall_conductivity: ["conductivity", 45], fouling_tube: ["fouling", 0], fouling_shell: ["fouling", 0] })] },
};

export const geometryType = (unit: Unit) => (unit.options?.geometry as Geometry | undefined)?.type;

/** Chooses a geometry that gives U, area and pressure drops to the exchanger (T418, T422, T423). */
export function GeometryTypes({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const type = geometryType(unit);
  const geometry = unit.options?.geometry as Geometry | undefined;
  if (geometry && !type) return null; // a shell-and-tube bundle is on
  const set = (next: Geometry | undefined) => dispatch({ type: "set_options", id: unit.id, options: { geometry: next } });
  const choose = (next: string) => {
    if (!next) return set(undefined);
    set({ type: next, ...Object.fromEntries(TYPES[next].fields.flatMap((f) => (f.start === undefined ? [] : [[f.key, f.start]]))) });
  };
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("exchanger_types.label")}</legend>
      <label className="flex items-center justify-between gap-2 text-sm text-muted">
        {t("exchanger_types.type")}
        <select value={type ?? ""} onChange={(e) => choose(e.target.value)}
          className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
          <option value="">{t("exchanger_types.none")}</option>
          {Object.keys(TYPES).map((name) => <option key={name} value={name}>{t(`exchanger_types.${name}`)}</option>)}
        </select>
      </label>
      {geometry && type && TYPES[type] && <Fields type={type} geometry={geometry} set={set} />}
      {type === "bell_delaware" && <p className="text-xs text-subtle">{t("analysis.shell_tube.clearance_help")}</p>}
      {type && <p className="text-xs text-subtle">{t("exchanger_types.hint")}</p>}
    </fieldset>
  );
}

function Fields({ type, geometry, set }: { type: string; geometry: Geometry; set: (next: Geometry) => void }) {
  const { t } = useTranslation();
  const { fields, texts } = TYPES[type];
  const label = (key: string): string => t(texts.map((path) => `${path}.${key}`));
  return fields.map((f) => ("options" in f ? (
    <label key={f.key} className="flex items-center justify-between gap-2 text-sm text-muted">
      {label(f.key)}
      <select value={String(geometry[f.key] ?? f.start)} onChange={(e) => set({ ...geometry, [f.key]: e.target.value })}
        className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
        {f.options.map((o) => <option key={o} value={o}>{label(f.key === "layout" ? o : `${f.key}_${o}`)}</option>)}
      </select>
    </label>
  ) : (
    <QuantityField key={f.key} label={label(f.key)} name={f.kind} value={geometry[f.key] as number | undefined}
      onCommit={(v) => {
        const next = { ...geometry };
        if (v === null) delete next[f.key];
        else next[f.key] = f.whole ? Math.round(v) : v;
        set(next);
      }} />
  )));
}
