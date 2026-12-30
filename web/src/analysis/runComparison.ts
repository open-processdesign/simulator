import type { Quantity, StreamResult } from "@/opd/types";
import type { Revision } from "@/state/revisions";
import { conversion, kindOf, UNIT_SETS, type UnitSet } from "@/units/units";

export const CHANGED_THRESHOLD = 1e-6;
type Side = "units" | "streams";
type Field = { key: string; component?: string; value: Quantity };
type Reading = { value: number; unit: string };
type Reason = "only_a" | "only_b" | "outside_scope" | "missing" | "quantity" | "components" | "method" | "basis" | "phase";
export type ComparisonRow = {
  key: string; side: Side; id: string; field?: string; component?: string;
  a?: Reading; b?: Reading; delta?: Reading; percent?: number;
  reason?: Reason; percentReason?: "zero" | "degrees"; changed: boolean;
};

const union = <T>(a: Iterable<T>, b: Iterable<T>) => new Set([...a, ...b]);
const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every(id => b.includes(id));
const fieldId = ({ key, component }: Field) => JSON.stringify([key, component]);
const rawUnit = (unit: string) => unit === "—" ? "1" : unit.replace(/[³²]/g, v => v === "³" ? "3" : "2").replaceAll("·", "*");
/** Their zero point can depend on the property method and on the components, so a difference would mix two scales. */
const datum = new Set(["molar_enthalpy", "enthalpy_flow", "molar_entropy", "entropy_flow"]);

function quantityPair(field: string, a: Quantity, b: Quantity | undefined, set: UnitSet) {
  const kind = field === "ionic_strength" || field === "species" ? "molality" : kindOf(field);
  const converters = UNIT_SETS.map(name => conversion(kind, name));
  const find = (q: Quantity) => converters.find(c => rawUnit(c.unit) === rawUnit(q.unit));
  const ca = find(a), cb = b && find(b);
  const display = conversion(kind, set);
  const temperature = kind === "temperature" || kind === "temperature_difference";
  const aa = ca ? ca.fromDisplay(a.value) : a.value;
  const bb = b ? cb ? cb.fromDisplay(b.value) : b.value : undefined;
  const shownA = ca ? { value: display.toDisplay(aa), unit: display.unit } : a;
  const shownB = b && bb !== undefined ? cb ? { value: display.toDisplay(bb), unit: display.unit } : b : undefined;
  const sameUnit = b && rawUnit(a.unit) === rawUnit(b.unit);
  const compatible = b && (ca && cb || sameUnit && !temperature);
  return { aa, bb, shownA, shownB, compatible, temperature, display,
    degrees: temperature && [display.unit, a.unit, b?.unit].some(unit => unit?.startsWith("°")),
    converted: ca && cb };
}

function fields(values: object | undefined) {
  const result = new Map<string, Field>();
  const add = (key: string, value: unknown, component?: string) => {
    const q = value as Partial<Quantity> | null;
    if (q && typeof q.unit === "string" && typeof q.value === "number" && Number.isFinite(q.value)) {
      const field = { key, value: { value: q.value, unit: q.unit }, component };
      result.set(fieldId(field), field);
    }
  };
  Object.entries(values ?? {}).forEach(([key, value]) => add(key, value));
  const stream = values as StreamResult | undefined;
  for (const [key, components] of [["mole_fraction", stream?.mole_fractions], ["mass_fraction", stream?.mass_fractions]] as const) {
    Object.entries(components ?? {}).forEach(([id, value]) => add(key, { value, unit: "1" }, id));
  }
  Object.entries(stream?.species ?? {}).forEach(([id, value]) => add("species", value, id));
  return result;
}

export function compareRuns(a: Revision, b: Revision | undefined, set: UnitSet) {
  const left = a.run, right = b?.run;
  const scopes = left?.scope, scopeB = right?.scope;
  const differentScopes = !!right && (scopes === "full" || scopeB === "full" ? scopes !== scopeB
    : !!scopes && !!scopeB && (!sameSet(scopes.units, scopeB.units) || !sameSet(scopes.streams, scopeB.streams)));
  const differentComponents = !!b && !sameSet(a.doc.components.map(c => c.id), b.doc.components.map(c => c.id));
  let differentMethods = !!right && left?.method !== right.method;
  const rows: ComparisonRow[] = [];
  for (const side of ["streams", "units"] as const) {
    const leftObjects = new Map(a.doc[side].map(o => [o.id, o]));
    const rightObjects = new Map(b?.doc[side].map(o => [o.id, o]));
    const leftResults = a.results?.[side];
    const rightResults = b?.results?.[side];
    const included = (scope: typeof scopes, id: string) => scope === "full" || !!scope?.[side].includes(id);
    for (const id of union(leftObjects.keys(), rightObjects.keys())) {
      const hasA = leftObjects.has(id), hasB = rightObjects.has(id);
      if ((!b || hasB) && hasA && !included(scopes, id) && (!b || !included(scopeB, id))) continue;
      const valuesA = fields(included(scopes, id) && leftResults && Object.hasOwn(leftResults, id) ? leftResults[id] : undefined);
      const valuesB = fields(included(scopeB, id) && rightResults && Object.hasOwn(rightResults, id) ? rightResults[id] : undefined);
      const phaseA = side === "streams" ? a.results?.streams[id]?.vapor_fraction?.value : undefined;
      const phaseB = side === "streams" ? b?.results?.streams[id]?.vapor_fraction?.value : undefined;
      const method = (r: Revision, object: (typeof a.doc)[Side][number] | undefined) => {
        const unit = object && ("type" in object ? object : r.doc.units.find(u => u.id === object.from.unit));
        return unit?.thermo?.package ?? r.run?.method;
      };
      const objectA = leftObjects.get(id), objectB = rightObjects.get(id);
      const methodChanged = !!b && hasA && hasB && method(a, objectA) !== method(b, objectB);
      differentMethods ||= methodChanged;
      const differentType = objectA && objectB && "type" in objectA && "type" in objectB && objectA.type !== objectB.type;
      const objectReason = !b ? undefined : !hasA ? "only_b" : !hasB ? "only_a"
        : !included(scopes, id) || !included(scopeB, id) ? "outside_scope" : differentType ? "quantity" : undefined;
      const keys = union(valuesA.keys(), valuesB.keys());
      if (keys.size === 0) rows.push({ key: JSON.stringify([side, id]), side, id, reason: objectReason ?? "missing", changed: !!objectReason });
      for (const key of keys) {
        const x = valuesA.get(key), y = valuesB.get(key);
        const field = (x ?? y)!;
        const pair = quantityPair(field.key, field.value, x && y ? y.value : undefined, set);
        const row: ComparisonRow = { key: JSON.stringify([side, id, key]), side, id, field: field.key, component: field.component,
          a: x ? pair.shownA : undefined, b: y ? x ? pair.shownB : pair.shownA : undefined, changed: true };
        if (b) {
          const singlePhase = side === "streams" && ["molar_heat_capacity", "viscosity"].includes(field.key);
          const phaseMismatch = singlePhase && ((phaseA !== 0 && phaseA !== 1) || phaseA !== phaseB);
          row.reason = objectReason ?? (!x || !y ? "missing" : left?.basis !== right?.basis ? "basis"
            : phaseMismatch ? "phase" : !pair.compatible ? "quantity" : datum.has(field.key) && (left?.method !== right?.method || methodChanged) ? "method"
            : datum.has(field.key) && differentComponents ? "components" : undefined);
          if (!row.reason && pair.bb !== undefined) {
            const delta = pair.bb - pair.aa;
            const value = pair.temperature ? delta : pair.converted ? pair.display.toDisplay(delta) : delta;
            if (Number.isFinite(value)) {
              row.delta = { value, unit: pair.temperature ? "K" : pair.shownA.unit };
              const percent = (delta / pair.aa) * 100;
              if (pair.degrees) row.percentReason = "degrees";
              else if (pair.aa === 0) row.percentReason = "zero";
              else if (Number.isFinite(percent)) row.percent = percent;
              row.changed = Math.abs(delta) > CHANGED_THRESHOLD * Math.max(Math.abs(pair.aa), Math.abs(pair.bb));
            } else row.reason = "quantity";
          }
        }
        rows.push(row);
      }
    }
  }
  return { rows, differentScopes, differentMethods, differentComponents };
}
