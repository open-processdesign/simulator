import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { SelectField, TextField } from "@/analysis/SafetyFields";
import { QuantityField } from "@/components/QuantityField";
import type { KValue, ThermoPackage } from "@/opd/types";
import { ParamInput } from "@/pages/ThermoPage";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { parseKTable, showKTable } from "./kTable";

const LETTERS = ["a", "b", "c", "d", "e"];
const ATMOSPHERE = 101325;

/** K-values of each component, as an equation or as a table (T339–T341). */
export function KValues() {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const rows = doc.thermo.k_values ?? [];
  const set = (component: string, row: KValue | null) => dispatch({ type: "set_k_values", rows: [...rows.filter((r) => r.component !== component), ...(row ? [row] : [])] });
  return (
    <section aria-label={t("thermo.k_values.title")} className="flex flex-col gap-2">
      <h2 className="text-base font-semibold">{t("thermo.k_values.title")}</h2>
      <p className="text-sm text-muted">{t("thermo.k_values.intro")}</p>
      {doc.components.map((c) => <Entry key={c.id} id={c.id} name={c.name} row={rows.find((r) => r.component === c.id)} onSet={(row) => set(c.id, row)} />)}
      <p className="text-xs text-subtle">{t("thermo.k_values.note")}</p>
    </section>
  );
}

function Entry({ id, name, row, onSet }: { id: string; name: string; row: KValue | undefined; onSet: (row: KValue | null) => void }) {
  const { t, i18n } = useTranslation();
  // A table is stored once it has two points; until then the choice and the text live here.
  const [draft, setDraft] = useState<string | null>(null);
  useEffect(() => setDraft(null), [row]);
  const form = draft !== null || row?.points ? "table" : row ? "equation" : "raoult";
  const pressure = row?.pressure ?? ATMOSPHERE;
  const terms = LETTERS.map((_, k) => row?.coefficients?.[k] ?? 0);
  const text = draft ?? showKTable(row?.points);
  const { points, bad } = parseKTable(text);

  const choose = (next: string) => {
    if (next === form) return;
    setDraft(next === "table" ? "" : null);
    if (next === "raoult") onSet(null);
    if (next === "equation") onSet({ component: id, pressure, coefficients: [0] });
  };
  const enter = (value: string) => {
    const read = parseKTable(value);
    if (read.bad.length || read.points.length < 2) setDraft(value);
    else onSet({ component: id, pressure, points: read.points });
  };

  return (
    <fieldset className="flex flex-wrap items-end gap-3 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-medium">{name}</legend>
      <SelectField label={t("thermo.k_values.form")} value={form} onChange={choose}
        options={["raoult", "equation", "table"].map((value) => ({ value, label: t(`thermo.k_values.${value}`) }))} />
      {row && <QuantityField label={t("thermo.k_values.pressure")} name="pressure" value={row.pressure} onCommit={(v) => v && v > 0 && onSet({ ...row, pressure: v })} />}
      {form === "equation" && row && <>
        {LETTERS.map((letter, k) => (
          <label key={letter} className="flex flex-col gap-1 text-xs text-muted">{letter}
            <ParamInput label={`${letter}, ${name}`} value={terms[k]} digits={k < 3 ? 4 : 8} lang={i18n.resolvedLanguage}
              onSet={(v) => onSet({ ...row, coefficients: terms.map((old, m) => (m === k ? v : old)) })} />
          </label>
        ))}
        {(["t_min", "t_max"] as const).map((key) => (
          <QuantityField key={key} label={t(`thermo.k_values.${key}`)} name="temperature" value={row[key]}
            onCommit={(v) => { const { [key]: _, ...rest } = row; onSet(v ? { ...rest, [key]: v } : rest); }} />
        ))}
      </>}
      {form === "table" && (
        <div className="min-w-56 flex-1">
          <TextField label={t("thermo.k_values.table_label")} value={text} lines={6} onCommit={enter} />
          {draft !== null && <p className="mt-1 text-xs text-warn-text">{bad.length ? t("thermo.k_values.bad_lines", { lines: bad.join(", ") }) : points.length < 2 ? t("thermo.k_values.two_points") : null}</p>}
        </div>
      )}
    </fieldset>
  );
}

const ENTHALPY: ThermoPackage[] = ["IDEAL", "PR", "SRK", "PRSV", "TCPR", "PCSAFT", "CPA", "LKP", "BWRS", "GERG2008", "PSRK"];
/** What a method uses when nothing is chosen; the others use their own. */
const DEFAULT: Partial<Record<ThermoPackage, ThermoPackage>> = { KVALUE: "IDEAL", GRAYSON: "SRK" };

/** Enthalpy from another method than the phase equilibrium (T343). */
export function EnthalpyMethod() {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const pkg = doc.thermo.package;
  if (pkg === "IAPWS97") return null;
  const usual = DEFAULT[pkg];
  return (
    <section aria-label={t("thermo.enthalpy.title")} className="flex flex-col gap-2">
      <h2 className="text-base font-semibold">{t("thermo.enthalpy.title")}</h2>
      <div className="max-w-sm">
        <SelectField label={t("thermo.enthalpy.label")} value={doc.thermo.enthalpy ?? ""} onChange={(v) => dispatch({ type: "set_enthalpy", package: (v || undefined) as ThermoPackage | undefined })}
          options={[{ value: "", label: usual ? t("thermo.enthalpy.usual", { method: t(`thermo.packages.${usual}.name`) }) : t("thermo.enthalpy.own") },
            ...ENTHALPY.filter((id) => id !== (usual ?? pkg)).map((id) => ({ value: id, label: t(`thermo.packages.${id}.name`) }))]} />
      </div>
      <p className="text-xs text-subtle">{t("thermo.enthalpy.note")}</p>
    </section>
  );
}
