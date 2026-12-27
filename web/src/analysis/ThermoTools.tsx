import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { parseNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Grid, useShow } from "./CostTools";
import { FieldHeading, useNumbers } from "./fields";
import { useFeedFractions } from "./PhaseEnvelope";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const color = (k: number) => `var(--opd-series-${(k % 8) + 1})`;
type Series = { values: number[] };

type Fusion = Record<string, Record<"tm" | "hfus", { value: number; source: string }>>;
type Solid = { activity_model: string; fusion: Fusion; columns?: { temperature: Series; x: Series }; eutectic?: { temperature: number; mole_fractions: number[] }; branches?: Record<string, { temperature: Series; x: Series }> };

/** Solubility of a solid in a liquid, or the eutectic diagram of a pair (T194). */
export function SolidLiquid() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("solid_liquid");
  const [picked, setPicked] = useState(["", ""]);
  const [asked, setAsked] = useState("");
  const [mode, setMode] = useState<"eutectic" | "solubility">("eutectic");
  const [ideal, setIdeal] = useState(false);
  const [fusion, setFusion] = useState<Record<string, { tm?: number; hfus?: number }>>({});
  const { values: f, field } = useNumbers("solid_liquid", { t_min: 200, t_max: 350 });
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  const pair = [0, 1].map((k) => (options.some((o) => o.value === picked[k]) ? picked[k] : options[k]?.value ?? ""));
  const name = (key: string, more: Record<string, unknown> = {}) => t(`analysis.solid_liquid.${key}`, more);
  const label = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const blocked = options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different") : mode === "solubility" && f.t_min >= f.t_max ? name("range") : undefined;
  const entered = Object.fromEntries((mode === "eutectic" ? pair : pair.slice(0, 1)).flatMap((id) => (fusion[id] && Object.keys(fusion[id]).length ? [[id, fusion[id]]] : [])));
  const edit = (id: string, key: "tm" | "hfus", value: number | null) => {
    const { [key]: _old, ...rest } = fusion[id] ?? {};
    setFusion({ ...fusion, [id]: value === null || value <= 0 ? rest : { ...rest, [key]: value } });
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => {
        setAsked(pair[0]);
        void run(doc, { type: mode, components: pair, t_min: f.t_min, ...(mode === "solubility" ? { t_max: f.t_max } : {}), points: 41, activity: ideal ? "ideal" : "document", fusion: entered });
      }}
      inputs={<>
        <Choice label={name("mode")} value={mode} onChange={(v) => setMode(v as "eutectic")} options={["eutectic", "solubility"].map((value) => ({ value, label: name(`modes.${value}`) }))} />
        <Choice label={name(mode === "eutectic" ? "first" : "solid")} value={pair[0]} options={options} onChange={(v) => setPicked([v, pair[1]])} />
        <Choice label={name(mode === "eutectic" ? "second" : "solvent")} value={pair[1]} options={options} onChange={(v) => setPicked([pair[0], v])} />
        {field("t_min", "temperature")}{mode === "solubility" && field("t_max", "temperature")}
        <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={ideal} onChange={(e) => setIdeal(e.target.checked)} />{name("ideal")}</label>
        <FieldHeading>{name("fusion")}</FieldHeading>
        {(mode === "eutectic" ? pair : pair.slice(0, 1)).filter(Boolean).flatMap((id) => [
          <QuantityField key={`${id}t`} label={`${name("tm")}, ${label(id)}`} name="temperature" value={fusion[id]?.tm} onCommit={(v) => edit(id, "tm", v)} />,
          <QuantityField key={`${id}h`} label={`${name("hfus")}, ${label(id)}`} name="molar_energy" value={fusion[id]?.hfus} onCommit={(v) => edit(id, "hfus", v)} />])}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Solid;
        const line = (id: string, k: number, c: { temperature: Series; x: Series }): Line => ({ id, name: name("saturated", { name: label(id) }), color: color(k), points: c.x.values.map((x, i) => [x, units.toDisplay("temperature", c.temperature.values[i])]) });
        const lines = r.branches ? Object.entries(r.branches).map(([id, c], k) => line(id, k, c)) : r.columns ? [line(asked, 0, r.columns)] : [];
        const e = r.eutectic;
        const source = (text: string) => name(text === "input" ? "entered" : "data");
        return (
          <>
            {e && <KeyFigures items={[{ label: name("eutectic_temperature"), kind: "temperature", value: e.temperature }, { label: `x ${label(asked)}`, kind: "fraction", value: e.mole_fractions[0], digits: 4 }]} />}
            <Card title={name(`modes.${r.branches ? "eutectic" : "solubility"}`)}>
              <XYChart title={name(`modes.${r.branches ? "eutectic" : "solubility"}`)} xRange={[0, 1]} xLabel={`x ${label(asked)}`} yLabel={`${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`} lines={lines}
                marks={e ? [{ x: e.mole_fractions[0], y: units.toDisplay("temperature", e.temperature), label: name("eutectic") }] : []} />
              <p className="text-xs text-subtle">{name("model", { model: r.activity_model })}</p>
            </Card>
            <Card title={name("fusion")}>
              <Grid headers={[name("component"), name("source"), `${name("tm")} [${units.unit("temperature")}]`, `${name("hfus")} [${units.unit("molar_energy")}]`]}
                rows={Object.entries(r.fusion).map(([id, d]) => ({ key: id, cells: [label(id), [...new Set([source(d.tm.source), source(d.hfus.source)])].join(", "), show("temperature", d.tm.value), show("molar_energy", d.hfus.value)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}

type Lines = { lines: { quality: number; points: { temperature: number; pressure: number }[] }[]; critical_locus?: { points: { mole_fraction: number; temperature: number; pressure: number }[] }[] };
const QUALITIES = [0, 0.25, 0.5, 0.75, 1];

/** Lines of constant vapour fraction and the critical points of every mixture of a pair (T196). */
export function QualityLines() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("envelope_lines");
  const [fractions, setFractions] = useFeedFractions();
  const [locus, setLocus] = useState(true);
  const used = doc.components.filter((c) => (fractions[c.id] ?? 0) > 0);
  const binary = used.length === 2;
  const name = (key: string) => t(`analysis.quality_lines.${key}`);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={!["PR", "SRK"].includes(doc.thermo.package) ? name("need_cubic") : used.length < 2 ? t("issues.envelope_needs_mixture") : undefined}
      onRun={() => void run(doc, { mole_fractions: Object.fromEntries(used.map((c) => [c.id, fractions[c.id]])), qualities: QUALITIES, critical_locus: binary && locus })}
      inputs={<>
        {doc.components.map((c) => <QuantityField key={c.id} label={c.name} name="fraction" value={fractions[c.id]} onCommit={(v) => setFractions({ ...fractions, [c.id]: v ?? 0 })} />)}
        <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" disabled={!binary} checked={binary && locus} onChange={(e) => setLocus(e.target.checked)} />{name("locus")}</label>
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Lines;
        const points = (all: { temperature: number; pressure: number }[]) => all.map((p) => [units.toDisplay("temperature", p.temperature), units.toDisplay("pressure", p.pressure)] as [number, number]);
        const lines: Line[] = [...r.lines.map((l, k) => ({ id: `q${l.quality}`, color: color(k), points: points(l.points), name: l.quality === 0 ? t("analysis.phase.bubble") : l.quality === 1 ? t("analysis.phase.dew") : `${name("vapour")} ${l.quality.toLocaleString(i18n.resolvedLanguage)}` })),
          ...(r.critical_locus ?? []).map((l, k) => ({ id: `c${k}`, name: name("locus_line"), quiet: k > 0, dashed: true, color: "var(--opd-text)", points: points(l.points) }))];
        const xs = lines.flatMap((l) => l.points.map((p) => p[0]));
        return (
          <Card title={name("title")}>
            <XYChart title={name("title")} lines={lines} xRange={xs.length ? [Math.min(...xs), Math.max(...xs)] : undefined}
              xLabel={`${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`} yLabel={`${t("flowsheet.specs.pressure")} [${units.unit("pressure")}]`} />
            {r.critical_locus && <p className="text-xs text-subtle">{name("locus_help")}</p>}
          </Card>
        );
      }}
    </ToolLayout>
  );
}

const GASES = ["methane", "nitrogen", "carbon-dioxide", "ethane", "propane", "isobutane", "n-butane", "isopentane", "n-pentane", "n-hexane", "n-heptane", "n-octane", "n-nonane", "n-decane", "hydrogen", "oxygen",
  "carbon-monoxide", "water", "hydrogen-sulfide", "helium", "argon"];
type Gas = Record<"z" | "molar_density" | "molar_mass" | "enthalpy" | "entropy" | "cp" | "cv" | "speed_of_sound" | "joule_thomson" | "isentropic_exponent", number>;

/** Properties of a natural gas with the reference equation GERG-2008 (T190). */
export function NaturalGas() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("gerg2008");
  const [amounts, setAmounts] = useState<Record<string, number>>({ methane: 0.9, ethane: 0.05, propane: 0.02, nitrogen: 0.02, "carbon-dioxide": 0.01 });
  const { values: f, field } = useNumbers("gerg", { temperature: 288.15, pressure: 70e5 });
  const name = (key: string) => t(`analysis.gerg.${key}`);
  const total = Object.values(amounts).reduce((a, b) => a + b, 0);
  const rest = GASES.filter((g) => !(g in amounts));
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={total > 0 ? undefined : name("empty")}
      onRun={() => void run(null, { temperature: f.temperature, pressure: f.pressure, composition: Object.fromEntries(Object.entries(amounts).filter(([, v]) => v > 0).map(([id, v]) => [id, v / total])) })}
      inputs={<>
        {field("temperature", "temperature")}{field("pressure", "pressure")}
        <FieldHeading>{name("composition")}</FieldHeading>
        {Object.entries(amounts).map(([id, v]) => <QuantityField key={id} label={name(`gases.${id}`)} name="fraction" value={v} onCommit={(x) => x === null ? setAmounts(({ [id]: _old, ...others }) => others) : x >= 0 && setAmounts({ ...amounts, [id]: x })} />)}
        {rest.length > 0 && <Choice label={name("add")} value="" onChange={(id) => id && setAmounts({ ...amounts, [id]: 0 })} options={[{ value: "", label: "–" }, ...rest.map((value) => ({ value, label: name(`gases.${value}`) }))]} />}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Gas;
        const rows: [string, string, string][] = [["molar_mass", units.unit("molar_mass"), show("molar_mass", r.molar_mass)], ["molar_density", units.unit("molar_density"), show("molar_density", r.molar_density)],
          ["cp", units.unit("molar_heat_capacity"), show("molar_heat_capacity", r.cp)], ["cv", units.unit("molar_heat_capacity"), show("molar_heat_capacity", r.cv)], ["isentropic_exponent", "–", show("number", r.isentropic_exponent, 4)],
          ["joule_thomson", "K/bar", show("number", r.joule_thomson * 1e5, 4)], ["enthalpy", units.unit("molar_energy"), show("molar_energy", r.enthalpy)], ["entropy", units.unit("molar_heat_capacity"), show("molar_heat_capacity", r.entropy)]];
        return (
          <>
            <KeyFigures items={[{ label: name("z"), kind: "number", value: r.z, digits: 5 }, { label: name("density"), kind: "density", value: r.molar_density * r.molar_mass }, { label: name("speed_of_sound"), kind: "velocity", value: r.speed_of_sound, digits: 1 }]} />
            <Card title={name("properties")}>
              <Grid headers={[name("property"), name("unit"), name("value")]} rows={rows.map(([key, unit, value]) => ({ key, cells: [name(key), unit, value] }))} />
              <p className="text-xs text-subtle">{name("reference")}</p>
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}

/** Reads "T P" lines in display units; `row` is the first line that cannot be read. */
export function readPairs(text: string): { pairs: [number, number][]; row: number | null } {
  const pairs: [number, number][] = [];
  for (const [k, line] of text.split("\n").entries()) {
    if (!line.trim()) continue;
    const cells = line.trim().split(/[\s;]+/).map((c) => parseNumber(c.replace(/,$/, "")));
    if (cells.length !== 2 || cells.some((c) => c === null)) return { pairs, row: k + 1 };
    pairs.push(cells as [number, number]);
  }
  return { pairs, row: null };
}

type Saturation = { temperature: number; reference_pressure: number | null; prsv: { pressure: number; relative_deviation: number | null }; pr: { pressure: number; relative_deviation: number | null } };
type Prsv = { compounds: Record<string, { kappa1: number; fit: { standard_error: number; observations: number } | null; saturation: Saturation[] }> };

/** Vapour pressure with PRSV beside PR, and κ₁ from measured vapour pressures (T189). */
export function PrsvTool() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("prsv");
  const [picked, setPicked] = useState("");
  const [asked, setAsked] = useState("");
  const [kappa, setKappa] = useState(0);
  const [fit, setFit] = useState(true);
  const [text, setText] = useState("");
  const id = doc.components.some((c) => c.id === picked) ? picked : doc.components[0]?.id ?? "";
  const label = (cid: string) => doc.components.find((c) => c.id === cid)?.name ?? cid;
  const name = (key: string, more: Record<string, unknown> = {}) => t(`analysis.prsv.${key}`, more);
  const { pairs, row } = readPairs(text);
  const reference = pairs.map(([T, P]) => ({ temperature: units.fromDisplay("temperature", T), pressure: units.fromDisplay("pressure", P) }));
  const blocked = !id ? t("analysis.need_components", { count: 1 }) : row !== null || reference.some((p) => !(p.temperature > 0) || !(p.pressure > 0)) ? name("bad_row", { row: row ?? 1 + reference.findIndex((p) => !(p.temperature > 0) || !(p.pressure > 0)) }) : pairs.length < (fit ? 2 : 1) ? name("need_data", { count: fit ? 2 : 1 }) : undefined;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => {
        setAsked(id);
        // Only the pure component: the engine would ask for κ₁ of the others and warn about missing pairs.
        void run({ ...doc, components: doc.components.filter((c) => c.id === id), thermo: { package: "PR" }, units: [], streams: [], results: null }, { compounds: { [id]: { kappa1: kappa, fit, reference } } });
      }}
      inputs={<>
        <Choice label={name("component")} value={id} onChange={setPicked} options={doc.components.map((c) => ({ value: c.id, label: c.name }))} />
        <label className="flex flex-col gap-1 text-sm text-muted">
          {name("data")}: T [{units.unit("temperature")}], P [{units.unit("pressure")}]
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={7} spellCheck={false} className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={fit} onChange={(e) => setFit(e.target.checked)} />{name("fit")}</label>
        <QuantityField label={name(fit ? "start" : "kappa1")} name="number" value={kappa} onCommit={(v) => v !== null && setKappa(v)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const c = (result as unknown as Prsv).compounds[asked];
        if (!c) return null;
        const mean = (key: "prsv" | "pr") => (100 * c.saturation.reduce((sum, s) => sum + Math.abs(s[key].relative_deviation ?? 0), 0)) / c.saturation.length;
        const percent = (v: number | null) => (v === null ? "–" : show("number", 100 * v, 2));
        const small = (v: number) => v.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 4 });
        const unit = `[${units.unit("pressure")}]`;
        return (
          <>
            <KeyFigures items={[{ label: "κ₁", kind: "number", value: c.kappa1, digits: 5 }, { label: name("mean_prsv"), kind: "number", value: mean("prsv"), digits: 3 }, { label: name("mean_pr"), kind: "number", value: mean("pr"), digits: 3 }]} />
            <Card title={name("table", { name: label(asked) })}>
              <Grid headers={[`T [${units.unit("temperature")}]`, `${name("measured")} ${unit}`, `PRSV ${unit}`, "PRSV Δ %", `PR ${unit}`, "PR Δ %"]}
                rows={c.saturation.map((s) => ({ key: String(s.temperature), cells: [show("temperature", s.temperature), show("pressure", s.reference_pressure ?? undefined), show("pressure", s.prsv.pressure), percent(s.prsv.relative_deviation),
                  show("pressure", s.pr.pressure), percent(s.pr.relative_deviation)] }))} />
              {c.fit && <p className="text-xs text-subtle">{name("fitted", { error: small(c.fit.standard_error), count: c.fit.observations })}</p>}
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
