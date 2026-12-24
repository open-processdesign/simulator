import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { OwnComponentRow } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Component, UserProperties } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { JOBACK_GROUPS } from "./jobackGroups";

/** Constants of the form: engine name, document field, unit kind, digits shown. */
const CONSTANTS = [
  ["molar_mass", "molar_mass_kg_mol", "molar_mass"],
  ["boiling_point", "boiling_point_K", "temperature"],
  ["critical_temperature", "critical_temperature_K", "temperature"],
  ["critical_pressure", "critical_pressure_Pa", "pressure"],
  ["critical_volume", "critical_volume_m3_mol", "molar_volume"],
  ["acentric_factor", "acentric_factor", "fraction"],
  ["heat_of_formation", "heat_of_formation_J_mol", "molar_energy"],
  ["gibbs_of_formation", "gibbs_of_formation_J_mol", "molar_energy"],
] as const;
const SELECT = "h-7 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";

/** A component the databases do not have: constants, groups, and what the engine makes of them (T149B). */
export function OwnComponentForm({ component, onClose }: { component?: Component; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const { dispatch } = useFlowsheet();
  const { client, status } = useEngine();
  const units = useUnits();
  const [name, setName] = useState(component?.name ?? "");
  const [formula, setFormula] = useState(component?.formula ?? "");
  const [user, setUser] = useState<UserProperties>(component?.user ?? {});
  const [row, setRow] = useState<OwnComponentRow | null>(null);
  const groups = user.joback_groups ?? {};
  const given = Object.values(user).some((v) => v !== undefined) || !!formula;

  useEffect(() => {
    if (!client || status.state !== "ready" || !given) return setRow(null);
    let alive = true;
    const draft = { id: "own", name: name || "–", ...(formula ? { formula } : {}), user };
    client.componentProperties({ components: [draft] }).then(([r]) => alive && setRow(r)).catch(() => alive && setRow(null));
    return () => { alive = false; };
  }, [client, status.state, name, formula, user, given]);

  const set = (patch: Partial<UserProperties>) =>
    setUser((old) => Object.fromEntries(Object.entries({ ...old, ...patch }).filter(([, v]) => v !== undefined)) as UserProperties);
  const setGroup = (key: string, n: number) => {
    const { [key]: _old, ...rest } = groups;
    const next = n > 0 ? { ...rest, [key]: n } : rest;
    set({ joback_groups: Object.keys(next).length ? next : undefined });
  };
  const { antoine, gas_heat_capacity: cp } = user;
  const input = "h-7 w-44 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  const text = (label: string, value: string, change: (v: string) => void) => (
    <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}
      <input value={value} onChange={(e) => change(e.target.value)} className={input} />
    </label>
  );
  const range = (part: { T_min: number; T_max: number }, change: (patch: { T_min?: number; T_max?: number }) => void) =>
    (["T_min", "T_max"] as const).map((key) => (
      <QuantityField key={key} label={t(`components.own.${key}`)} name="temperature" value={part[key]} onCommit={(v) => v && change({ [key]: v })} />
    ));
  return (
    <form aria-label={t(component ? "components.own.edit" : "components.own.new", { name: component?.name })}
      className="flex flex-col gap-4 rounded-md border border-border bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault();
        dispatch({ type: "set_own_component", ...(component ? { id: component.id } : {}), name: name.trim(), ...(formula.trim() ? { formula: formula.trim() } : {}), user });
        onClose();
      }}>
      <div>
        <h2 className="text-base font-semibold">{component ? t("components.own.edit", { name: component.name }) : t("components.own.new")}</h2>
        <p className="text-sm text-muted">{t("components.own.intro")}</p>
      </div>
      <div className="grid items-start gap-x-8 gap-y-4 md:grid-cols-2">
        <div className="flex flex-col gap-2">
          {text(t("components.name"), name, setName)}
          {text(t("components.formula"), formula, setFormula)}
          {CONSTANTS.map(([key, field, kind]) => (
            <QuantityField key={key} label={t(`components.own.${key}`)} name={kind} value={user[field]} onCommit={(v) => set({ [field]: v ?? undefined })} />
          ))}
        </div>
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-2">
            <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
              {t("components.own.groups")}
              <select value="" className={`${SELECT} w-44`} onChange={(e) => e.target.value && setGroup(e.target.value, (groups[e.target.value] ?? 0) + 1)}>
                <option value="">{t("components.own.add_group")}</option>
                {JOBACK_GROUPS.map((g) => <option key={g}>{g}</option>)}
              </select>
            </label>
            {Object.entries(groups).map(([g, n]) => (
              <div key={g} className="flex items-center justify-between gap-2 text-sm">
                <span className="num">{g}</span>
                <span className="flex items-center gap-1">
                  <input type="number" min={1} step={1} value={n} aria-label={t("components.own.group_count", { group: g })}
                    onChange={(e) => e.target.value && setGroup(g, Math.max(1, Math.round(Number(e.target.value))))} className={`num ${SELECT} w-16 text-right`} />
                  <Button type="button" variant="ghost" size="sm" aria-label={t("components.own.remove_group", { group: g })} onClick={() => setGroup(g, 0)}><X aria-hidden /></Button>
                </span>
              </div>
            ))}
            <p className="text-xs text-subtle">{t("components.own.groups_help")}</p>
          </div>
          <details open={!!(antoine || cp) || undefined}>
            <summary className="cursor-pointer text-sm text-muted">{t("components.own.more")}</summary>
            <div className="mt-2 flex flex-col gap-2">
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={!!antoine} className="accent-[var(--opd-accent)]"
                  onChange={(e) => set({ antoine: e.target.checked ? { A: 0, B: 0, C: 0, T_min: 273.15, T_max: 373.15 } : undefined })} />
                {t("components.own.antoine")}
              </label>
              {antoine && <>
                {(["A", "B", "C"] as const).map((k) => <QuantityField key={k} label={k === "A" ? "A" : `${k} [K]`} name="number" value={antoine[k]} onCommit={(v) => set({ antoine: { ...antoine, [k]: v ?? 0 } })} />)}
                {range(antoine, (p) => set({ antoine: { ...antoine, ...p } }))}
              </>}
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={!!cp} className="accent-[var(--opd-accent)]"
                  onChange={(e) => set({ gas_heat_capacity: e.target.checked ? { coefficients: [0, 0, 0, 0], T_min: 273.15, T_max: 1000 } : undefined })} />
                {t("components.own.heat_capacity")}
              </label>
              {cp && <>
                {cp.coefficients.map((c, k) => <QuantityField key={k} label={`c${k}`} name="number" value={c}
                  onCommit={(v) => set({ gas_heat_capacity: { ...cp, coefficients: cp.coefficients.map((old, i) => (i === k ? v ?? 0 : old)) } })} />)}
                {range(cp, (p) => set({ gas_heat_capacity: { ...cp, ...p } }))}
              </>}
            </div>
          </details>
        </div>
      </div>
      <section aria-live="polite" className="flex flex-col gap-1 border-t border-border pt-3">
        <h3 className="text-sm font-semibold">{t("components.own.used")}</h3>
        {!row ? <p className="text-sm text-muted">{t(status.state === "ready" ? "components.own.start" : "thermo.binary_waiting")}</p>
          : row.code ? <p className="text-sm text-warn-text">{t(`components.own.problems.${row.code}`)}</p>
          : (
            <table className="max-w-xl text-sm">
              <tbody>{row.properties.map((p) => {
                const kind = CONSTANTS.find(([key]) => key === p.name)![2];
                return (
                  <tr key={p.name} className="border-b border-border last:border-b-0">
                    <th scope="row" className="!bg-transparent py-1 pr-2 text-left font-normal text-muted">{t(`components.own.${p.name}`)}</th>
                    <td className="num py-1 text-right">{p.value === null ? "–" : formatNumber(units.toDisplay(kind, p.value), i18n.resolvedLanguage, units.digits(kind))}</td>
                    <td className="num w-20 py-1 pl-1.5 text-xs text-muted">{units.unit(kind) === "–" ? "" : units.unit(kind)}</td>
                    <td className="py-1 text-xs text-muted">{t(`components.own.sources.${p.source}`)}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          )}
      </section>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={onClose}>{t("components.own.cancel")}</Button>
        <Button type="submit" size="sm" disabled={!name.trim() || !row || !!row.code}>{t(component ? "components.own.save" : "components.own.add")}</Button>
      </div>
    </form>
  );
}
