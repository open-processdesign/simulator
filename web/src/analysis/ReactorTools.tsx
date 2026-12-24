import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Grid, useShow } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

type Numbers = Record<string, number>;
const color = (k: number) => `var(--opd-series-${(k % 8) + 1})`;
const cell = "h-7 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";
const heading = "mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle";

/** Positive numbers of a form: their values and one field for each `[key, unit kind]`. */
function useNumbers(tool: string, start: Numbers) {
  const { t } = useTranslation();
  const [values, setValues] = useState(start);
  const field = (key: string, kind: string, allowed: (v: number) => boolean = (v) => v > 0) => (
    <QuantityField key={key} label={t(`analysis.${tool}.${key}`)} name={kind} value={values[key]} onCommit={(v) => v !== null && allowed(v) && setValues({ ...values, [key]: v })} />
  );
  return { values, field };
}

/** Rows with a name and numbers; the header names come from the tool's texts. */
function Rows<T extends { name: string }>({ tool, rows, keys, onChange, blank, least = 1 }: {
  tool: string; rows: T[]; keys: (keyof T & string)[]; onChange: (rows: T[]) => void; blank: (n: number) => T; least?: number;
}) {
  const { t } = useTranslation();
  const name = (key: string) => t(`analysis.${tool}.${key}`);
  const edit = (k: number, part: Partial<T>) => onChange(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  return (
    <>
      <div className="grid gap-1 text-xs text-muted" style={{ gridTemplateColumns: `3.25rem repeat(${keys.length}, minmax(0, 1fr)) 1rem` }}>
        <span>{name("name")}</span>{keys.map((key) => <span key={key}>{name(`row_${key}`)}</span>)}<span />
        {rows.map((r, k) => (
          <div key={k} className="contents">
            <input aria-label={`${name("name")} ${k + 1}`} className={cell} value={r.name} onChange={(e) => edit(k, { name: e.target.value } as Partial<T>)} />
            {keys.map((key) => <NumberCell key={key} label={`${r.name} ${name(`row_${key}`)}`} value={r[key] as number} onCommit={(v) => edit(k, { [key]: v ?? 0 } as Partial<T>)} />)}
            <button type="button" aria-label={`${t("analysis.reactor.remove")} ${r.name}`} className="text-muted disabled:opacity-40" disabled={rows.length <= least}
              onClick={() => onChange(rows.filter((_, j) => j !== k))}>×</button>
          </div>
        ))}
      </div>
      <Button type="button" variant="secondary" className="self-start" onClick={() => onChange([...rows, blank(rows.length + 1)])}>{t("analysis.reactor.add")}</Button>
    </>
  );
}

const unique = (rows: { name: string }[]) => rows.every((r) => r.name) && new Set(rows.map((r) => r.name)).size === rows.length;
const mapOf = <T extends { name: string }>(rows: T[], key: keyof T) => Object.fromEntries(rows.map((r) => [r.name, r[key] as number]));

type Species = { name: string; mass: number; flow: number; nu: number; order: number };
type Bed = { profiles: { position: number[]; temperature: number[]; pressure: number[]; flows: Record<string, number[]>; coolant_temperature?: number[] };
  outlet_pressure: number; hot_spot: { position: number; temperature: number }; conversion: Record<string, number> };

/** Fixed bed of catalyst with one reaction, heat of reaction and pressure drop (T224). */
export function PackedBed() {
  const { t } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("packed_bed");
  // An endothermic dehydrogenation in steam, as a start.
  const [species, setSpecies] = useState<Species[]>([{ name: "A", mass: 58, flow: 5, nu: -1, order: 1 }, { name: "B", mass: 56, flow: 0, nu: 1, order: 0 },
    { name: "H2", mass: 2, flow: 0, nu: 1, order: 0 }, { name: "I", mass: 18, flow: 20, nu: 0, order: 0 }]);
  const [energy, setEnergy] = useState<"isothermal" | "adiabatic" | "coolant">("adiabatic");
  const [phase, setPhase] = useState<"gas" | "liquid">("gas");
  const [pellet, setPellet] = useState(false);
  const { values: f, field } = useNumbers("packed_bed", { length: 3, diameter: 1, particle_diameter: 0.005, voidage: 0.4, temperature: 620, pressure: 3e5, viscosity: 2.8e-5, molar_cp: 45,
    density: 1000, k0: 2e6, Ea: 80000, heat: 55000, coolant_temperature: 700, ua_per_length: 500, effective_diffusivity: 1e-6 });
  const name = (key: string) => t(`analysis.packed_bed.${key}`);
  const balance = species.reduce((sum, s) => sum + s.nu * s.mass, 0), size = species.reduce((sum, s) => sum + Math.abs(s.nu) * s.mass, 0);
  const blocked = !unique(species) || species.some((s) => s.mass <= 0 || s.flow < 0) || !species.some((s) => s.nu < 0 && s.flow > 0) ? name("incomplete")
    : Math.abs(balance) > 0.005 * size ? name("unbalanced") : undefined;
  const axis = (key: string, kind: string) => `${name(key)} [${units.unit(kind)}]`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run(null, { ...Object.fromEntries(["length", "diameter", "particle_diameter", "voidage", "temperature", "pressure", "viscosity", "molar_cp"].map((k) => [k, f[k]])),
        phase, ...(phase === "liquid" ? { density: f.density } : {}), mass_flow: species.reduce((sum, s) => sum + (s.flow * s.mass) / 1000, 0), inlet_flows: mapOf(species, "flow"),
        isothermal: energy === "isothermal", ...(energy === "coolant" ? { coolant: { temperature: f.coolant_temperature, ua_per_length: f.ua_per_length } } : {}),
        ...(pellet ? { effective_diffusivity: f.effective_diffusivity } : {}),
        reactions: [{ stoichiometry: mapOf(species.filter((s) => s.nu !== 0), "nu"), orders: mapOf(species.filter((s) => s.order !== 0), "order"), k0: f.k0, Ea: f.Ea,
          ...(energy === "isothermal" ? {} : { heat_of_reaction: f.heat }) }] })}
      inputs={<>
        <Rows tool="packed_bed" rows={species} keys={["mass", "flow", "nu", "order"]} onChange={setSpecies} least={2} blank={(n) => ({ name: `X${n}`, mass: 28, flow: 0, nu: 0, order: 0 })} />
        {field("k0", "number")}{field("Ea", "molar_energy", (v) => v >= 0)}
        <Choice label={name("energy")} value={energy} onChange={(v) => setEnergy(v as "adiabatic")} options={["adiabatic", "coolant", "isothermal"].map((value) => ({ value, label: name(`energies.${value}`) }))} />
        {energy !== "isothermal" && field("heat", "molar_energy", () => true)}
        {energy === "coolant" && <>{field("coolant_temperature", "temperature")}{field("ua_per_length", "number", (v) => v >= 0)}</>}
        <h3 className={heading}>{name("bed")}</h3>
        {field("length", "length")}{field("diameter", "length")}{field("particle_diameter", "diameter")}{field("voidage", "fraction", (v) => v > 0 && v < 1)}
        <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={pellet} onChange={(e) => setPellet(e.target.checked)} />{name("pellet")}</label>
        {pellet && field("effective_diffusivity", "number")}
        <h3 className={heading}>{name("fluid")}</h3>
        <Choice label={name("phase")} value={phase} onChange={(v) => setPhase(v as "gas")} options={["gas", "liquid"].map((value) => ({ value, label: name(value) }))} />
        {phase === "liquid" && field("density", "density")}
        {field("temperature", "temperature")}{field("pressure", "pressure")}{field("viscosity", "viscosity")}{field("molar_cp", "molar_heat_capacity")}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Bed, z = r.profiles.position.map((v) => units.toDisplay("length", v));
        const line = (values: number[], kind: string) => values.map((v, k) => [z[k], units.toDisplay(kind, v)] as [number, number]);
        const warm = [{ id: "T", name: name("bed_temperature"), color: color(1), points: line(r.profiles.temperature, "temperature") },
          ...(r.profiles.coolant_temperature ? [{ id: "Tc", name: name("coolant_temperature"), color: color(0), dashed: true, points: line(r.profiles.coolant_temperature, "temperature") }] : [])];
        return (
          <>
            <KeyFigures items={[...Object.entries(r.conversion).filter(([id]) => species.some((s) => s.name === id && s.nu < 0)).map(([id, v]) => ({ label: `${name("conversion")} ${id}`, kind: "fraction", value: v, digits: 3 })),
              { label: name("outlet_temperature"), kind: "temperature", value: r.profiles.temperature[r.profiles.temperature.length - 1] },
              { label: name("hot_spot"), kind: "temperature", value: r.hot_spot.temperature }, { label: name("pressure_drop"), kind: "pressure_difference", value: r.profiles.pressure[0] - r.outlet_pressure }]} />
            <Card title={name("flows")}>
              <XYChart title={name("flows")} xLabel={axis("position", "length")} yLabel={axis("flow", "molar_flow")}
                lines={Object.entries(r.profiles.flows).filter(([id]) => species.some((s) => s.name === id && s.nu !== 0)).map(([id, v], k) => ({ id, name: id, color: color(k), points: line(v, "molar_flow") }))} />
            </Card>
            <Card title={name("temperatures")}><XYChart title={name("temperatures")} xLabel={axis("position", "length")} yLabel={axis("bed_temperature", "temperature")} lines={warm} /></Card>
          </>
        );
      }}
    </ToolLayout>
  );
}

type Fluidised = { minimum_fluidisation_velocity: number; terminal_velocity: number; bubble_velocity: number; bubble_fraction: number; exchange_coefficient: number;
  catalyst_mass: number; pressure_drop: number; conversion: number };

/** Bubbling fluidised bed with a first-order reaction (T225). */
export function FluidisedBed() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("fluidised_bed");
  const { values, field } = useNumbers("fluidised_bed", { superficial_velocity: 0.1, bed_height: 2, bed_area: 3, particle_diameter: 1.5e-4, bubble_diameter: 0.05, particle_density: 1500,
    minimum_voidage: 0.5, gas_density: 1.2, gas_viscosity: 1.8e-5, gas_diffusivity: 2e-5, rate_constant: 1e-3 });
  const name = (key: string) => t(`analysis.fluidised_bed.${key}`);
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={() => void run(null, values)}
      inputs={<>
        {field("superficial_velocity", "velocity")}{field("bed_height", "length")}{field("bed_area", "area")}{field("bubble_diameter", "length")}{field("rate_constant", "number")}
        <h3 className={heading}>{name("particles")}</h3>
        {field("particle_diameter", "particle_size")}{field("particle_density", "density")}{field("minimum_voidage", "fraction", (v) => v > 0 && v < 1)}
        <h3 className={heading}>{name("gas")}</h3>
        {field("gas_density", "density")}{field("gas_viscosity", "viscosity")}{field("gas_diffusivity", "number")}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Fluidised;
        return (
          <KeyFigures items={([["conversion", "fraction", 3], ["minimum_fluidisation_velocity", "velocity", 4], ["terminal_velocity", "velocity", 3], ["bubble_velocity", "velocity", 3], ["bubble_fraction", "fraction", 3],
            ["exchange_coefficient", "number", 3], ["catalyst_mass", "mass", 0], ["pressure_drop", "pressure_difference"]] as const).map(([key, kind, digits]) => ({ label: name(key), kind, value: r[key], digits }))} />
        );
      }}
    </ToolLayout>
  );
}

type Trickle = { profile: { distance: number; gas_concentration: number; liquid_concentration: number }[]; conversion: number; resistance_shares: Record<"gas_liquid" | "liquid_solid" | "reaction", number> };

/** Gas and liquid flowing down together through a catalyst bed (T226). */
export function TrickleBed() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("trickle_bed");
  const { values, field } = useNumbers("trickle_bed", { length: 5, bed_area: 1, gas_flow: 0.1, liquid_flow: 0.005, gas_concentration: 400, liquid_concentration: 0, temperature: 330, henry_constant: 2.5e4,
    k_gl_a: 0.02, k_ls_a: 0.1, catalyst_density: 800, rate_constant: 1e-4, wetting_efficiency: 0.8, effectiveness_factor: 0.5 });
  const name = (key: string) => t(`analysis.trickle_bed.${key}`);
  const share = (v: number) => v > 0 && v <= 1, zero = (v: number) => v >= 0;
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={() => void run(null, values)}
      inputs={<>
        {field("length", "length")}{field("bed_area", "area")}{field("temperature", "temperature")}
        <h3 className={heading}>{name("feeds")}</h3>
        {field("gas_flow", "volumetric_flow")}{field("gas_concentration", "molar_density", zero)}{field("liquid_flow", "volumetric_flow")}{field("liquid_concentration", "molar_density", zero)}
        <h3 className={heading}>{name("transfer")}</h3>
        {field("henry_constant", "number")}{field("k_gl_a", "number")}{field("k_ls_a", "number")}{field("wetting_efficiency", "fraction", share)}
        <h3 className={heading}>{name("catalyst")}</h3>
        {field("catalyst_density", "density")}{field("rate_constant", "number")}{field("effectiveness_factor", "fraction", share)}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Trickle;
        const points = (key: "gas_concentration" | "liquid_concentration") => r.profile.map((p) => [units.toDisplay("length", p.distance), units.toDisplay("molar_density", p[key])] as [number, number]);
        return (
          <>
            <KeyFigures items={[{ label: name("conversion"), kind: "fraction", value: r.conversion, digits: 3 }]} />
            <Card title={name("chart")}>
              <XYChart title={name("chart")} xLabel={`${name("distance")} [${units.unit("length")}]`} yLabel={`${name("concentration")} [${units.unit("molar_density")}]`}
                lines={[{ id: "gas", name: name("gas"), color: color(0), points: points("gas_concentration") }, { id: "liquid", name: name("liquid"), color: color(1), points: points("liquid_concentration") }]} />
            </Card>
            <Card title={name("resistances")}>
              <Grid headers={[name("step"), name("share")]} rows={(["gas_liquid", "liquid_solid", "reaction"] as const).map((key) => ({ key, cells: [name(`steps.${key}`), `${show("number", 100 * r.resistance_shares[key], 1)} %`] }))} />
              <p className="text-xs text-subtle">{name("resistance_help")}</p>
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}

type Feed = { name: string; feed: number; alpha: number; nu: number };
type Column = { profile: { stage: number; x: Numbers; extent: number }[]; conversion: Numbers; distillate: Numbers; bottoms: Numbers };

/** Column with one equilibrium reaction in the liquid of some stages (T227). */
export function ReactiveDistillation() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("reactive_distillation");
  const [rows, setRows] = useState<Feed[]>([{ name: "A", feed: 10, alpha: 1, nu: -1 }, { name: "B", feed: 0, alpha: 2.5, nu: 1 }]);
  const { values: f, field } = useNumbers("reactive_distillation", { stages: 12, feed_stage: 8, distillate_rate: 5, reflux_ratio: 3, first: 6, last: 10, equilibrium_constant: 1 });
  const name = (key: string) => t(`analysis.reactive_distillation.${key}`);
  const whole = (v: number) => Number.isInteger(v) && v >= 1;
  const inside = (v: number) => v >= 2 && v <= f.stages;
  const blocked = !unique(rows) || rows.some((r) => r.feed < 0 || r.alpha <= 0) || !inside(f.feed_stage) || !inside(f.first) || !inside(f.last) || f.first > f.last ? name("incomplete")
    : Math.abs(rows.reduce((sum, r) => sum + r.nu, 0)) > 1e-9 || !rows.some((r) => r.nu < 0) ? name("isomolar") : undefined;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run(null, { feed: mapOf(rows, "feed"), relative_volatilities: mapOf(rows, "alpha"), stages: f.stages, feed_stage: f.feed_stage, distillate_rate: f.distillate_rate, reflux_ratio: f.reflux_ratio,
        reaction: { stoichiometry: mapOf(rows.filter((r) => r.nu !== 0), "nu") },
        reactive_stages: Array.from({ length: f.last - f.first + 1 }, (_, k) => ({ stage: f.first + k, equilibrium_constant: f.equilibrium_constant })) })}
      inputs={<>
        <Rows tool="reactive_distillation" rows={rows} keys={["feed", "alpha", "nu"]} onChange={setRows} least={2} blank={(n) => ({ name: `X${n}`, feed: 0, alpha: 1, nu: 0 })} />
        {field("stages", "number", whole)}{field("feed_stage", "number", whole)}{field("distillate_rate", "molar_flow")}{field("reflux_ratio", "number")}
        <h3 className={heading}>{name("reaction")}</h3>
        {field("first", "number", whole)}{field("last", "number", whole)}{field("equilibrium_constant", "number")}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Column, ids = Object.keys(r.distillate);
        const total = (v: Numbers) => Object.values(v).reduce((a, b) => a + b, 0);
        return (
          <>
            <KeyFigures items={Object.entries(r.conversion).map(([id, v]) => ({ label: `${name("conversion")} ${id}`, kind: "fraction", value: v, digits: 3 }))} />
            <Card title={name("chart")}>
              <XYChart title={name("chart")} xLabel={name("stage")} yLabel={name("fraction")} yRange={[0, 1]}
                lines={ids.map((id, k) => ({ id, name: id, color: color(k), points: r.profile.map((p) => [p.stage, p.x[id]] as [number, number]) }))} />
              <p className="text-xs text-subtle">{name("stage_help")}</p>
            </Card>
            <Card title={name("products")}>
              <Grid headers={[name("name"), `${name("distillate")} [${units.unit("molar_flow")}]`, `${name("bottoms")} [${units.unit("molar_flow")}]`, `${name("distillate")} x`, `${name("bottoms")} x`]}
                rows={ids.map((id) => ({ key: id, cells: [id, show("molar_flow", r.distillate[id]), show("molar_flow", r.bottoms[id]), show("fraction", r.distillate[id] / total(r.distillate), 4), show("fraction", r.bottoms[id] / total(r.bottoms), 4)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}

type Impeller = { name: string; diameter: number; power_number: number };
type Agitated = { impellers: { reynolds: number; power_number: number; power: number; tip_speed: number; torque: number }[]; shaft_power: number; power_per_volume: number;
  motor_output_required: number; motor_electrical_input: number; motor_size: number };
/** Usual motor sizes in kW. */
const MOTORS = [0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3, 4, 5.5, 7.5, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315];

/** Power of an agitator and the motor for it (T214). */
export function Agitator() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("agitator");
  const [impellers, setImpellers] = useState<Impeller[]>([{ name: "1", diameter: 0.8, power_number: 1.3 }]);
  const { values: f, field } = useNumbers("agitator", { liquid_volume: 10, density: 1000, viscosity: 0.001, speed: 90, laminar_constant: 65, laminar_reynolds_max: 10, gear_efficiency: 0.95, motor_efficiency: 0.9, margin: 0.2 });
  const name = (key: string) => t(`analysis.agitator.${key}`);
  const share = (v: number) => v > 0 && v <= 1;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={impellers.some((i) => i.diameter <= 0 || i.power_number <= 0) ? name("incomplete") : undefined}
      onRun={() => void run(null, { density: f.density, viscosity: f.viscosity, speed: f.speed / 60, liquid_volume: f.liquid_volume, gear_efficiency: f.gear_efficiency, motor_efficiency: f.motor_efficiency, margin: f.margin,
        impellers: impellers.map((i) => ({ diameter: i.diameter, power_number: i.power_number, laminar_constant: f.laminar_constant, laminar_reynolds_max: f.laminar_reynolds_max })), motor_sizes: MOTORS.map((kw) => kw * 1000) })}
      inputs={<>
        <Rows tool="agitator" rows={impellers} keys={["diameter", "power_number"]} onChange={setImpellers} blank={(n) => ({ name: String(n), diameter: 0.8, power_number: 1.3 })} />
        {field("speed", "number")}{field("liquid_volume", "volume")}{field("density", "density")}{field("viscosity", "viscosity")}
        <h3 className={heading}>{name("laminar")}</h3>
        {field("laminar_constant", "number")}{field("laminar_reynolds_max", "number")}
        <h3 className={heading}>{name("drive")}</h3>
        {field("gear_efficiency", "fraction", share)}{field("motor_efficiency", "fraction", share)}{field("margin", "fraction", (v) => v >= 0)}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Agitated;
        return (
          <>
            <KeyFigures items={[{ label: name("motor_size"), kind: "power", value: r.motor_size }, { label: name("shaft_power"), kind: "power", value: r.shaft_power },
              { label: name("motor_electrical_input"), kind: "power", value: r.motor_electrical_input }, { label: name("power_per_volume"), kind: "number", value: r.power_per_volume, digits: 0 }]} />
            <Card title={name("impellers")}>
              <Grid headers={[name("name"), "Re", "Np", `${name("power")} [${units.unit("power")}]`, `${name("tip_speed")} [${units.unit("velocity")}]`, `${name("torque")} [N·m]`]}
                rows={r.impellers.map((i, k) => ({ key: String(k), cells: [k + 1, show("number", i.reynolds, 0), show("number", i.power_number, 2), show("power", i.power), show("velocity", i.tip_speed, 2), show("number", i.torque, 1)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
