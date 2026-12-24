/**
 * Reads a flowsheet saved by DWSIM (T1026): `.dwxml` is XML, `.dwxmz` a zip archive with that XML inside.
 * Written from the layout of saved files alone; no DWSIM code was used. DWSIM keeps every value in SI units,
 * except duties and powers (kW), efficiencies and conversions (%) and pipe diameters (inch).
 */
import { componentByCas } from "@/components-db/search";
import { unitDef } from "@/flowsheet/catalog";
import { arrange } from "@/flowsheet/arrange";
import { openZip } from "@/lib/zip";
import { emptyFlowsheet, makeId, type Component, type Flowsheet, type Quantity, type Stream, type StreamState, type ThermoPackage, type Unit, type UserProperties } from "@/opd/types";

/** Something the person should know about the conversion; the texts are in the locales under `dwsim.notes`. */
export type NoteCode = "method" | "methods" | "own_component" | "replaced" | "passed" | "logical" | "from_results" | "kinetics"
  | "kinetics_missing" | "conversion_missing" | "reactions" | "pipe" | "feed_incomplete" | "heater_efficiency";
export interface Note { code: NoteCode; tag?: string; what?: string; to?: string }
export interface DwsimResult { doc: Flowsheet; notes: Note[]; energyStreams: number }

export class DwsimError extends Error {}

const METHODS: Record<string, ThermoPackage> = {
  PengRobinson: "PR", SRK: "SRK", Raoult: "IDEAL", Ideal: "IDEAL", NRTL: "NRTL", UNIQUAC: "UNIQUAC", UNIFAC: "UNIFAC",
  MODFAC: "UNIFAC_DORTMUND", Wilson: "WILSON", SteamTables: "IAPWS97", LKP: "LKP", PRSV2: "PRSV", PRSV2VL: "PRSV",
  GraysonStreed: "GRAYSON",
};
/** Streams that run through these without a change of state. */
const PASS: Record<string, "recycle" | "tank"> = { Recycle: "recycle", Tank: "tank" };
/** Blocks that hold a specification or show a value and carry no stream. */
const LOGICAL = new Set(["Adjust", "Spec", "EnergyRecycle", "PIDController", "PythonController"]);
const SHOWS_ONLY = new Set(["DigitalGauge", "AnalogGauge", "LevelGauge", "Input", "Switch"]);

const child = (e: Element | undefined | null, name: string): Element | undefined =>
  e ? Array.from(e.children).find((c) => c.tagName === name) : undefined;
const children = (e: Element | undefined, name?: string): Element[] => Array.from(e?.children ?? []).filter((c) => !name || c.tagName === name);
const text = (e: Element | undefined, ...names: string[]): string => {
  for (const n of names) {
    const v = child(e, n)?.textContent?.trim();
    if (v) return v;
  }
  return "";
};
const toNumber = (s: string | null | undefined): number | undefined => {
  const v = s?.trim() ? Number(s) : NaN;
  return Number.isFinite(v) ? v : undefined;
};
const num = (e: Element | undefined, ...names: string[]): number | undefined => {
  for (const n of names) {
    const v = toNumber(child(e, n)?.textContent);
    if (v !== undefined) return v;
  }
  return undefined;
};
const last = (type: string) => type.split(".").pop() ?? "";
const q = (value: number, unit: string): Quantity => ({ value, unit });
/** Binary fractions of a percentage (0.7 and not 0.7000000000000001). */
const tidy = (v: number) => Number(v.toPrecision(12));

/** One material stream as saved, solved or not. */
interface Saved { T?: number; P?: number; F?: number; vf?: number; z: Record<string, number>; bubble: boolean }
interface Link { id: string; port: number }
interface Node { id: string; tag: string; type: string; object?: Element; x: number; y: number; ins: Map<number, string>; outs: Map<number, string> }

async function xmlOf(bytes: Uint8Array): Promise<Document> {
  let data = bytes;
  if (bytes[0] === 0x50 && bytes[1] === 0x4b) {
    const files = await openZip(bytes);
    const name = [...files.keys()].find((n) => /\.(dwxml|xml)$/i.test(n));
    if (!name) throw new DwsimError("no flowsheet in the archive");
    data = await files.get(name)!();
  }
  const xml = new DOMParser().parseFromString(new TextDecoder().decode(data).replace(/^\uFEFF/, ""), "application/xml");
  if (xml.querySelector("parsererror") || !/^DWSIM/.test(xml.documentElement.tagName)) throw new DwsimError("not a DWSIM flowsheet");
  return xml;
}

function readComponents(root: Element, notes: Note[]) {
  const components: Component[] = [];
  const ids = new Map<string, string>(); // name in DWSIM → id here
  for (const c of children(child(root, "Compounds"))) {
    const name = text(c, "Name"), cas = text(c, "CAS_Number");
    if (!name || ids.has(name)) continue;
    const known = cas ? componentByCas(cas) : undefined;
    const same = known && components.find((k) => k.cas === known.cas);
    if (same) { ids.set(name, same.id); continue; }
    const id = makeId(known?.name ?? name, components.map((k) => k.id));
    ids.set(name, id);
    const M = num(c, "Molar_Weight");
    if (known) { components.push({ id, name: known.name, cas: known.cas, formula: known.formula }); continue; }
    const user: UserProperties = {};
    const set = (key: "molar_mass_kg_mol" | "boiling_point_K" | "critical_temperature_K" | "critical_pressure_Pa" | "critical_volume_m3_mol", v: number | undefined, low = 0) => {
      if (v !== undefined && v > low) user[key] = tidy(v);
    };
    set("molar_mass_kg_mol", M && M / 1000);
    set("boiling_point_K", num(c, "Normal_Boiling_Point"));
    set("critical_temperature_K", num(c, "Critical_Temperature"));
    set("critical_pressure_Pa", num(c, "Critical_Pressure"), 101325);
    const Vc = num(c, "Critical_Volume");
    set("critical_volume_m3_mol", Vc && Vc / 1000);
    const w = num(c, "Acentric_Factor");
    if (w !== undefined) user.acentric_factor = w;
    components.push({ id, name, user });
    notes.push({ code: "own_component", what: name });
  }
  return { components, ids };
}

/** Phase 0 is the whole stream, phase 2 the vapour. */
function readStream(o: Element, ids: Map<string, string>): Saved {
  const phases = children(child(o, "Phases"));
  const phase = (id: string) => phases.find((p) => text(p, "ID") === id);
  const props = (p?: Element) => children(p).filter((c) => c.tagName === "Properties" || c.tagName === "SPMProperties").find((c) => c.children.length);
  const all = props(phase("0"));
  const z: Record<string, number> = {};
  const list = children(phase("0")).find((c) => c.tagName === "Compounds" && c.children.length);
  for (const c of children(list)) {
    const id = ids.get(text(c, "Name", "Nome", "ComponentName"));
    const x = num(c, "MoleFraction", "FracaoMolar");
    if (id && x !== undefined && x > 0) z[id] = (z[id] ?? 0) + x;
  }
  const sum = Object.values(z).reduce((a, b) => a + b, 0);
  if (sum > 0) for (const id of Object.keys(z)) z[id] = Number((z[id] / sum).toPrecision(9));
  return {
    T: num(all, "temperature"), P: num(all, "pressure"), F: num(all, "molarflow"), vf: num(props(phase("2")), "molarfraction"), z,
    bubble: /VaporFraction/i.test(text(o, "SpecType")),
  };
}

function stateOf(s: Saved, components: Component[]): StreamState {
  const state: StreamState = {};
  // Steam "at 100 °C and 1 atm" is a vapour or a liquid by a hair of the property method: keep the phase DWSIM had.
  const only = Object.keys(s.z).length === 1 ? components.find((c) => c.id === Object.keys(s.z)[0]) : undefined;
  const boils = only?.cas ? componentByCas(only.cas)?.tb : undefined;
  const boiling = !!boils && !!s.T && !!s.P && Math.abs(s.T - boils) < 1 && Math.abs(s.P / 101325 - 1) < 0.02;
  if ((s.bubble || boiling) && s.vf !== undefined && s.vf >= 0 && s.vf <= 1) state.vapor_fraction = q(s.vf, "1");
  else if (s.T) state.temperature = q(s.T, "K");
  if (s.P) state.pressure = q(s.P, "Pa");
  if (s.F !== undefined && s.F >= 0) state.molar_flow = q(s.F, "mol/s");
  if (Object.keys(s.z).length) state.mole_fractions = s.z;
  return state;
}

function readGraph(root: Element) {
  const nodes = new Map<string, Node>();
  const objects = new Map(children(child(root, "SimulationObjects")).map((o) => [text(o, "Name", "Nome", "ComponentName"), o]));
  for (const g of children(child(root, "GraphicObjects"))) {
    const id = text(g, "Name");
    const object = objects.get(id);
    if (!object) continue; // tables, texts and pictures of the drawing
    const node: Node = { id, tag: text(g, "Tag") || id, type: last(text(object, "Type")), object, x: num(g, "X") ?? 0, y: num(g, "Y") ?? 0, ins: new Map(), outs: new Map() };
    const read = (list: string, end: "From" | "To", into: Map<number, string>) => children(child(g, list), "Connector").forEach((c, i) => {
      const other = c.getAttribute(`Attached${end}ObjID`);
      if (/^true$/i.test(c.getAttribute("IsAttached") ?? "") && other) into.set(i, other);
    });
    read("InputConnectors", "From", node.ins);
    read("OutputConnectors", "To", node.outs);
    nodes.set(id, node);
  }
  return nodes;
}

const SPLIT_OUT = ["out1", "out2", "out3"];
const CONCENTRATION: Record<string, number> = { "mol/m3": 1, "kmol/m3": 1000, "mol/L": 1000 };
/** "mol/[L.s]" → mol/(m³ s). */
function rateFactor(unit: string): number | undefined {
  const m = /^(k?mol)\/\[?(m3|L)\.(s|min\.?|h)\]?$/.exec(unit);
  return m ? (m[1] === "kmol" ? 1000 : 1) * (m[2] === "L" ? 1000 : 1) / (m[3] === "s" ? 1 : m[3] === "h" ? 3600 : 60) : undefined;
}

export async function readDwsim(bytes: Uint8Array, fileName: string): Promise<DwsimResult> {
  const root = (await xmlOf(bytes)).documentElement;
  const notes: Note[] = [];
  const note = (n: Note) => { if (!notes.some((k) => k.code === n.code && k.tag === n.tag && k.what === n.what)) notes.push(n); };
  const doc = emptyFlowsheet(fileName.replace(/\.dwxm[lz]$/i, ""));
  const { components, ids } = readComponents(root, notes);
  doc.components = components;

  // Property method: the first one of the file; DWSIM allows several.
  const packages = children(child(root, "PropertyPackages")).map((p) => last(text(p, "Type")).replace(/PropertyPackage$/, "")).filter(Boolean);
  if (packages.length) {
    const known = METHODS[packages[0]];
    doc.thermo = { package: known ?? "PR" };
    if (!known) note({ code: "method", what: packages[0], to: "PR" });
    const others = [...new Set(packages.slice(1))].filter((p) => p !== packages[0]);
    if (others.length) note({ code: "methods", what: others.join(", "), to: doc.thermo.package });
  }

  const nodes = readGraph(root);
  const isStream = (id?: string) => !!id && nodes.get(id)?.type === "MaterialStream";
  const saved = new Map([...nodes.values()].filter((n) => n.type === "MaterialStream").map((n) => [n.id, readStream(n.object!, ids)]));
  const reactions = new Map(children(child(root, "Reactions")).map((r) => [text(r, "ID"), r]));
  const sets = new Map(children(child(root, "ReactionSets")).map((s) => [text(s, "ID"), children(child(s, "Reactions"))
    .filter((r) => !/^false$/i.test(r.getAttribute("IsActive") ?? ""))
    .sort((a, b) => Number(a.getAttribute("Rank")) - Number(b.getAttribute("Rank")))
    .map((r) => reactions.get(r.getAttribute("ReactionID") ?? "")).filter((r): r is Element => !!r)]));

  const taken: string[] = [];
  const newId = (name: string) => { const id = /^[A-Za-z][A-Za-z0-9_-]{0,55}$/.test(name) && !taken.includes(name) ? name : makeId(name, taken); taken.push(id); return id; };
  const place: Record<string, { x: number; y: number }> = {};
  const add = (unit: Unit, at: { x: number; y: number }) => { doc.units.push(unit); place[unit.id] = { x: at.x, y: at.y }; return unit; };
  /** Ends of the material streams: a stream of the file leaves `from` and enters `to`. */
  const from = new Map<string, { unit: string; port: string }>();
  const to = new Map<string, { unit: string; port: string }>();
  const joined = new Map<string, string>(); // stream before a recycle block or a tank → stream after it

  const materials = (links: Map<number, string>): Link[] => [...links].filter(([, id]) => isStream(id)).map(([port, id]) => ({ id, port }));

  for (const n of nodes.values()) {
    const { type, tag, object: o } = n;
    if (type === "MaterialStream" || type === "EnergyStream" || SHOWS_ONLY.has(type)) continue;
    if (LOGICAL.has(type)) { note({ code: "logical", tag, what: type }); continue; }
    const ins = materials(n.ins).sort((a, b) => a.port - b.port), outs = materials(n.outs).sort((a, b) => a.port - b.port);
    if (PASS[type] && ins.length === 1 && outs.length === 1) {
      joined.set(ins[0].id, outs[0].id);
      if (PASS[type] === "tank") note({ code: "passed", tag, what: type });
      continue;
    }
    const before = ins[0] && saved.get(ins[0].id), after = outs[0] && saved.get(outs[0].id);
    const unit: Unit = { id: "", type: "", label: tag };
    const specs: Record<string, Quantity> = {};
    const options: Record<string, unknown> = {};
    let inPorts: string[] = ["in"], outPorts: string[] = ["out"];
    /** Several inlets where the unit here has one: a mixer in front. */
    let collect = false;
    const pressureDrop = () => {
      const dp = num(o, "PressureDrop", "DeltaP");
      if (dp) specs.pressure_drop = q(dp, "Pa");
    };
    const outletPressure = (up: boolean) => {
      const mode = text(o, "CalcMode"), P = num(o, "POut", "Pout", "OutletPressure"), dp = num(o, "DeltaP", "PressureIncrease", "PressureDrop");
      if (mode === "OutletPressure" && P) specs.pressure = q(P, "Pa");
      else if (dp) specs[up ? "pressure_increase" : "pressure_drop"] = q(Math.abs(dp), "Pa");
      else if (after?.P) specs.pressure = q(after.P, "Pa");
      if (mode && !/^(OutletPressure|Delta_?P)$/i.test(mode)) note({ code: "from_results", tag });
    };
    const percent = (spec: string, ...names: string[]) => {
      const v = num(o, ...names);
      if (v !== undefined && v > 0 && v <= 100) specs[spec] = q(tidy(v / 100), "1");
    };
    const list = sets.get(text(o, "ReactionSetID")) ?? sets.get("DefaultSet") ?? [];
    const thermal = () => {
      const mode = text(o, "ReactorOperationMode"), T = num(o, "OutletTemperature");
      if (mode === "Adiabatic") specs.duty = q(0, "W");
      else if (mode === "OutletTemperature" && T) specs.temperature = q(T, "K");
      else if (mode === "NonIsothermalNonAdiabatic") specs.duty = q((num(o, "DeltaQ") ?? 0) * 1000, "W");
      else if (before?.T) specs.temperature = q(before.T, "K");
      pressureDrop();
    };
    const stoichiometry = (r: Element) => {
      const out: Record<string, number> = {};
      for (const c of children(child(r, "Compounds"))) {
        const id = ids.get(c.getAttribute("Name") ?? ""), nu = toNumber(c.getAttribute("StoichCoeff"));
        if (id && nu) out[id] = nu;
      }
      return out;
    };
    const phase = list.some((r) => /liquid/i.test(text(r, "ReactionPhase"))) ? "liquid" : "gas";

    switch (type) {
      case "Mixer":
        unit.type = "mixer"; inPorts = ["in1", "in2", "in3"];
        // Here the lowest inlet pressure holds, unless a pressure is given.
        if (/^(Average|Maximum)$/.test(text(o, "PressureCalculation")) && after?.P && ins.some((s) => Math.abs((saved.get(s.id)?.P ?? after.P!) / after.P! - 1) > 1e-6)) {
          specs.pressure = q(after.P, "Pa"); note({ code: "from_results", tag });
        }
        break;
      case "Splitter": {
        unit.type = "splitter"; outPorts = SPLIT_OUT;
        const ratios = children(child(o, "SplitRatios")).map((r) => toNumber(r.textContent));
        const F = before?.F, byRatio = text(o, "OperationMode") === "SplitRatios";
        // The last connected outlet takes the rest.
        outs.slice(0, -1).forEach((s, i) => {
          const f = saved.get(s.id)?.F;
          const share = byRatio ? ratios[s.port] : F && f !== undefined ? f / F : undefined;
          if (share !== undefined && share >= 0 && share <= 1) specs[`split_${SPLIT_OUT[i]}`] = q(tidy(share), "1");
        });
        if (!byRatio) note({ code: "from_results", tag });
        break;
      }
      case "Heater": case "Cooler": {
        unit.type = "heater";
        const mode = text(o, "CalcMode"), sign = type === "Cooler" ? -1 : 1;
        const T = num(o, "OutletTemperature"), dT = num(o, "DeltaT", "TemperatureChange"), Q = num(o, "DeltaQ", "HeatDuty"), eff = num(o, "Efficiency", "Eficiencia");
        const vf = num(o, "OutletVaporFraction");
        if (mode === "OutletTemperature" && T) specs.temperature = q(T, "K");
        else if (mode === "TemperatureChange" && before?.T && dT !== undefined) specs.temperature = q(tidy(before.T + dT), "K");
        else if (mode === "OutletVaporFraction" && vf !== undefined) specs.vapor_fraction = q(vf, "1");
        else if (Q !== undefined) {
          specs.duty = q(tidy(sign * Q * 1000 * (eff ?? 100) / 100), "W");
          if (eff !== undefined && eff !== 100) note({ code: "heater_efficiency", tag });
        }
        pressureDrop();
        break;
      }
      case "Pump": unit.type = "pump"; outletPressure(true); percent("efficiency", "Efficiency", "Eficiencia"); break;
      case "Compressor": {
        const polytropic = text(o, "ProcessPath") === "Polytropic";
        unit.type = polytropic ? "polytropic_compressor" : "compressor";
        outletPressure(true);
        if (polytropic) percent("efficiency", "PolytropicEfficiency");
        else percent("efficiency", "AdiabaticEfficiency", "EficienciaAdiabatica");
        break;
      }
      case "Expander":
        unit.type = "expander"; outletPressure(false); percent("efficiency", "AdiabaticEfficiency", "EficienciaAdiabatica");
        if (text(o, "ProcessPath") === "Polytropic") note({ code: "from_results", tag });
        break;
      case "Valve": unit.type = "valve"; outletPressure(false); break;
      case "Vessel": {
        const second = outs.some((s) => s.port === 2);
        unit.type = second ? "three_phase_flash" : "flash";
        outPorts = second ? ["vapor", "light_liquid", "heavy_liquid"] : ["vapor", "liquid"];
        collect = ins.length > 1;
        const P = num(o, "FlashPressure"), T = num(o, "FlashTemperature");
        if (text(o, "OverrideP") === "true" && P) specs.pressure = q(P, "Pa"); else specs.pressure_drop = q(0, "Pa");
        if (text(o, "OverrideT") === "true" && T) specs.temperature = q(T, "K");
        else if (second) { if (after?.T) { specs.temperature = q(after.T, "K"); note({ code: "from_results", tag }); } }
        else specs.duty = q(0, "W");
        break;
      }
      case "ComponentSeparator": {
        unit.type = "component_splitter"; outPorts = ["top", "bottom"];
        const index = num(o, "SpecifiedStreamIndex") === 1 ? 1 : 0;
        const recoveries: Record<string, number> = {};
        const product = outs.find((s) => s.port === 0);
        const top = product && saved.get(product.id);
        for (const c of components) {
          const n0 = (before?.F ?? 0) * (before?.z[c.id] ?? 0);
          if (n0 > 0 && top?.F !== undefined) recoveries[c.id] = tidy(Math.min(1, top.F * (top.z[c.id] ?? 0) / n0));
        }
        for (const s of children(child(o, "SeparationSpecs"))) {
          const id = ids.get(s.getAttribute("CompID") ?? ""), value = toNumber(s.getAttribute("SpecValue"));
          // The kind of the specification counts; the unit beside it can still say "%" for a flow.
          if (id && value !== undefined && /^PercentInlet/.test(s.getAttribute("SepSpec") ?? "") && value >= 0 && value <= 100) recoveries[id] = tidy(index ? 1 - value / 100 : value / 100);
          else if (id && value) note({ code: "from_results", tag });
        }
        if (Object.keys(recoveries).length) options.recoveries = recoveries;
        break;
      }
      case "HeatExchanger": {
        unit.type = "heat_exchanger";
        // DWSIM takes the warmer inlet as the hot one, whichever connector it is on.
        const T = ins.map((s) => saved.get(s.id)?.T ?? 0);
        const swap = ins.length === 2 && T[1] > T[0];
        inPorts = swap ? ["cold_in", "hot_in"] : ["hot_in", "cold_in"];
        outPorts = swap ? ["cold_out", "hot_out"] : ["hot_out", "cold_out"];
        const mode = text(o, "CalculationMode"), U = num(o, "OverallCoefficient"), A = num(o, "Area");
        const hot = num(o, "HotSideOutletTemperature"), cold = num(o, "ColdSideOutletTemperature"), Q = num(o, "Q", "HeatDuty");
        const dh = num(o, "HotSidePressureDrop"), dc = num(o, "ColdSidePressureDrop");
        if (mode === "CalcBothTemp_UA" && U && A) specs.ua = q(tidy(U * A), "W/K");
        else if (mode === "CalcTempHotOut" && cold) specs.cold_outlet_temperature = q(cold, "K");
        else if (mode === "CalcBothTemp" && Q) specs.duty = q(tidy(Q * 1000), "W");
        else if (hot) {
          specs.hot_outlet_temperature = q(hot, "K");
          if (mode !== "CalcTempColdOut") note({ code: "from_results", tag });
        }
        if (dh) specs.hot_pressure_drop = q(dh, "Pa");
        if (dc) specs.cold_pressure_drop = q(dc, "Pa");
        if (text(o, "FlowDir") === "CoCurrent") options.flow = "co_current";
        break;
      }
      case "Pipe": {
        const sections = children(child(child(o, "Profile"), "Sections"), "Section");
        const straight = sections.filter((s) => (num(s, "Comprimento") ?? 0) > 0);
        const inner = straight.map((s) => num(s, "DI") ?? 0);
        // One length of one diameter; anything else would need several pipes in a row.
        if (!straight.length || !inner[0] || inner.some((d) => d !== inner[0])) break;
        unit.type = "pipe";
        const total = (name: string) => straight.reduce((a, s) => a + (num(s, name) ?? 0) * (num(s, "Quantidade") ?? 1), 0);
        specs.pipe_length = q(tidy(total("Comprimento")), "m");
        specs.pipe_diameter = q(tidy(inner[0] * 0.0254), "m");
        specs.pipe_roughness = q(4.6e-5, "m");
        if (total("Elevacao")) specs.pipe_elevation = q(tidy(total("Elevacao")), "m");
        note({ code: "pipe", tag });
        break;
      }
      case "ShortcutColumn": {
        unit.type = "shortcut_column"; outPorts = ["distillate", "bottoms"]; collect = ins.length > 1;
        const lk = ids.get(text(o, "m_lightkey")), hk = ids.get(text(o, "m_heavykey"));
        if (lk) options.light_key = lk;
        if (hk) options.heavy_key = hk;
        // DWSIM asks for the impurities in the products; the recoveries here come from its solved streams.
        const product = (port: number, id?: string) => {
          const s = outs.find((k) => k.port === port), v = s && saved.get(s.id);
          const n0 = (before?.F ?? 0) * (id ? before?.z[id] ?? 0 : 0);
          return v?.F && id && n0 > 0 ? v.F * (v.z[id] ?? 0) / n0 : undefined;
        };
        const l = product(0, lk), h = product(1, hk), R = num(o, "m_refluxratio"), Rmin = num(o, "m_Rmin"), P = num(o, "m_condenserpressure");
        if (l && l < 1) specs.lk_recovery = q(tidy(l), "1");
        if (h && h < 1) specs.hk_recovery = q(tidy(h), "1");
        if (R && Rmin && R > Rmin) specs.reflux_ratio_factor = q(tidy(R / Rmin), "1");
        if (P) specs.pressure = q(P, "Pa");
        note({ code: "from_results", tag });
        break;
      }
      case "Reactor_Conversion": {
        unit.type = "conversion_reactor"; collect = ins.length > 1; thermal();
        const own = new Map(children(child(o, "ReactionConversions")).map((c) => [c.getAttribute("ID"), toNumber(c.textContent)]));
        options.reactions = list.filter((r) => text(r, "ReactionType") === "Conversion").map((r) => {
          const X = toNumber(text(r, "Expression")), solved = own.get(text(r, "ID"));
          const conversion = X !== undefined ? X / 100 : solved;
          if (conversion === undefined) note({ code: "conversion_missing", tag, what: text(r, "Name") });
          return { stoichiometry: stoichiometry(r), key: ids.get(text(r, "BaseReactant")), conversion: conversion === undefined ? undefined : tidy(conversion) };
        });
        if ((options.reactions as unknown[]).length > 1) note({ code: "reactions", tag });
        break;
      }
      case "Reactor_Equilibrium": {
        unit.type = "equilibrium_reactor"; collect = ins.length > 1; thermal();
        options.phase = phase;
        options.reactions = list.filter((r) => text(r, "ReactionType") === "Equilibrium").map((r) => ({ stoichiometry: stoichiometry(r) }));
        if (list.some((r) => text(r, "KExprType") !== "Gibbs")) note({ code: "kinetics", tag });
        break;
      }
      case "Reactor_Gibbs":
        unit.type = "gibbs_reactor"; collect = ins.length > 1; thermal();
        if (specs.duty) { delete specs.duty; if (after?.T) specs.temperature = q(after.T, "K"); note({ code: "from_results", tag }); }
        break;
      case "Reactor_CSTR": case "Reactor_PFR": {
        unit.type = type === "Reactor_PFR" ? "pfr" : "cstr"; collect = ins.length > 1; thermal();
        const V = num(o, "Volume");
        if (V) specs.volume = q(V, "m3");
        options.phase = phase;
        const kinetic = list.map((r) => {
          const cu = CONCENTRATION[text(r, "ConcUnit")], vu = rateFactor(text(r, "VelUnit"));
          const stoich = stoichiometry(r), base = Math.abs(stoich[ids.get(text(r, "BaseReactant")) ?? ""] ?? 0);
          if (text(r, "ReactionType") !== "Kinetic" || text(r, "ReactionBasis") !== "MolarConc" || !cu || !vu || !base
            || /[a-z]/i.test(text(r, "ReactionKinFwdExpression")) && text(r, "ReactionKinFwdType") !== "Arrhenius"
            || (text(r, "E_Forward_Unit") || "J/mol") !== "J/mol" || (text(r, "E_Reverse_Unit") || "J/mol") !== "J/mol") return null;
          const side = (order: string, A?: number, E?: number) => {
            const orders: Record<string, number> = {};
            let n = 0;
            for (const c of children(child(r, "Compounds"))) {
              const id = ids.get(c.getAttribute("Name") ?? ""), v = toNumber(c.getAttribute(order));
              if (id && v) { orders[id] = v; n += v; }
            }
            return { k0: tidy((A ?? 0) * vu / cu ** n / base), Ea: E ?? 0, orders };
          };
          const forward = side("DirectOrder", num(r, "A_Forward"), num(r, "E_Forward")), back = side("ReverseOrder", num(r, "A_Reverse"), num(r, "E_Reverse"));
          return forward.k0 > 0 ? { stoichiometry: stoich, ...forward, ...(back.k0 > 0 ? { reverse: back } : {}) } : null;
        });
        const good = kinetic.filter((r) => r !== null);
        if (good.length) { options.reactions = good; note({ code: "kinetics", tag }); }
        if (!good.length || good.length < kinetic.length) note({ code: "kinetics_missing", tag });
        break;
      }
    }

    const def = unitDef(unit.type);
    // A vapour and a liquid outlet of a reactor are parted by a flash drum behind it.
    const reactor = /^Reactor_/.test(type) && outs.length > 1;
    const fits = def && ins.length > 0 && (collect || unit.type === "mixer" || ins.length <= inPorts.length)
      && (reactor || outs.every((s) => unit.type === "splitter" || outPorts[s.port] !== undefined));
    if (!def || !fits) {
      // Its products start again as feeds with the values DWSIM had saved, so that the rest can run.
      note({ code: "replaced", tag, what: type.replace(/_/g, " ") });
      continue;
    }
    unit.id = newId(tag);
    if (unit.id === tag) delete unit.label;
    if (Object.keys(specs).length) unit.specs = specs;
    if (Object.keys(options).length) unit.options = options;
    add(unit, n);
    const connect = (a: { unit: string; port: string }, b: { unit: string; port: string }) => doc.streams.push({ id: newId("S"), from: a, to: b });
    /** Mixers have three inlets here: more go through further mixers. */
    const intoMixer = (mixer: Unit, links: Link[]) => {
      let target = mixer, rest = links;
      for (let k = 1; rest.length > 3; k++) {
        const more = add({ id: newId(`${mixer.id}_${k}`), type: "mixer" }, { x: n.x - 60 * k, y: n.y + 60 * k });
        rest.slice(0, 2).forEach((s, i) => to.set(s.id, { unit: target.id, port: `in${i + 1}` }));
        connect({ unit: more.id, port: "out" }, { unit: target.id, port: "in3" });
        target = more;
        rest = rest.slice(2);
      }
      rest.forEach((s, i) => to.set(s.id, { unit: target.id, port: `in${i + 1}` }));
    };
    if (unit.type === "mixer") intoMixer(unit, ins);
    else if (collect) {
      const mixer = add({ id: newId(`${unit.id}_mix`), type: "mixer" }, { x: n.x - 60, y: n.y });
      intoMixer(mixer, ins);
      connect({ unit: mixer.id, port: "out" }, { unit: unit.id, port: inPorts[0] });
    } else ins.forEach((s, i) => to.set(s.id, { unit: unit.id, port: inPorts[ins.length === 1 ? 0 : inPorts.length > 1 ? s.port : i] ?? inPorts[i] }));

    if (reactor) {
      const drum = add({ id: newId(`${unit.id}_drum`), type: "flash", specs: { pressure_drop: q(0, "Pa"), duty: q(0, "W") } }, { x: n.x + 60, y: n.y });
      connect({ unit: unit.id, port: "out" }, { unit: drum.id, port: "in" });
      outs.forEach((s) => from.set(s.id, { unit: drum.id, port: s.port === 0 ? "vapor" : "liquid" }));
    } else outs.forEach((s, i) => from.set(s.id, { unit: unit.id, port: unit.type === "splitter" ? SPLIT_OUT[i] : outPorts[s.port] }));
  }

  // A recycle block or a tank joins the stream before it with the one after it.
  const skip = new Set<string>();
  for (const first of joined.keys()) {
    if ([...joined.values()].includes(first)) continue;
    let end = first;
    const seen = new Set([first]);
    while (joined.has(end) && !seen.has(joined.get(end)!)) { end = joined.get(end)!; seen.add(end); skip.add(end); }
    const target = to.get(end);
    if (target) to.set(first, target); else to.delete(first);
  }

  const near = (n: Node, dx: number) => ({ x: n.x + dx, y: n.y });
  for (const n of nodes.values()) {
    if (n.type !== "MaterialStream" || skip.has(n.id)) continue;
    const stream: Stream = { id: newId(n.tag), from: from.get(n.id) ?? { unit: "", port: "out" }, to: to.get(n.id) ?? { unit: "", port: "in" } };
    if (stream.id !== n.tag) stream.label = n.tag;
    const both = !stream.from.unit && !stream.to.unit;
    if (!stream.from.unit) {
      stream.from.unit = add({ id: newId(`FEED_${n.tag}`), type: "feed" }, near(n, both ? -60 : 0)).id;
      stream.state = stateOf(saved.get(n.id)!, components);
      if (!stream.state.pressure || !stream.state.molar_flow || !stream.state.mole_fractions) note({ code: "feed_incomplete", tag: n.tag });
    }
    if (!stream.to.unit) stream.to.unit = add({ id: newId(`PROD_${n.tag}`), type: "product" }, near(n, both ? 60 : 0)).id;
    doc.streams.push(stream);
  }
  // Every outlet a unit must have leads somewhere, if only to a product.
  for (const u of [...doc.units]) {
    const outlets = u.type === "splitter" || u.type === "product" ? [] : unitDef(u.type)?.outlets ?? [];
    for (const port of outlets) {
      if (doc.streams.some((s) => s.from.unit === u.id && s.from.port === port)) continue;
      const product = add({ id: newId(`PROD_${u.id}_${port}`), type: "product" }, { x: place[u.id].x + 100, y: place[u.id].y + (port === "liquid" || port === "bottoms" ? 60 : -60) });
      doc.streams.push({ id: newId(`${u.id}_${port}`), from: { unit: u.id, port }, to: { unit: product.id, port: "in" } });
    }
  }
  doc.layout = spread(doc, place);
  if (!components.length && !doc.units.length) throw new DwsimError("empty flowsheet");
  return { doc, notes, energyStreams: [...nodes.values()].filter((n) => n.type === "EnergyStream").length };
}

/** The drawing of the file, enlarged until no two symbols touch; else a new arrangement. */
function spread(doc: Flowsheet, place: Record<string, { x: number; y: number }>): Flowsheet["layout"] {
  const all = Object.entries(place);
  if (!all.length) return undefined;
  const left = Math.min(...all.map(([, p]) => p.x)), top = Math.min(...all.map(([, p]) => p.y));
  for (const scale of [1.2, 1.5, 1.9, 2.4, 3]) {
    const at = all.map(([id, p]) => [id, { x: Math.round(64 + (p.x - left) * scale), y: Math.round(64 + (p.y - top) * scale) }] as const);
    if (at.every(([, a], i) => at.slice(i + 1).every(([, b]) => Math.abs(a.x - b.x) >= 100 || Math.abs(a.y - b.y) >= 110))) return Object.fromEntries(at);
  }
  return Object.fromEntries(arrange(doc).map(({ id, x, y }) => [id, { x, y }]));
}
