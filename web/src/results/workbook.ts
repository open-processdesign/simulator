import type { TFunction } from "i18next";
import { issueText } from "@/flowsheet/SidePanel";
import type { Quantity } from "@/opd/types";
import { balanceLimits } from "@/state/balanceLimits";
import type { snapshot } from "@/state/snapshot";
import type { Units } from "@/report/model";
import { plain } from "@/i18n/scripts";
import { conversion, kindOf, KIND_NAMES, type Kind, type UnitSet } from "@/units/units";
import { balanceBasis, residual } from "./balance";
import { economicsCostBasis, economicsWithSteps } from "./economics";
import { propertyRows } from "./streamProperties";
import { tableMatrix, type ResultSelection } from "./tableSelection";
import { resultName } from "./UnitResults";
import { sheetNames, writeWorkbook, type SheetCell, type WorkbookSheet } from "./xlsx";

export type FullSnapshot = NonNullable<ReturnType<typeof snapshot>["full"]>;
type Labels = TFunction;
type Display = Pick<Units, "unit" | "toDisplay">;
const finite = (value?: number): number | null => value !== undefined && Number.isFinite(value) ? value : null;
const pack = (headers: string[], rows: SheetCell[][], name: string): WorkbookSheet => ({ name, headers, rows });

function numeric(set: UnitSet): Display {
  const get = (name: string) => conversion(KIND_NAMES.includes(name as Kind) ? name as Kind : kindOf(name), set);
  return { unit: name => get(name).unit, toDisplay: (name, value) => get(name).toDisplay(value) };
}

/** Named quantities known to OPD use the display basis. For unregistered
 * quantities, retain the adapter's original unit and value. */
function quantity(units: Display, name: string, q?: Quantity): [SheetCell, string] {
  const kind = KIND_NAMES.includes(name as Kind) ? name as Kind : kindOf(name);
  const native = q && kind === "fraction" && !["1", "—", "-", ""].includes(q.unit);
  return [finite(q && (native ? q.value : units.toDisplay(name, q.value))), native ? q.unit : units.unit(name)];
}

const resultColumns = (t: Labels) => [t("csv.quantity"), t("csv.value"), t("results.unit_col")];

/** Each populated sheet comes from this single full response or its saved inputs. */
export function workbookSheets(full: FullSnapshot, t: Labels, set: UnitSet, lang: string | undefined,
  selection?: { table: ResultSelection; corner: string }): WorkbookSheet[] {
  const { doc, identity, results, issues } = full;
  const units = numeric(set);
  const diagnostics = issues.map(i => [
    t("results.severity." + i.severity), i.code, i.target?.kind ?? null, i.target?.id ?? null, issueText(t, i),
  ]);
  const data = selection
    ? [chosenSheet(selection.table, selection.corner, t)]
    : resultSheets(full, t, units, lang);
  const sheets = [
    ...data,
    ...(diagnostics.length ? [pack(
      [t("report.status"), t("flowsheet.id"), t("flowsheet.type"), t("table_view.objects"), t("results.messages")],
      diagnostics, "Diagnostics")] : []),
  ].filter(sheet => sheet.rows.length);
  const overview = pack([t("csv.quantity"), t("csv.value")], [
    [t("report.flowsheet"), doc.name],
    [t("report.date"), identity.finishedAt ?? identity.startedAt],
    [t("table_view.run", { id: identity.id }), identity.id],
    [t("balance.scope"), t("balance.overall")],
    [t("report.property_method"), t(`thermo.packages.${identity.method}.name`, { defaultValue: identity.method })],
    [t("table_view.set"), set],
    [t("report.engine"), results.engine_version],
    [t("report.status"), t("report.converged")],
    ...issues.filter(i => i.severity === "warning").map(i => [t("results.severity.warning"), issueText(t, i)]),
    [null, t("app.disclaimer")],
    ...(selection ? [
      [t("table_view.source"), t("table_view." + selection.table.view.source)],
      ...(selection.table.view.source === "streams" ? [
        [t("table_view.phase"), t("table_view." + selection.table.view.phase)],
        [t("table_view.basis"), t("table_view." + selection.table.view.basis)],
      ] : []),
    ] : []),
  ], "Overview");
  const all = [overview, ...sheets];
  const names = sheetNames(all);
  overview.rows.push(...names.slice(1).map(name => [t("safety.report.section"), name]));
  return all;
}

function chosenSheet(table: ResultSelection, corner: string, t: Labels): WorkbookSheet {
  if (table.reason || table.identity.scope !== "full") throw new Error("Ineligible table selection");
  const [head, ...rows] = tableMatrix(table, corner);
  return { name: t("results.sections.tables.title"), headers: head.map(String), rows, digits: table.view.digits };
}

function resultSheets({ doc, results }: FullSnapshot, t: Labels, units: Display, lang: string | undefined): WorkbookSheet[] {
  const streams: SheetCell[][] = [], composition: SheetCell[][] = [], phases: SheetCell[][] = [];
  const properties = propertyRows(results.streams, doc.components).filter(row => row.key !== "mass_fraction");
  for (const { id, label, from, to } of doc.streams) {
    const state = results.streams[id];
    if (!state) continue;
    const prefix = [id, label ?? null, `${from.unit}/${from.port} → ${to.unit}/${to.port}`];
    for (const name of ["temperature", "pressure", "molar_flow"] as const) {
      streams.push([...prefix, resultName(t, name), ...quantity(units, name, state[name])]);
    }
    for (const row of properties) {
      const value = row.value(id);
      streams.push([...prefix, t("properties." + row.key, { name: row.component?.name }),
        finite(value === undefined || !row.quantity ? value : units.toDisplay(row.quantity, value)),
        units.unit(row.quantity ?? "fraction")]);
    }
    for (const [basis, fractions] of [["molar", state.mole_fractions], ["mass", state.mass_fractions]] as const) {
      if (!fractions) continue;
      for (const { id: component, name } of doc.components) {
        composition.push([id, component, name, t("table_view." + basis), finite(fractions[component]), units.unit("fraction")]);
      }
    }
    if (state.vapor_fraction) phases.push([id, t("table_view.overall"), resultName(t, "vapor_fraction"), ...quantity(units, "vapor_fraction", state.vapor_fraction)]);
  }

  const equipment: SheetCell[][] = [], sizing: SheetCell[][] = [], utilities: SheetCell[][] = [];
  for (const { id, label, type } of doc.units) {
    const prefix = [id, label ?? null, t("units." + type, { defaultValue: type })];
    for (const [name, q] of Object.entries(results.units[id] ?? {})) {
      const row = [resultName(t, name), ...quantity(units, name, q)];
      equipment.push([...prefix, ...row]);
      // These are sizing quantities returned by the adapter, including
      // rated duties and dimensionless stage or tray counts.
      if (["area", "length", "diameter", "volume", "orifice_area"].includes(kindOf(name)) ||
          /^(rated_|column_(actual_trays|internal_stages)|vessel_gas_velocity_limit|valve_kv)/.test(name)) {
        sizing.push([...prefix, ...row, results.traces?.[id]?.references?.join(", ") || results.engine_version,
          t("equipment_window.calculated")]);
      }
      if (/^(utility_|reboiler_duty$|condenser_duty$|intercooling_duty$|fan_power$)/.test(name)) {
        utilities.push([id, ...row]);
      }
    }
  }
  if (results.balance) {
    for (const [id, row] of Object.entries(results.balance.units)) {
      for (const name of ["heat", "work"] as const) {
        if (row[name]) utilities.push([id, t("balance." + name), ...quantity(units, "power", row[name])]);
      }
    }
  }
  const cols = resultColumns(t);
  const unitCols = [t("flowsheet.unit"), t("flowsheet.label"), t("flowsheet.type"), ...cols];
  return [
    pack([t("flowsheet.stream"), t("flowsheet.label"), t("results.from_to"), ...cols], streams, "Streams"),
    streamMatrix(doc, results, t, units),
    pack([t("flowsheet.stream"), t("flowsheet.id"), t("components.name"), t("table_view.basis"), ...cols.slice(1)], composition, "Composition"),
    pack([t("flowsheet.stream"), t("table_view.phase"), ...cols], phases, "Phases"),
    pack(unitCols, equipment, "Equipment"),
    pack([...unitCols, t("table_view.source"), t("report.status")], sizing, "Sizing"),
    ...balanceSheets(doc.components, results, t, units, lang),
    pack([t("flowsheet.unit"), ...cols], utilities, "Utilities"),
    pack(cols, economicsRows(doc, results, t), "Economics"),
    pack([t("flowsheet.unit"), ...cols, ...cols],
      profileRows(results.profiles, t, units), "Profiles"),
  ];
}

function streamMatrix(doc: FullSnapshot["doc"], results: FullSnapshot["results"], t: Labels, units: Display) {
  const ids = doc.streams.map(s => s.id).filter(id => Object.hasOwn(results.streams, id));
  const row = (label: string, kind: string, value: (id: string) => number | undefined): SheetCell[] =>
    [label, units.unit(kind), ...ids.map(id => {
      const v = value(id);
      return finite(v === undefined ? v : units.toDisplay(kind, v));
    })];
  const rows = [
    ...(["temperature", "pressure", "molar_flow", "vapor_fraction"] as const).map(key =>
      row(resultName(t, key), key, id => results.streams[id][key]?.value)),
    ...propertyRows(results.streams, doc.components).map(p =>
      row(t("properties." + p.key, { name: p.component?.name }), p.quantity ?? "fraction", p.value)),
    ...doc.components.flatMap(c => [
      row("x " + c.name, "fraction", id => results.streams[id].mole_fractions?.[c.id]),
      row(c.name + " · " + resultName(t, "molar_flow"), "molar_flow", id => {
        const state = results.streams[id];
        const share = state.mole_fractions?.[c.id], flow = state.molar_flow?.value;
        return share === undefined || flow === undefined ? undefined : share * flow;
      }),
      row(c.name + " · " + t("properties.mass_flow"), "mass_flow", id => {
        const state = results.streams[id];
        const share = state.mass_fractions?.[c.id], flow = state.mass_flow?.value;
        return share === undefined || flow === undefined ? undefined : share * flow;
      }),
    ]),
  ];
  return pack([t("csv.quantity"), t("results.unit_col"), ...ids], ids.length ? rows : [], "Stream Matrix");
}

function balanceSheets(components: FullSnapshot["doc"]["components"], results: FullSnapshot["results"],
  t: Labels, units: Display, lang: string | undefined): WorkbookSheet[] {
  const { balance } = results;
  if (!balance) return [];
  const boundary = t("balance.overall");
  const limits = balanceLimits.get(balance);
  const entries: [string, typeof balance.overall][] = [[boundary, balance.overall], ...Object.entries(balance.units)];
  const material: SheetCell[][] = [], energy: SheetCell[][] = [];
  const add = (rows: SheetCell[][], scope: string, species: string | null, title: string, name: string, q?: Quantity) =>
    rows.push([scope, species, title, ...quantity(units, name, q)]);
  for (const [scope, entry] of entries) {
    if (["mass_in", "mass_out", "mass_error"].some(name => entry[name])) {
      for (const name of ["mass_in", "mass_out"]) add(material, scope, null, t("balance." + name), "mass_flow", entry[name]);
      const r = residual(entry, "mass");
      material.push([scope, null, t("balance.mass_error"), typeof r === "number" ? r : t("balance_note." + r), units.unit("fraction")]);
    }
    const terms = [["enthalpy_in", "balance.in"], ["enthalpy_out", "balance.out"], ["heat", "balance.heat"], ["work", "balance.work"]];
    if ([...terms.map(([name]) => name), "energy_error"].some(name => entry[name])) {
      for (const [name, key] of terms) add(energy, scope, null, t(key), "power", entry[name]);
      const shift = entry === balance.overall ? entry.method_change : results.units[scope]?.method_change;
      if (shift) add(energy, scope, null, t("flowsheet.specs.method_change"), "power", shift);
      const r = residual(entry, "energy");
      const value = entry.enthalpy_in === undefined && entry.enthalpy_out === undefined && entry.energy_error === undefined
        ? t("assignment.missing") : typeof r === "number" ? r : t("balance_note." + r);
      energy.push([scope, null, t("balance.energy_error"), value, units.unit("fraction")]);
    }
  }
  for (const [kind, records] of [["molar_flow", balance.components], ["mass_flow", balance.solid_components ?? {}]] as const) {
    for (const [id, values] of Object.entries(records)) {
      const species = components.find(c => c.id === id)?.name ?? id;
      for (const name of ["in", "out", "generated", "error"]) {
        if (name === "generated" && kind === "mass_flow") continue;
        add(material, boundary, species, t(name === "error" ? "balance.mass_error" : "balance." + name), kind, values[name]);
      }
    }
  }
  const headers = [t("balance.scope"), t("balance.component"), ...resultColumns(t)];
  const make = (name: string, rows: SheetCell[][], limit?: number) => {
    if (rows.length) rows.push(
      [boundary, null, t("analysis.diagnostics.tolerance"), finite(limit) ?? t("balance_note.unknown"), units.unit("fraction")],
      [boundary, null, t("table_view.basis"), balanceBasis(balance, t, lang), null],
    );
    return pack(headers, rows, name);
  };
  return [make("Material Balance", material, limits?.mass), make("Energy Balance", energy, limits?.energy)];
}

function economicsRows(doc: FullSnapshot["doc"], results: FullSnapshot["results"], t: Labels): SheetCell[][] {
  if (!doc.economics || !Object.keys(doc.economics).length) return [];
  const { basis } = economicsCostBasis(doc, results.units);
  const calculated = economicsWithSteps(basis)?.results;
  const money = new Set(["reference_purchase_cost", "other_capex", "annual_opex", "annual_revenue"]);
  const rows: SheetCell[][] = Object.entries(basis).map(([name, value]) => [
    t("economics." + name, { defaultValue: name }),
    Array.isArray(value) ? value.join(", ") : typeof value === "number" ? finite(value) : value,
    money.has(name) ? basis.currency ?? null : null,
  ]);
  rows.push([t("table_view.basis"), t(basis.equipment_cost_source === "turton" ? "economics.correlation_basis" : "economics.basis"), null]);
  if (calculated) {
    for (const [name, value] of Object.entries(calculated)) {
      if (name === "annual_opex") continue;
      rows.push([t("economics." + name, { defaultValue: name }), value, basis.currency ?? null]);
    }
  } else rows.push([t("report.status"), t("assignment.missing"), null]);
  return rows;
}

function profileRows(profiles: FullSnapshot["results"]["profiles"], t: Labels, units: Display): SheetCell[][] {
  return Object.entries(profiles ?? {}).flatMap(([id, { axis, series }]) => {
    const axisName = axis.name === "stage" ? t("profiles.stage") : resultName(t, axis.name);
    return Object.entries(series).flatMap(([name, data]) => Array.from({ length: Math.max(axis.values.length, data.values.length) }, (_, i) => [
      id, axisName, ...quantity(units, axis.name === "stage" ? "number" : axis.name,
        axis.values[i] === undefined ? undefined : { value: axis.values[i], unit: axis.unit }),
      resultName(t, name), ...quantity(units, name.endsWith("_temperature") ? "temperature" :
        name === "liquid_flow" || name === "vapor_flow" ? "molar_flow" : name,
        data.values[i] === undefined ? undefined : { value: data.values[i], unit: data.unit }),
    ]));
  });
}

export function resultsWorkbook(full: FullSnapshot, t: Labels, set: UnitSet, lang: string | undefined,
  selection?: { table: ResultSelection; corner: string }) {
  if (selection && selection.table.identity !== full.identity) throw new Error("Mismatched run");
  const sheets = workbookSheets(full, t, set, lang, selection);
  return writeWorkbook(sheets.map(sheet => ({
    ...sheet, name: plain(sheet.name), headers: sheet.headers.map(plain),
    rows: sheet.rows.map(row => row.map(value => typeof value === "string" ? plain(value) : value)),
  })));
}
