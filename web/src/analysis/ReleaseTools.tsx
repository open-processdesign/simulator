import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { Flowsheet } from "@/opd/types";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { FieldHeading } from "./fields";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
import { List } from "./StudyTools";

const HOUR = 3600, MG_L = 1e-3;
type Quantity = { value: number; unit: string } | null;
const NONE = "none";

/** Outlets of the flowsheet with what the user chose for each. */
function useOutlets(document: Pick<Flowsheet, "units">, start: string) {
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const outlets = document.units.filter((u) => u.type === "product");
  const name = (id: string) => {
    const label = document.units.find((u) => u.id === id)?.label;
    return label && label !== id ? `${id} · ${label}` : id;
  };
  const of = (id: string) => chosen[id] ?? start;
  return { outlets, name, of, choose: (id: string, value: string) => setChosen({ ...chosen, [id]: value }) };
}

type Limit = { outlet: string; what: string; max: number };
type Check = { metric: string; component: string | null; max: Quantity; actual: Quantity; exceeded: boolean | null };
type Characterised = { outlet: string; stream: string; type: string; totals: Record<string, Quantity>; components: Record<string, Record<string, Quantity>>; missing: { component?: string; field: string }[]; limits: Check[] };

/** Amount, organic load and heating value of the waste outlets, with the user's limits (T268). */
export function Waste() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("waste");
  const { outlets, name: outletName, of, choose } = useOutlets(document, NONE);
  const [hours, setHours] = useState(8000);
  const [limits, setLimits] = useState<Limit[]>([]);
  const name = (key: string) => t(`analysis.waste.${key}`);
  const component = (id: string) => document.components.find((c) => c.id === id)?.name ?? id;
  const wastes = outlets.filter((u) => of(u.id) !== NONE);
  const what = [...["total_organic_carbon", "theoretical_oxygen_demand"].map((value) => ({ value, label: name(value) })), ...document.components.map((c) => ({ value: `c:${c.id}`, label: c.name }))];
  // A limit for an outlet that is no longer a waste, or for a deleted component, does not count.
  const valid = limits.filter((l) => wastes.some((u) => u.id === l.outlet) && what.some((w) => w.value === l.what));
  const request = (id: string) => ({ type: of(id), limits: valid.filter((l) => l.outlet === id).map((l) => ({ max: l.max, ...(l.what.startsWith("c:") ? { metric: "concentration", component: l.what.slice(2) } : { metric: l.what }) })) });
  const mgL = (q: Quantity | undefined) => (q ? show("number", q.value / MG_L, q.value / MG_L < 10 ? 2 : 0) : "–");
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? (wastes.length ? undefined : name("need_outlet"))}
      onRun={() => void run(document, { operating_time: hours * HOUR, outlets: Object.fromEntries(wastes.map((u) => [u.id, request(u.id)])) })}
      inputs={<>
        <FieldHeading>{name("outlets")}</FieldHeading>
        {outlets.map((u) => <Choice key={u.id} label={outletName(u.id)} value={of(u.id)} onChange={(v) => choose(u.id, v)} options={[NONE, "liquid", "gas", "solid", "mixed"].map((value) => ({ value, label: name(`types.${value}`) }))} />)}
        <QuantityField label={t("analysis.utilities.hours")} name="number" value={hours} onCommit={(v) => v && setHours(v)} />
        {wastes.length > 0 && <List title={name("limit")} items={limits} onChange={setLimits} max={30} blank={{ outlet: wastes[0].id, what: "total_organic_carbon", max: 0.05 }}>
          {(item, set) => <>
            <Choice label={name("outlet")} value={item.outlet} onChange={(outlet) => set({ outlet })} options={wastes.map((u) => ({ value: u.id, label: outletName(u.id) }))} />
            <Choice label={name("what")} value={item.what} onChange={(v) => set({ what: v })} options={what} />
            <QuantityField label={name("max")} name="number" value={item.max / MG_L} onCommit={(v) => v !== null && v >= 0 && set({ max: v * MG_L })} />
          </>}
        </List>}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => (result as unknown as { outlets: Characterised[] }).outlets.map((o) => (
        <Card key={o.outlet} title={`${outletName(o.outlet)} (${o.stream})`}>
          <KeyFigures items={[{ label: name("annual_mass"), kind: "emission", value: o.totals.annual_mass?.value ?? null, digits: 1 }, { label: name("annual_volume"), kind: "number", value: o.totals.annual_volume?.value ?? null, digits: 0 },
            { label: name("total_organic_carbon_mg"), kind: "number", value: o.totals.total_organic_carbon ? o.totals.total_organic_carbon.value / MG_L : null, digits: 0 },
            { label: name("theoretical_oxygen_demand_mg"), kind: "number", value: o.totals.theoretical_oxygen_demand ? o.totals.theoretical_oxygen_demand.value / MG_L : null, digits: 0 },
            { label: name("heating_value"), kind: "number", value: o.totals.higher_heating_value ? o.totals.higher_heating_value.value / 1e6 : null, digits: 2 }]} />
          {o.limits.length > 0 && <Grid headers={[name("limit"), name("verdict"), `${name("actual")} [mg/L]`, `${name("max_short")} [mg/L]`]}
            rows={o.limits.map((l, k) => ({ key: String(k), cells: [l.component ? component(l.component) : name(l.metric),
              <span key="v" className={l.exceeded ? "font-medium text-error" : "text-muted"}>{name(l.exceeded === null ? "unknown" : l.exceeded ? "exceeded" : "kept")}</span>, mgL(l.actual), mgL(l.max)] }))} />}
          <Grid headers={[name("component"), name("fraction"), `${name("concentration")} [mg/L]`, `${name("annual_mass")} [${units.unit("emission")}]`]}
            rows={Object.entries(o.components).filter(([, c]) => c.mass_fraction?.value !== 0).map(([id, c]) => ({ key: id, cells: [component(id), c.mass_fraction ? show("fraction", c.mass_fraction.value, 5) : "–", mgL(c.concentration),
              c.annual_mass ? show("emission", c.annual_mass.value, 2) : "–"] }))} />
          {o.missing.length > 0 && <p className="text-xs text-warn-text">{name("missing")}: {[...new Set(o.missing.map((m) => `${m.component ? `${component(m.component)} ` : ""}${name(`fields.${m.field}`)}`))].join(", ")}</p>}
        </Card>
      ))}
    </ToolLayout>
  );
}

type Release = { source: "vented" | "burned" | "water" | "utility"; id: string; medium: "air" | "water"; annual_mass: Record<string, { value: number }>; total_mass: { value: number }; outlet?: string };
type Inventory = { sources: Release[]; totals: Record<"air" | "water", Record<string, { value: number }>>; complete: boolean; missing: { source: string; id: string }[] };
/** Substances that the engine can add to those of the flowsheet. */
const FORMED: Record<string, string> = { "124-38-9": "CO₂", "7732-18-5": "H₂O", "7446-09-5": "SO₂" };

/** What the plant releases to air and water in a year (T269). */
export function Emissions() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("emissions");
  const { outlets, name: outletName, of, choose } = useOutlets(document, "product");
  const [hours, setHours] = useState(8000);
  const name = (key: string) => t(`analysis.emissions.${key}`);
  const substance = (id: string) => document.components.find((c) => c.cas === id || c.id === id)?.name ?? FORMED[id] ?? id;
  const unit = `[${units.unit("emission")}]`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run(document, { operating_time: hours * HOUR, outlets: Object.fromEntries(outlets.map((u) => [u.id, of(u.id)])) })}
      inputs={<>
        <FieldHeading>{name("outlets")}</FieldHeading>
        {outlets.map((u) => <Choice key={u.id} label={outletName(u.id)} value={of(u.id)} onChange={(v) => choose(u.id, v)} options={["product", "vented", "burned", "water", "other"].map((value) => ({ value, label: name(`fates.${value}`) }))} />)}
        <QuantityField label={t("analysis.utilities.hours")} name="number" value={hours} onCommit={(v) => v && setHours(v)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Inventory;
        const sum = (medium: "air" | "water") => Object.values(r.totals[medium]).reduce((a, q) => a + q.value, 0);
        return (
          <>
            <KeyFigures items={(["air", "water"] as const).map((medium) => ({ label: name(`to_${medium}`), kind: "emission", value: sum(medium), digits: 1 }))} />
            {!r.complete && <p className="text-sm text-warn-text">{name("incomplete")}{r.missing.length ? ` (${[...new Set(r.missing.map((m) => m.id))].join(", ")})` : ""}</p>}
            {(["air", "water"] as const).filter((medium) => Object.keys(r.totals[medium]).length).map((medium) => (
              <Card key={medium} title={name(`to_${medium}`)}>
                <Grid headers={[name("substance"), "CAS", `${name("amount")} ${unit}`]}
                  rows={Object.entries(r.totals[medium]).filter(([, q]) => q.value > 0).sort((a, b) => b[1].value - a[1].value).map(([id, q]) => ({ key: id, cells: [substance(id), /^\d+-\d\d-\d$/.test(id) ? id : "–", show("emission", q.value, 3)] }))} />
              </Card>
            ))}
            <Card title={name("sources")}>
              <Grid headers={[name("source"), name("origin"), `${name("amount")} ${unit}`]}
                rows={r.sources.filter((s) => s.total_mass.value > 0).map((s) => ({ key: s.source + s.id, cells: [name(`from.${s.source}`), s.source === "utility" ? t(`analysis.utilities.names.${s.id}`, { defaultValue: s.id }) : `${outletName(s.outlet!)} (${s.id})`, show("emission", s.total_mass.value, 3)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
