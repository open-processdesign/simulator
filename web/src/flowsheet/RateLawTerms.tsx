import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Trash2 } from "lucide-react";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { Component } from "@/opd/types";
import { adsorptionUnit, rateUnit } from "./rateUnit";

type Orders = Record<string, number>;
interface Term { K0: number; dH?: number; orders?: Orders }

/** A kinetic reaction as the engine reads it (D072); everything after `orders` is optional. */
export interface RateLaw {
  stoichiometry: Record<string, number>;
  k0: number;
  Ea: number;
  orders: Orders;
  basis?: "concentration" | "partial_pressure";
  per?: "volume" | "catalyst_mass";
  reverse?: { k0: number; Ea?: number; orders?: Orders };
  equilibrium?: { ln_k?: { a?: number; b?: number; c?: number } };
  adsorption?: { terms: Term[]; exponent?: number };
}

type Direction = "forward" | "reverse" | "formation" | "correlation";

const directionOf = (law: RateLaw): Direction =>
  law.reverse ? "reverse" : law.equilibrium ? (law.equilibrium.ln_k ? "correlation" : "formation") : "forward";

function Select<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: { value: T; label: string }[]; onChange: (value: T) => void;
}) {
  return (
    <label className="flex items-center justify-between gap-2 text-sm text-muted">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value as T)}
        className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

function OrderFields({ components, orders, onChange }: { components: Component[]; orders: Orders; onChange: (orders: Orders) => void }) {
  const { t } = useTranslation();
  return components.map((c) => (
    <QuantityField key={c.id} label={t("flowsheet.order_of", { name: c.name })} name="order" value={orders[c.id]}
      onCommit={(v) => {
        const { [c.id]: _old, ...rest } = orders;
        onChange(v ? { ...rest, [c.id]: v } : rest);
      }} />
  ));
}

/** Basis, reverse rate, equilibrium and adsorption of one reaction, closed until needed (T148B). */
export function RateLawTerms({ law, gas, components, onChange }: {
  law: RateLaw; gas: boolean; components: Component[]; onChange: (patch: Partial<RateLaw>) => void;
}) {
  const { t, i18n } = useTranslation();
  const label = (key: string) => t(`flowsheet.rate_law.${key}`);
  const direction = directionOf(law);
  // Options the phase does not allow stay listed while the file has them, so they can be undone.
  const directions = (["forward", "reverse", "formation", "correlation"] as const).filter((d) => gas || d === "forward" || d === "reverse" || d === direction);
  const used = law.basis === "partial_pressure" || law.per === "catalyst_mass" || direction !== "forward" || !!law.adsorption;
  const [open] = useState(used); // only where it starts; the user opens and closes it after that
  const reverse = law.reverse, lnK = law.equilibrium?.ln_k, adsorption = law.adsorption;
  const setTerm = (k: number, patch: Partial<Term>) =>
    onChange({ adsorption: { ...adsorption!, terms: adsorption!.terms.map((term, i) => (i === k ? { ...term, ...patch } : term)) } });
  return (
    <details open={open} className="rounded-sm border border-border bg-surface-muted px-2 py-1.5">
      <summary className="cursor-pointer text-sm font-medium">{label("title")}</summary>
      <div className="mt-2 flex flex-col gap-1.5">
        {(gas || law.basis === "partial_pressure") && (
          <Select label={label("basis")} value={law.basis ?? "concentration"} onChange={(basis) => onChange({ basis })}
            options={(["concentration", "partial_pressure"] as const).map((value) => ({ value, label: label(value) }))} />
        )}
        <Select label={label("per")} value={law.per ?? "volume"} onChange={(per) => onChange({ per })}
          options={(["volume", "catalyst_mass"] as const).map((value) => ({ value, label: label(`per_${value}`) }))} />
        <Select label={label("direction")} value={direction} options={directions.map((value) => ({ value, label: label(value) }))}
          onChange={(d) => onChange({
            reverse: d === "reverse" ? { k0: 0, Ea: 0, orders: {} } : undefined,
            equilibrium: d === "formation" ? {} : d === "correlation" ? { ln_k: { a: 0 } } : undefined })} />
        {reverse && (
          <fieldset className="flex flex-col gap-1.5 border-l-2 border-border-strong pl-2">
            <legend className="sr-only">{label("reverse")}</legend>
            <QuantityField label={t("flowsheet.k0")} name="rate_constant" suffix={rateUnit(law, reverse.orders, i18n.resolvedLanguage)} value={reverse.k0} onCommit={(v) => onChange({ reverse: { ...reverse, k0: v ?? 0 } })} />
            <QuantityField label={t("flowsheet.Ea")} name="activation_energy" value={reverse.Ea ?? 0} onCommit={(v) => onChange({ reverse: { ...reverse, Ea: v ?? 0 } })} />
            <OrderFields components={components} orders={reverse.orders ?? {}} onChange={(orders) => onChange({ reverse: { ...reverse, orders } })} />
          </fieldset>
        )}
        {law.equilibrium && <p className="text-xs text-muted">{label("equilibrium_hint")}</p>}
        {lnK && (["a", "b", "c"] as const).map((name) => (
          <QuantityField key={name} label={t(`flowsheet.k_coef_${name}`)} name="number" value={lnK[name]}
            onCommit={(v) => {
              const { [name]: _old, ...rest } = lnK;
              const next = v ? { ...rest, [name]: v } : rest;
              onChange({ equilibrium: { ln_k: Object.keys(next).length ? next : { a: 0 } } });
            }} />
        ))}
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={!!adsorption} className="accent-[var(--opd-accent)]"
            onChange={(e) => onChange({ adsorption: e.target.checked ? { terms: [{ K0: 0, dH: 0, orders: {} }], exponent: 1 } : undefined })} />
          {label("adsorption")}
        </label>
        {adsorption && (
          <>
            <p className="text-xs text-muted">{label("adsorption_hint")}</p>
            <QuantityField label={label("exponent")} name="number" value={adsorption.exponent ?? 1} onCommit={(v) => onChange({ adsorption: { ...adsorption, exponent: v ?? 1 } })} />
            {adsorption.terms.map((term, k) => (
              <fieldset key={k} className="flex flex-col gap-1.5 border-l-2 border-border-strong pl-2">
                <div className="flex items-center justify-between text-sm font-medium">
                  {t("flowsheet.rate_law.term", { n: k + 1 })}
                  {adsorption.terms.length > 1 && (
                    <Button variant="ghost" size="sm" aria-label={t("flowsheet.rate_law.remove_term", { n: k + 1 })}
                      onClick={() => onChange({ adsorption: { ...adsorption, terms: adsorption.terms.filter((_, i) => i !== k) } })}><Trash2 aria-hidden /></Button>
                  )}
                </div>
                <QuantityField label={label("K0")} name="rate_constant" suffix={adsorptionUnit(law, term.orders, i18n.resolvedLanguage)} value={term.K0} onCommit={(v) => setTerm(k, { K0: v ?? 0 })} />
                <QuantityField label={label("dH")} name="activation_energy" value={term.dH ?? 0} onCommit={(v) => setTerm(k, { dH: v ?? 0 })} />
                <OrderFields components={components} orders={term.orders ?? {}} onChange={(orders) => setTerm(k, { orders })} />
              </fieldset>
            ))}
            <Button variant="secondary" size="sm" className="self-start"
              onClick={() => onChange({ adsorption: { ...adsorption, terms: [...adsorption.terms, { K0: 0, dH: 0, orders: {} }] } })}>{label("add_term")}</Button>
          </>
        )}
      </div>
    </details>
  );
}
