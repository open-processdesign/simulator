import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { Component } from "@/opd/types";
import { FieldHeading } from "./fields";
import { Choice } from "./shared";

type Values = Record<string, number | null>;
interface Feed { flows: Record<string, number>; values: Values }
export interface Extras { feeds: Feed[]; withdrawal: Values; jacket: string; coolant: Values; control: boolean }
export const NO_EXTRAS: Extras = { feeds: [], withdrawal: {}, jacket: "none", control: false,
  coolant: { coefficient: 500, area: 5, inlet_temperature: 290, flow: 1, heat_capacity: 4180, setpoint: 350, gain: 10, integral_time: 300, lowest: 278, highest: 400 } };

const given = (values: Values) => Object.fromEntries(Object.entries(values).filter(([, v]) => v !== null && v !== undefined));
const pick = (values: Values, keys: string[]) => given(Object.fromEntries(keys.map((k) => [k, values[k] ?? null])));

/** Feeds, withdrawal, jacket and vessel for the request of the batch reactor (T404-T406); nothing when none is set. */
export function extrasRequest(extras: Extras, jacket: boolean): Record<string, unknown> {
  const { feeds, withdrawal, coolant } = extras;
  return {
    ...(feeds.length ? { feeds: feeds.map((f) => ({ flows: f.flows, ...given(f.values) })) } : {}),
    ...(withdrawal.rate ? { withdrawal: pick(withdrawal, ["rate", "start", "end"]) } : {}),
    ...pick(withdrawal, ["vessel_volume"]),
    ...(jacket ? pick(coolant, ["wall_heat_capacity"]) : {}),
    ...(jacket && extras.jacket !== "none" ? { jacket: { kind: extras.jacket, ...pick(coolant, ["coefficient", coolant.diameter ? "diameter" : "area", "inlet_temperature", "flow", "heat_capacity", ...(extras.jacket === "jacket" ? ["mass"] : [])]),
      ...(extras.control ? { control: pick(coolant, ["setpoint", "gain", "integral_time", "lowest", "highest"]) } : {}) } } : {}),
  };
}

export function BatchExtras({ components, value, onChange, jacket }: { components: Component[]; value: Extras; onChange: (v: Extras) => void; jacket: boolean }) {
  const { t } = useTranslation();
  const text = (key: string) => t(`analysis.semibatch.${key}`);
  const fields = (values: Values, set: (v: Values) => void, list: [string, string][]) => list.map(([key, kind]) => (
    <QuantityField key={key} label={text(key)} name={kind} value={values[key] ?? undefined} onCommit={(v) => set({ ...values, [key]: v })} />
  ));
  const feed = (k: number, part: Partial<Feed>) => onChange({ ...value, feeds: value.feeds.map((f, j) => (j === k ? { ...f, ...part } : f)) });
  const coolant = (v: Values) => onChange({ ...value, coolant: v });
  return (
    <>
      <FieldHeading>{text("feeds")}</FieldHeading>
      {value.feeds.map((f, k) => (
        <fieldset key={k} className="flex flex-col gap-2 rounded-sm border border-border p-2.5">
          <div className="flex items-center justify-between text-xs font-medium text-subtle">{t("analysis.semibatch.feed_n", { n: k + 1 })}
            <Button type="button" variant="ghost" size="sm" aria-label={t("analysis.semibatch.remove_feed", { n: k + 1 })} onClick={() => onChange({ ...value, feeds: value.feeds.filter((_, j) => j !== k) })}><Trash2 aria-hidden /></Button>
          </div>
          {components.map((c) => (
            <QuantityField key={c.id} label={c.name} name="molar_flow" value={f.flows[c.id]} onCommit={(v) => {
              const { [c.id]: _old, ...rest } = f.flows;
              feed(k, { flows: v === null ? rest : { ...rest, [c.id]: v } });
            }} />
          ))}
          {fields(f.values, (values) => feed(k, { values }), [["temperature", "temperature"], ["start", "time"], ["end", "time"]])}
        </fieldset>
      ))}
      <Button type="button" variant="secondary" size="sm" className="self-start" onClick={() => onChange({ ...value, feeds: [...value.feeds, { flows: {}, values: { temperature: 298.15 } }] })}>{text("add_feed")}</Button>
      <FieldHeading>{text("vessel")}</FieldHeading>
      {fields(value.withdrawal, (withdrawal) => onChange({ ...value, withdrawal }), [["vessel_volume", "volume"], ["rate", "volumetric_flow"], ...(value.withdrawal.rate ? [["start", "time"], ["end", "time"]] as [string, string][] : [])])}
      {jacket && <>
        <FieldHeading>{text("cooling")}</FieldHeading>
        <Choice label={text("jacket")} value={value.jacket} onChange={(kind) => onChange({ ...value, jacket: kind })} options={["none", "jacket", "coil"].map((v) => ({ value: v, label: text(`jacket_${v}`) }))} />
        {value.jacket !== "none" && <>
          {fields(value.coolant, coolant, [["coefficient", "htc"], ["area", "area"], ["diameter", "length"], ["inlet_temperature", "temperature"], ["flow", "mass_flow"], ["heat_capacity", "specific_heat"],
            ...(value.jacket === "jacket" ? [["mass", "mass"]] as [string, string][] : []), ["wall_heat_capacity", "number"]])}
          <label className="flex items-center gap-2 text-sm text-muted">
            <input type="checkbox" checked={value.control} onChange={(e) => onChange({ ...value, control: e.target.checked })} />{text("control")}
          </label>
          {value.control && fields(value.coolant, coolant, [["setpoint", "temperature"], ["gain", "number"], ["integral_time", "time"], ["lowest", "temperature"], ["highest", "temperature"]])}
          <p className="text-xs text-subtle">{text("cooling_help")}</p>
        </>}
      </>}
    </>
  );
}
