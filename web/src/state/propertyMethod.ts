import type { Flowsheet, Thermo, ThermoPackage } from "@/opd/types";
import { maxPressure, suggestPackage } from "@/thermo/suggest";
import { kindOf } from "@/units/units";
import { detachedFeedState } from "./feedState";

/** Include disconnected feeds and named equipment pressures that the editor stores separately. */
export function enteredPressure(doc: Flowsheet): number | undefined {
  let highest = maxPressure(doc) ?? 0;
  for (const unit of doc.units) {
    highest = Math.max(highest, detachedFeedState(unit)?.pressure?.value ?? 0);
    for (const [name, quantity] of Object.entries(unit.specs ?? {})) {
      if (kindOf(name) === "pressure") highest = Math.max(highest, quantity.value);
    }
  }
  return highest || undefined;
}

export const methodSuggestion = (doc: Flowsheet) => suggestPackage(doc.components, enteredPressure(doc));

/** Manual and automatic application share the same package and Henry option update. */
export function applyPackage(thermo: Thermo, pkg: ThermoPackage, henry?: string[]): Thermo {
  if (henry === undefined) return { ...thermo, package: pkg };
  const { henry_components: _previous, ...rest } = thermo;
  return { ...rest, package: pkg, ...(henry.length ? { henry_components: henry } : {}) };
}
