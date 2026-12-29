import { useState } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { ComponentSearch, useComponentNames } from "@/components/ComponentSearch";
import { InputNumber, InputRow, InputTable, tableInput } from "@/components/InputTable";
import { Button } from "@/components/ui/button";
import { useDraftText } from "@/components/useDraftText";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import { massFractions, meanMolarMass, moleFractions, withoutMolarMass } from "@/opd/mass";
import type { Flowsheet, StreamResult, StreamState, Unit } from "@/opd/types";
import { feedState } from "@/state/feedState";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";
import { conversion } from "@/units/units";
import { useUnits } from "@/units/UnitSetProvider";
import { specUnit } from "./catalog";

const temperatureUnits = (["METRIC", "SI", "ENGLISH"] as const).map((set) => conversion("temperature", set));
const pressureUnits = [
  { unit: "atm", toDisplay: (pa: number) => pa / 101325, fromDisplay: (atm: number) => atm * 101325 },
  ...(["SI", "METRIC", "ENGLISH"] as const).map((set) => conversion("pressure", set)),
];
const flowUnits = [
  ...(["METRIC", "SI", "ENGLISH"] as const).map((set) => ({ ...conversion("molar_flow", set), mass: false })),
  ...(["METRIC", "SI", "ENGLISH"] as const).map((set) => ({ ...conversion("mass_flow", set), mass: true })),
];
const FRACTION_TOLERANCE = 1e-6;
const sumOf = (values: Record<string, number>) => Object.values(values).reduce((sum, value) => sum + value, 0);

function mentions(value: unknown, id: string): boolean {
  if (value === id) return true;
  if (!value || typeof value !== "object") return false;
  return Object.entries(value).some(([key, entry]) => key === id || mentions(entry, id));
}

/** The engine sees the normal stream contract and the same property data as a full run. */
export function feedPreview(doc: Flowsheet, unit: Unit, state: StreamState): Flowsheet {
  return {
    format: doc.format, version: doc.version, name: unit.id, components: doc.components, thermo: doc.thermo,
    units: [{ id: "Feed", type: "feed", ...(unit.thermo ? { thermo: unit.thermo } : {}) }, { id: "Product", type: "product" }],
    streams: [{ id: "S1", from: { unit: "Feed", port: "out" }, to: { unit: "Product", port: "in" }, state }],
  };
}

type Field = "temperature" | "pressure" | "vapor_fraction" | "molar_flow";

export function FeedWindow({ unit, plantResult }: { unit: Unit; plantResult?: StreamResult }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { client, status } = useEngine();
  const labels = useComponentNames();
  const units = useUnits();
  const state = feedState(doc, unit) ?? {};
  const stream = doc.streams.find((s) => s.from.unit === unit.id);
  const fractions = state.mole_fractions ?? {};
  const included = new Set(Object.keys(fractions));
  const components = doc.components.filter((c) => included.has(c.id));
  const unknownMass = withoutMolarMass(components);
  const mean = unknownMass.length ? undefined : meanMolarMass(fractions, components);
  const [name, setName] = useDraftText(unit.label ?? "");
  // The table starts with °C, atm and kmol/h, or with the units of the English set.
  const english = units.set === "ENGLISH";
  const [temperatureChoice, chooseTemperature] = useState(english ? 2 : 0);
  const [pressureChoice, choosePressure] = useState(english ? 3 : 0);
  const [flowChoice, chooseFlow] = useState(english ? 2 : 0);
  const [basis, chooseBasis] = useState<"mole" | "mass">("mole");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<{ input: string; result?: StreamResult }>();
  const temperature = temperatureUnits[temperatureChoice];
  const pressure = pressureUnits[pressureChoice];
  const flow = flowUnits[flowChoice];
  const mass = basis === "mass" && !unknownMass.length;
  const shown = mass ? massFractions(fractions, components) : fractions;
  const sum = sumOf(shown);
  const sumOk = Math.abs(sum - 1) <= FRACTION_TOLERANCE;
  const missing = [
    ...(!state.temperature && !state.vapor_fraction ? [t("feed_window.thermal")] : []),
    ...(!state.pressure ? [t("flowsheet.specs.pressure")] : []),
    ...(!state.molar_flow ? [t("feed_window.flow")] : []),
    ...(!components.length || !sumOk ? [t("feed_window.fractions")] : []),
  ];

  const previewDoc = feedPreview(doc, unit, state);
  const input = JSON.stringify(previewDoc);
  const result = preview?.input === input ? preview.result ?? plantResult : plantResult;
  const flash = async () => {
    if (!client || busy) return;
    setBusy(true);
    try {
      const { result: answer } = await client.simulate(previewDoc);
      const solved = answer.converged ? (answer.document.results as RunResults | undefined)?.streams.S1 : undefined;
      setPreview({ input, result: solved });
    } catch {
      setPreview({ input });
    } finally {
      setBusy(false);
    }
  };

  const save = (next: StreamState) => dispatch({ type: "set_feed_state", id: unit.id, state: next });
  const setField = (field: Field, value: number | null) => {
    if (value !== null && (!Number.isFinite(value) || value < 0 ||
        (value === 0 && (field === "temperature" || field === "pressure")) ||
        (field === "vapor_fraction" && value > 1))) {
      setNotice(t("feed_window.range"));
      return false;
    }
    const next = { ...state };
    delete next[field];
    if (value !== null) {
      if (field === "temperature") delete next.vapor_fraction;
      if (field === "vapor_fraction") delete next.temperature;
      next[field] = { value, unit: specUnit(field) };
    }
    setNotice("");
    save(next);
    return true;
  };

  const setComposition = (values: Record<string, number>) => {
    const x = mass ? moleFractions(values, components) : values;
    if (Object.values(x).some((v) => !Number.isFinite(v) || v < 0 || v > 1)) {
      setNotice(t("feed_window.range"));
      return false;
    }
    setNotice("");
    save({ ...state, mole_fractions: x });
    return true;
  };
  const remove = (id: string, name: string) => {
    const used = doc.streams.some((s) => s !== stream && mentions(s.state?.mole_fractions, id))
      || doc.units.some((u) => u !== unit && mentions(u.options, id))
      || mentions(doc.thermo, id) || doc.units.some((u) => mentions(u.thermo, id));
    const { [id]: _removed, ...remaining } = fractions;
    save({ ...state, mole_fractions: remaining });
    setNotice(t(used ? "feed_window.used_elsewhere" : "feed_window.kept", { name }));
  };

  const number = (v: number, digits = 6) => formatNumber(v, i18n.resolvedLanguage, digits);
  const calculated = (value: number | undefined, suffix = "") => <output className="block rounded-sm bg-surface-muted px-2 py-1 text-muted">
    {value === undefined ? "—" : [value.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 6 }), suffix, "·", t("feed_window.calculated")].filter(Boolean).join(" ")}
  </output>;
  const unitSelect = (label: string, choices: { unit: string }[], chosen: number, onChange: (value: number) => void) =>
    <select aria-label={label} value={chosen} className="h-8 max-w-[50%] rounded-sm border border-border-strong bg-surface text-sm"
      onChange={(e) => onChange(Number(e.target.value))}>
      {choices.map(({ unit: suffix }, i) => <option key={suffix} value={i}>{suffix}</option>)}
    </select>;
  const temperatureLabel = t("flowsheet.specs.temperature");
  const pressureLabel = t("flowsheet.specs.pressure");
  const vapourLabel = t("flowsheet.specs.vapor_fraction");
  const flowLabel = t("feed_window.flow");
  const compositionLabel = t("feed_window.composition_unit");
  const nameLabel = t("feed_window.name");
  const addLabel = t("feed_window.add_component");

  return <>
    <InputTable label={t("flowsheet.feed_conditions")}>
      <InputRow label={nameLabel}>
        <input aria-label={nameLabel} className={tableInput} placeholder={unit.id} value={name}
          onChange={(e) => setName(e.target.value)} onBlur={() => {
            const label = name.trim();
            if (label !== (unit.label ?? "")) dispatch({ type: "set_label", id: unit.id, label });
            setName(label);
          }} />
      </InputRow>
      <InputRow label={temperatureLabel}>
        <div className="flex gap-1">
          <InputNumber label={temperatureLabel} field="temperature" value={state.temperature && temperature.toDisplay(state.temperature.value)}
            onCommit={(v) => setField("temperature", v === null ? null : temperature.fromDisplay(v))} />
          {unitSelect(t("feed_window.temperature_unit"), temperatureUnits, temperatureChoice, chooseTemperature)}
        </div>
        {!state.temperature && result?.temperature && calculated(temperature.toDisplay(result.temperature.value), temperature.unit)}
      </InputRow>
      <InputRow label={pressureLabel}>
        <div className="flex gap-1">
          <InputNumber label={pressureLabel} field="pressure" value={state.pressure && pressure.toDisplay(state.pressure.value)}
            onCommit={(v) => setField("pressure", v === null ? null : pressure.fromDisplay(v))} />
          {unitSelect(t("feed_window.pressure_unit"), pressureUnits, pressureChoice, choosePressure)}
        </div>
      </InputRow>
      <InputRow label={vapourLabel}>
        <InputNumber label={vapourLabel} field="vapor_fraction" value={state.vapor_fraction?.value} onCommit={(v) => setField("vapor_fraction", v)} />
        {!state.vapor_fraction && result?.vapor_fraction && calculated(result.vapor_fraction.value)}
      </InputRow>
      <InputRow label={t("properties.molar_enthalpy")}>
        {calculated(result?.molar_enthalpy && units.toDisplay("molar_enthalpy", result.molar_enthalpy.value), units.unit("molar_enthalpy"))}
      </InputRow>
      <InputRow label={flowLabel}>
        <div className="flex gap-1">
          <InputNumber label={flowLabel} field="molar_flow" disabled={flow.mass && !mean}
            value={state.molar_flow && (!flow.mass || mean) ? flow.toDisplay(state.molar_flow.value * (flow.mass ? mean! : 1)) : undefined}
            onCommit={(v) => setField("molar_flow", v === null ? null : flow.fromDisplay(v) / (flow.mass ? mean! : 1))} />
          {unitSelect(t("feed_window.flow_unit"), flowUnits, flowChoice, chooseFlow)}
        </div>
        {flow.mass && !mean && <p className="mt-1 text-xs text-muted">{t("flowsheet.basis.composition_first")}</p>}
      </InputRow>
      <InputRow label={compositionLabel}>
        <select aria-label={compositionLabel} value={mass ? "mass" : "mole"} className={tableInput}
          onChange={(e) => chooseBasis(e.target.value === "mass" ? "mass" : "mole")}>
          <option value="mole">{t("flowsheet.composition")}</option>
          <option value="mass" disabled={!!unknownMass.length}>{t("flowsheet.composition_mass")}</option>
        </select>
        {!!unknownMass.length && <p className="mt-1 text-xs text-muted">{t("flowsheet.basis.no_molar_mass", { names: unknownMass.map(labels.displayName).join(", ") })}</p>}
      </InputRow>
      {components.map((c) => {
        const label = labels.displayName(c);
        return <InputRow key={c.id} label={label}>
          <div className="flex gap-1">
            <InputNumber label={label} field="mole_fractions" value={shown[c.id]}
              onCommit={(v) => {
                if (v !== null && (v < 0 || v > 1)) {
                  setNotice(t("feed_window.range"));
                  return false;
                }
                return setComposition({ ...shown, [c.id]: v ?? 0 });
              }} />
            <Button type="button" variant="ghost" size="sm" aria-label={t("components.remove", { name: label })} onClick={() => remove(c.id, label)}><X aria-hidden /></Button>
          </div>
        </InputRow>;
      })}
      <InputRow label={t("feed_window.sum")}>
        <div className="flex flex-wrap items-center gap-1">
          <output className={sumOk ? "num text-muted" : "num text-warn-text"}>{number(sum)}</output>
          <Button type="button" variant="secondary" size="sm" disabled={sumOk || sum <= 0}
            onClick={() => setComposition(Object.fromEntries(Object.entries(shown).map(([id, value]) => [id, value / sum])))}>
            {t("flowsheet.normalize")}
          </Button>
        </div>
      </InputRow>
      <InputRow label={addLabel}>
        <ComponentSearch label={addLabel} components={doc.components} excluded={included} {...labels}
          onPick={(component) => {
            setNotice("");
            dispatch({ type: "add_feed_component", id: unit.id, component });
          }} />
      </InputRow>
    </InputTable>
    <div role="status" className="space-y-1 text-sm">
      {missing.length > 0 && <p className="text-warn-text">{t("feed_window.missing", { fields: missing.join(", ") })}</p>}
      {!stream && <p className="text-muted">{t("feed_window.connect")}</p>}
      {notice && <p>{notice}</p>}
      {preview?.input === input && !preview.result && <p className="text-error">{t("feed_window.flash_failed")}</p>}
    </div>
    {!readOnly && <Button type="button" className="self-start" size="sm"
      disabled={busy || !!missing.length || status.state !== "ready"} onClick={() => void flash()}>
      {busy ? t("feed_window.flashing") : t("units.flash")}
    </Button>}
  </>;
}
