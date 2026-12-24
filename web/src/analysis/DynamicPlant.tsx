import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult, Column } from "@/engine/bootstrap";
import type { Component, Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { FieldHeading } from "./fields";
import { Card, Choice, KeyFigures, pointsOf, ToolLayout, useCalculation } from "./shared";
import { List } from "./StudyTools";

type Numbers = Record<string, number | undefined>;
type Settings = Record<string, number | string | undefined>;
interface Change { target?: string; value?: number; time?: number; ramp?: number; when?: string; measure?: string; level?: number }
interface Loop extends Numbers { measure?: never; output?: never }
interface Controller { measure?: string; output?: string; numbers: Loop }
export interface Setup {
  units: Record<string, Settings>;
  streams: Record<string, Settings>;
  outlets: Record<string, Settings>;
  changes: Change[];
  controllers: Controller[];
  duration: number;
  settle?: number;
}

/** [key, quantity, starting value]; without a starting value the field may stay empty. */
type Field = [string, string, number?];
const JACKET: Field[] = [["UA", "ua"], ["coolant_temperature", "temperature"], ["coolant_capacity_flow", "ua"], ["coolant_heat_capacity", "number"], ["wall_heat_capacity", "number"]];
export const UNIT_FIELDS: Record<string, { main: Field[]; more: Field[]; choices?: Record<string, string[]> }> = {
  flash: { main: [["diameter", "length", 1.5], ["length", "length", 3], ["level", "fraction", 0.5]], more: [...JACKET, ["transfer_kA", "molar_flow"], ["transfer_hA", "ua"]], choices: { heads: ["flat", "ellipsoidal"], position: ["upright", "lying"] } },
  cstr: { main: [["fill", "fraction", 0.8]], more: JACKET },
  pfr: { main: [["cells", "number", 20]], more: [] },
  heat_exchanger: { main: [["hot_volume", "volume", 0.1], ["cold_volume", "volume", 0.1], ["wall_heat_capacity", "number", 2e5], ["cells", "number", 10]], more: [] },
  distillation_column: {
    main: [["stage_holdup", "amount", 200], ["stage_time", "time", 5], ["drum_diameter", "length", 1.5], ["drum_length", "length", 3], ["sump_diameter", "length", 1.5], ["sump_length", "length", 3]],
    more: [["tray_area", "area"], ["weir_length", "length"], ["weir_height", "length"], ["condenser_UA", "ua"], ["vapour_volume", "volume"], ["reboiler_UA", "ua"], ["wall_heat_capacity", "number"]],
  },
};
export const STREAM_FIELDS: Record<string, Field[]> = {
  tank: [["diameter", "length", 1.5], ["length", "length", 3], ["level", "fraction", 0.5]],
  line: [["volume", "volume", 0.1], ["cells", "number", 20]],
  delay: [["volume", "volume", 0.1]],
};
const LOOP: Field[] = [["gain", "number", 1], ["integral_time", "time", 300], ["derivative_time", "time"], ["setpoint", ""], ["lower", ""], ["upper", ""], ["sensor_time", "time"], ["dead_time", "time"], ["actuator_time", "time"]];
const starting = (fields: Field[]): Settings => Object.fromEntries(fields.flatMap(([key, , value]) => (value === undefined ? [] : [[key, value]])));
const HELD: Record<string, [port: string, quantity: string][]> = { flash: [["vapor", "pressure"], ["liquid", "level"]], cstr: [["out", "level"]], distillation_column: [["distillate", "drum_level"], ["bottoms", "level"]] };
const VALUES: Record<string, string[]> = {
  flash: ["temperature", "pressure", "level"], cstr: ["temperature", "pressure", "level"], pfr: ["temperature"], heat_exchanger: ["hot_temperature", "cold_temperature", "duty"],
  distillation_column: ["top_temperature", "bottom_temperature", "pressure", "drum_level", "level"],
};
const INPUTS: Record<string, string[]> = { flash: ["duty"], cstr: ["duty"], pfr: ["duty"], distillation_column: ["duty", "reflux"], heater: ["duty"] };

export function newSetup(doc: Flowsheet): Setup {
  return { units: Object.fromEntries(doc.units.filter((u) => UNIT_FIELDS[u.type]).map((u) => [u.id, starting(UNIT_FIELDS[u.type].main)])), streams: {}, outlets: {}, changes: [{ time: 60 }], controllers: [], duration: 3600 };
}

/** The outlets whose flow the user can set: [stream, unit, port]. */
export function outletsOf(doc: Flowsheet, setup: Setup): [stream: string, unit: string, port: string][] {
  const units = doc.units.filter((u) => setup.units[u.id]).flatMap((u) => (HELD[u.type] ?? []).flatMap(([port]) => doc.streams.filter((s) => s.from.unit === u.id && s.from.port === port).map((s): [string, string, string] => [s.id, u.id, port])));
  return [...units, ...Object.entries(setup.streams).filter(([, s]) => s.model === "tank").map(([id]): [string, string, string] => [id, `in ${id}`, "out"])];
}

/** Keys of everything that can be measured and set, as the engine names them. */
export function keysOf(doc: Flowsheet, setup: Setup): { measure: string[]; put: string[] } {
  const parts = (id: string) => doc.components.map((c) => `stream:${id}:x:${c.id}`);
  const kinds = new Map(doc.units.map((u) => [u.id, u.type]));
  const feeds = doc.streams.filter((s) => kinds.get(s.from.unit) === "feed").map((s) => s.id);
  const measure = [
    ...doc.units.filter((u) => setup.units[u.id]).flatMap((u) => VALUES[u.type].map((v) => `unit:${u.id}:${v}`)),
    ...Object.entries(setup.streams).filter(([, s]) => s.model !== "delay").flatMap(([id, s]) => (s.model === "tank" ? ["temperature", "level"] : ["temperature"]).map((v) => `unit:in ${id}:${v}`)),
    ...doc.streams.flatMap((s) => [`stream:${s.id}:flow`, ...parts(s.id), ...(setup.streams[s.id] ? [`stream:${s.id}':flow`, ...parts(`${s.id}'`)] : [])]),
  ];
  const put = [
    ...feeds.flatMap((id) => [`feed:${id}:flow`, `feed:${id}:temperature`, ...doc.components.map((c) => `feed:${id}:x:${c.id}`)]),
    ...doc.units.flatMap((u) => (setup.units[u.id] || u.type === "heater" ? INPUTS[u.type] ?? [] : []).map((v) => `unit:${u.id}:${v}`)),
    ...doc.units.filter((u) => setup.units[u.id]?.UA || setup.units[u.id]?.condenser_UA).map((u) => `unit:${u.id}:coolant_temperature`),
    ...outletsOf(doc, setup).map(([, unit, port]) => `outlet:${unit}:${port}`),
    ...setup.controllers.map((_, k) => `setpoint:${k}`),
  ];
  return { measure, put };
}

const used = (settings: Settings) => Object.fromEntries(Object.entries(settings).filter(([, v]) => v !== undefined && v !== ""));

/** The engine's request (see `dynamic_plant.py`), SI units. */
export function plantRequest(doc: Flowsheet, setup: Setup): Record<string, unknown> {
  const kinds = new Map(doc.units.map((u) => [u.id, u.type]));
  return {
    units: Object.fromEntries(Object.entries(setup.units).map(([id, { position, ...given }]) => {
      // a tray with an area replaces the holdup and time constant
      const { stage_holdup, stage_time, ...rest } = given;
      const settings = kinds.get(id) === "distillation_column" && given.tray_area ? rest : { ...rest, stage_holdup, stage_time };
      return [id, { ...used(settings), ...(position === "lying" ? { horizontal: true } : {}) }];
    })),
    streams: Object.fromEntries(Object.entries(setup.streams).map(([id, s]) => [id, used(s)])),
    outlets: Object.fromEntries(Object.entries(setup.outlets).map(([id, s]) => [id, used(s)])),
    changes: setup.changes.map((c) => ({
      ...(c.target === "stop" ? { stop: true } : { target: c.target, value: c.value }),
      ...(c.when === "above" || c.when === "below" ? { when: { measure: c.measure, above: c.when === "above", value: c.level } } : { time: c.time ?? 0 }),
      ...(c.ramp && c.target !== "stop" ? { ramp: c.ramp } : {}),
    })),
    controllers: setup.controllers.map((c) => ({ measure: c.measure, output: c.output, ...used(c.numbers) })),
    duration: setup.duration, ...(setup.settle ? { settle: setup.settle } : {}),
  };
}

/** Name of the unit kind of a key's quantity, for display units. */
export function kindOf(key: string, doc: Flowsheet, setup: Setup, measures: (string | undefined)[] = []): string {
  const [group, name, ...rest] = key.split(":");
  const last = rest[rest.length - 1] ?? "";
  if (group === "setpoint") return measures[Number(name)] ? kindOf(measures[Number(name)]!, doc, setup) : "number";
  if (rest.includes("x")) return "fraction";
  if (group === "outlet") {
    const stream = outletsOf(doc, setup).find(([, unit, port]) => unit === name && port === last)?.[0];
    return stream && setup.outlets[stream]?.kind === "valve" ? "fraction" : "molar_flow";
  }
  if (last === "flow" || last === "reflux") return "molar_flow";
  if (last.endsWith("temperature")) return "temperature";
  if (last.endsWith("level")) return "length";
  return { pressure: "pressure", duty: "power", volume: "volume", filled: "fraction" }[last] ?? "number";
}

export function useKeyNames(components: Component[]) {
  const { t } = useTranslation();
  return (key: string): string => {
    const [group, name, ...rest] = key.split(":");
    if (key === "stop") return t("analysis.dynamic_plant.stop");
    if (group === "setpoint") return t("analysis.dynamic_plant.setpoint_of", { n: Number(name) + 1 });
    if (group === "outlet") return `${name} · ${t("analysis.dynamic_plant.outlet_of", { port: t(`analysis.dynamic_plant.ports.${rest[0]}`) })}`;
    const part = rest.indexOf("x");
    if (part >= 0) return `${name} · x ${components.find((c) => c.id === rest[part + 1])?.name ?? rest[part + 1]}`;
    return `${name} · ${t(`analysis.dynamic_plant.values.${rest[0]}`)}`;
  };
}

function Fields({ fields, value, onChange }: { fields: Field[]; value: Settings; onChange: (v: Settings) => void }) {
  const { t } = useTranslation();
  return fields.map(([key, kind]) => (
    <QuantityField key={key} label={t(`analysis.dynamic_plant.fields.${key}`)} name={kind} value={value[key] as number | undefined} onCommit={(v) => onChange({ ...value, [key]: v ?? undefined })} />
  ));
}

function KeyChoice({ label, value, keys, onChange }: { label: string; value?: string; keys: string[]; onChange: (key: string) => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const name = useKeyNames(doc.components);
  return (
    <label className="flex flex-col gap-1 text-sm text-muted">{label}
      <select className="h-7 w-full rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text" value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t("analysis.study.choose")}</option>
        {keys.map((k) => <option key={k} value={k}>{name(k)}</option>)}
      </select>
    </label>
  );
}

/** Units and streams that hold material and energy, with valves, controllers and a schedule (T471–T490). */
export function DynamicPlant() {
  const { t } = useTranslation();
  const text = (key: string, more = {}) => t(`analysis.dynamic_plant.${key}`, more);
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("dynamic_plant");
  const [setup, setSetup] = useState(() => newSetup(doc));
  const patch = (part: Partial<Setup>) => setSetup((old) => ({ ...old, ...part }));
  const { measure, put } = keysOf(doc, setup);
  const measures = setup.controllers.map((c) => c.measure);
  const kind = (key?: string) => (key ? kindOf(key, doc, setup, measures) : "number");
  const complete = setup.changes.every((c) => c.target && (c.target === "stop" || c.value !== undefined) && (!c.when || c.when === "time" || (c.measure && c.level !== undefined)))
    && setup.controllers.every((c) => c.measure && c.output && c.numbers.gain);
  const units = doc.units.filter((u) => setup.units[u.id]);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={complete ? undefined : text("incomplete")} onRun={() => void run(doc, plantRequest(doc, setup))} inputs={<>
      {units.length === 0 && <p className="text-xs text-subtle">{text("no_units")}</p>}
      {units.map((u) => {
        const given = setup.units[u.id], { main, more, choices } = UNIT_FIELDS[u.type];
        const set = (v: Settings) => patch({ units: { ...setup.units, [u.id]: v } });
        return (
          <details key={u.id} open={units.length === 1} className="flex flex-col gap-2 border-t border-border pt-2.5 text-sm">
            <summary className="cursor-pointer text-xs font-medium text-subtle">{u.id}{u.label ? ` · ${u.label}` : ""}</summary>
            <div className="mt-2 flex flex-col gap-2">
              <Fields fields={main} value={given} onChange={set} />
              {Object.entries(choices ?? {}).map(([key, options]) => (
                <Choice key={key} label={text(`fields.${key}`)} value={(given[key] as string) ?? options[0]} onChange={(v) => set({ ...given, [key]: v })} options={options.map((v) => ({ value: v, label: text(`options.${v}`) }))} />
              ))}
              {more.length > 0 && <details className="flex flex-col gap-2">
                <summary className="cursor-pointer text-xs font-medium text-subtle">{text("more")}</summary>
                <div className="mt-2 flex flex-col gap-2"><Fields fields={more} value={given} onChange={set} /><p className="text-xs text-subtle">{text(u.type === "distillation_column" ? "column_help" : "jacket_help")}</p></div>
              </details>}
            </div>
          </details>
        );
      })}
      <FieldHeading>{text("in_streams")}</FieldHeading>
      {Object.entries(setup.streams).map(([id, given]) => (
        <fieldset key={id} className="relative flex flex-col gap-2 border-t border-border pt-2.5">
          <legend className="sr-only">{id}</legend>
          <Choice label={id} value={given.model as string} options={[...Object.keys(STREAM_FIELDS), "none"].map((v) => ({ value: v, label: text(`options.${v}`) }))}
            onChange={(model) => {
              const { [id]: _old, ...others } = setup.streams;
              patch({ streams: model === "none" ? others : { ...setup.streams, [id]: { model, ...starting(STREAM_FIELDS[model]) } } });
            }} />
          <Fields fields={STREAM_FIELDS[given.model as string]} value={given} onChange={(v) => patch({ streams: { ...setup.streams, [id]: v } })} />
        </fieldset>
      ))}
      <Choice label={text("add_to_stream")} value="" onChange={(id) => id && patch({ streams: { ...setup.streams, [id]: { model: "tank", ...starting(STREAM_FIELDS.tank) } } })}
        options={[{ value: "", label: t("analysis.study.choose") }, ...doc.streams.filter((s) => !setup.streams[s.id]).map((s) => ({ value: s.id, label: s.id }))]} />
      <FieldHeading>{text("outlets")}</FieldHeading>
      {outletsOf(doc, setup).map(([id, unit, port]) => {
        const given = setup.outlets[id] ?? { kind: "hold" };
        const set = (v: Settings) => patch({ outlets: { ...setup.outlets, [id]: { ...v } } });
        return (
          <div key={id} className="flex flex-col gap-2">
            <Choice label={`${unit} · ${text(`ports.${port}`)}`} value={given.kind as string} options={["hold", "flow", "valve"].map((v) => ({ value: v, label: text(`options.${v}`) }))} onChange={(v) => set({ kind: v, ...(v === "valve" ? { opening: 0.5 } : {}) })} />
            {given.kind === "valve" && <Fields fields={[["opening", "fraction"], ["pressure_behind", "pressure"]]} value={given} onChange={set} />}
          </div>
        );
      })}
      <p className="text-xs text-subtle">{text("outlet_help")}</p>
      <List title={text("change")} items={setup.changes} onChange={(changes) => patch({ changes })} blank={{ time: 0 } as Change} max={12}>
        {(item, set) => <>
          <KeyChoice label={text("target")} value={item.target} keys={[...put.filter((k) => !setup.controllers.some((c) => c.output === k)), "stop"]} onChange={(target) => set({ target: target || undefined, value: undefined })} />
          {item.target !== "stop" && <QuantityField key={item.target ?? ""} label={text("new_value")} name={kind(item.target)} value={item.value} onCommit={(v) => set({ value: v ?? undefined })} />}
          <Choice label={text("when")} value={item.when ?? "time"} options={["time", "above", "below"].map((v) => ({ value: v, label: text(`options.when_${v}`) }))} onChange={(when) => set({ when })} />
          {!item.when || item.when === "time" ? <QuantityField label={text("at")} name="time" value={item.time} onCommit={(v) => set({ time: v ?? undefined })} /> : <>
            <KeyChoice label={text("measure")} value={item.measure} keys={measure} onChange={(key) => set({ measure: key || undefined, level: undefined })} />
            <QuantityField key={item.measure ?? ""} label={text("limit")} name={kind(item.measure)} value={item.level} onCommit={(v) => set({ level: v ?? undefined })} />
          </>}
          {item.target !== "stop" && <QuantityField label={text("ramp")} name="time" value={item.ramp} onCommit={(v) => set({ ramp: v ?? undefined })} />}
        </>}
      </List>
      <List title={text("controller")} items={setup.controllers} onChange={(controllers) => patch({ controllers })} blank={{ numbers: { gain: 1, integral_time: 300 } } as Controller} max={6}>
        {(item, set) => <>
          <KeyChoice label={text("measure")} value={item.measure} keys={measure} onChange={(key) => set({ measure: key || undefined, numbers: { ...item.numbers, setpoint: undefined } })} />
          <KeyChoice label={text("output")} value={item.output} keys={put} onChange={(key) => set({ output: key || undefined, numbers: { ...item.numbers, lower: undefined, upper: undefined } })} />
          {LOOP.map(([key, unit]) => (
            <QuantityField key={`${key}${key === "setpoint" ? item.measure : item.output}`} label={text(`fields.${key}`)} name={unit || kind(key === "setpoint" ? item.measure : item.output)} value={item.numbers[key]}
              onCommit={(v) => set({ numbers: { ...item.numbers, [key]: v ?? undefined } })} />
          ))}
        </>}
      </List>
      {setup.controllers.length > 0 && <p className="text-xs text-subtle">{text("controller_help")}</p>}
      <QuantityField label={text("duration")} name="time" value={setup.duration} onCommit={(v) => v && patch({ duration: v })} />
      <QuantityField label={text("settle")} name="time" value={setup.settle} onCommit={(v) => patch({ settle: v ?? undefined })} />
      <p className="text-xs text-subtle">{text("help")}</p>
    </>}>
      {(result) => <PlantResponse result={result} doc={doc} />}
    </ToolLayout>
  );
}

const COLORS = [1, 2, 3, 4, 5, 6];

function PlantResponse({ result, doc }: { result: AnalysisResult; doc: Flowsheet }) {
  const { t } = useTranslation();
  const units = useUnits();
  const name = useKeyNames(doc.components);
  const c = result.columns!;
  const v = result.values as Record<string, { value: number }>;
  const time = c.time;
  const showTime = (x: number) => units.toDisplay("time", x);
  const moving = (column: Column) => {
    const values = column.values.filter((x): x is number => x !== null);
    return Math.max(...values) - Math.min(...values) > 1e-5 * Math.max(1e-9, ...values.map(Math.abs));
  };
  const chart = (title: string, keys: string[], kind: string) => {
    const lines: Line[] = keys.filter((k) => c[k]).map((k, n) => ({ id: k, name: name(k), color: `var(--opd-series-${COLORS[n % COLORS.length]})`, dashed: n >= COLORS.length, points: pointsOf(time, c[k], showTime, (y) => units.toDisplay(kind, y)) }));
    const unit = units.unit(kind);
    return lines.length > 0 && <Card key={title} title={title}><XYChart title={title} xLabel={t("analysis.pid.time", { unit: units.unit("time") })} yLabel={unit === "–" ? title : unit} lines={lines} /></Card>;
  };
  const keys = Object.keys(c);
  const groups = [...new Set(keys.filter((k) => k.startsWith("unit:")).map((k) => k.split(":")[1]))].flatMap((unit) => {
    const own = keys.filter((k) => k.startsWith(`unit:${unit}:`));
    const end = (k: string) => k.slice(`unit:${unit}:`.length);
    return [
      chart(`${unit} · ${t("flowsheet.specs.temperature")}`, own.filter((k) => end(k).endsWith("temperature") && !(end(k) === "temperature" && own.some((o) => end(o) === "top_temperature" || end(o) === "hot_temperature"))), "temperature"),
      chart(`${unit} · ${t("flowsheet.specs.pressure")}`, own.filter((k) => end(k) === "pressure" && moving(c[k])), "pressure"),
      chart(`${unit} · ${t("analysis.dynamic_plant.values.level")}`, own.filter((k) => end(k).endsWith("level") && c[k].values.some((x) => x)), "length"),
    ];
  });
  const streams = [...new Set(keys.filter((k) => k.startsWith("stream:")).map((k) => k.split(":")[1]))];
  const parts = streams.filter((s) => doc.components.some((q) => moving(c[`stream:${s}:x:${q.id}`]))).slice(0, 6);
  const events = (result as unknown as { events?: { time: number; target: string | null }[] }).events ?? [];
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.dynamic_plant.end_time"), kind: "time", value: v.end_time.value },
        { label: t("analysis.dynamic_plant.material_error"), kind: "number", value: v.material_error.value, digits: 2 },
        { label: t("analysis.dynamic_plant.energy_error"), kind: "number", value: v.energy_error.value, digits: 2 }]} />
      {events.length > 0 && <Card title={t("analysis.dynamic_plant.events")}>
        <ul className="flex flex-col gap-1 text-sm">{events.map((e, k) => <li key={k}><span className="num">{showTime(e.time).toPrecision(5)} {units.unit("time")}</span> · {name(e.target ?? "stop")}</li>)}</ul>
      </Card>}
      <div className="grid gap-4 2xl:grid-cols-2">
        {groups}
        {chart(t("analysis.dynamic_plant.flows"), streams.map((s) => `stream:${s}:flow`).filter((k) => moving(c[k])), "molar_flow")}
        {parts.map((s) => chart(`${s} · ${t("analysis.dynamic_plant.composition")}`, doc.components.map((q) => `stream:${s}:x:${q.id}`), "fraction"))}
      </div>
    </>
  );
}
