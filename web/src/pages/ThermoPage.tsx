import { lazy, Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDraftText } from "@/components/useDraftText";
import { cn } from "@/lib/utils";
import { NumberReading, useNumberReading } from "@/components/NumberReading";
import { parseNumber } from "@/lib/format";
import { NUMBER_KEYPAD } from "@/lib/inputMode";
import { useEngine } from "@/engine/EngineProvider";
import type { BinaryParameterRow } from "@/engine/bootstrap";
import { hasAutomaticMethod, type ThermoPackage } from "@/opd/types";
import { UnitThermoScope, useFlowsheet } from "@/state/FlowsheetProvider";
import { methodSuggestion } from "@/state/propertyMethod";
import { HENRY_PACKAGES, HenryGases } from "@/thermo/HenryGases";
import { SelectField } from "@/analysis/SafetyFields";
import { METHODS } from "@/thermo/methods";
import { EnthalpyMethod, KValues } from "@/thermo/KValues";
import { ThermoSuggestion } from "@/thermo/ThermoSuggestion";

/** Loaded after the page: not part of what the first visit waits for. */
const MethodScreen = lazy(() => import("@/thermo/MethodScreen").then((m) => ({ default: m.MethodScreen })));

const SOURCE_STYLE: Record<string, string> = {
  database: "bg-surface-muted text-muted",
  estimated: "bg-surface-muted text-muted",
  user: "bg-accent-soft text-accent-strong",
  missing: "bg-surface-muted text-warn-text",
};

/** Step 2: property method and binary interaction parameters. */
export function ThermoPage() {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const [unitId, setUnitId] = useState("");
  const units = doc.units.filter((u) => u.type !== "feed" && u.type !== "product");
  const unit = units.find((u) => u.id === unitId);

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-6 py-8">
      <h1 className="font-display text-2xl font-medium">{t("pages.thermo.title")}</h1>
      {units.length > 0 && (
        <section aria-label={t("thermo.scope.label")} className="flex flex-col gap-2">
          <div className="flex flex-wrap items-end gap-3">
            <SelectField label={t("thermo.scope.label")} value={unit?.id ?? ""} onChange={setUnitId}
              options={[{ value: "", label: t("thermo.scope.flowsheet") },
                ...units.map((u) => ({ value: u.id, label: u.thermo ? t("thermo.scope.own", { unit: u.id, method: t(`thermo.packages.${u.thermo.package}.name`) }) : u.id }))]} />
            {unit && (
              <Button size="sm" onClick={() => dispatch({ type: "set_unit_thermo", id: unit.id, thermo: unit.thermo ? undefined : doc.thermo })}>
                {t(unit.thermo ? "thermo.scope.drop" : "thermo.scope.give")}
              </Button>
            )}
          </div>
          {unit && <p className="text-sm text-muted">{t(unit.thermo ? "thermo.scope.note" : "thermo.scope.same", { unit: unit.id })}</p>}
        </section>
      )}
      {!unit ? <Method /> : unit.thermo && <UnitThermoScope key={unit.id} id={unit.id}><Method unit={unit.id} /></UnitThermoScope>}
    </div>
  );
}

/** The method, its parameters and the enthalpy method: of the flowsheet, or of a unit inside `UnitThermoScope`. */
function Method({ unit }: { unit?: string }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const pkg = doc.thermo.package;
  const rows = useBinaryRows();
  const suggestion = methodSuggestion(doc);
  const automatic = !unit && hasAutomaticMethod(doc);
  const columns = COLUMNS[pkg];
  const missingPairs = rows && columns ? pairs(rows, columns).filter((p) => p.source === "missing").length : 0;

  return (
    <>
      {!unit && !automatic && !doc.assignment && !readOnly && (
        <div>
          <Button size="sm" variant="secondary" onClick={() => dispatch({ type: "choose_automatic_package" })}>
            {t("automatic_method.choose")}
          </Button>
        </div>
      )}
      {automatic && !suggestion && <p className="text-sm text-muted">{t("issues.no_components")}</p>}
      {suggestion && <ThermoSuggestion suggestion={suggestion} current={pkg} henry={doc.thermo.henry_components ?? []} missingPairs={missingPairs}
        onUse={(id, henry) => dispatch({ type: "set_package", package: id, henry: henry ?? [] })} />}
      {doc.components.length > 0 && <Suspense><MethodScreen unit={unit} /></Suspense>}

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-sm font-medium">{t("thermo.package_label")}</legend>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {METHODS.map(({ id }) => (
            <label
              key={id}
              className={cn(
                "flex cursor-pointer gap-3 rounded-md border bg-surface p-3",
                pkg === id ? "border-accent bg-accent-soft" : "border-border",
              )}
            >
              <input
                type="radio"
                name="thermo-package"
                value={id}
                checked={pkg === id}
                onClick={() => { if (automatic && pkg === id) dispatch({ type: "set_package", package: id }); }}
                onChange={() => dispatch({ type: "set_package", package: id })}
                className="mt-1 accent-[var(--opd-accent)]"
              />
              <span className="flex flex-col gap-0.5">
                <span className="text-sm font-medium">
                  {t(`thermo.packages.${id}.name`)}
                  {(suggestion?.package === id || (automatic && pkg === id)) && (
                    <span className="ml-2 rounded-sm bg-accent-soft px-1.5 py-0.5 text-xs font-normal text-accent-strong">
                      {t(automatic && pkg === id ? "automatic_method.label" : "thermo.suggest.badge")}
                    </span>
                  )}
                </span>
                <span className="text-xs text-muted">{t(`thermo.packages.${id}.hint`)}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      {HENRY_PACKAGES.includes(pkg) && doc.components.length > 1 && <HenryGases rows={rows} />}
      {pkg === "KVALUE" ? <KValues /> : <BinaryParameters rows={rows} />}
      <EnthalpyMethod />
    </>
  );
}

/** Columns of the binary-parameter table per property method. */
type Column = { name: string; direction: "pair" | "ij" | "ji"; label: string; digits: number };
const COLUMNS: Partial<Record<ThermoPackage, Column[]>> = {
  PR: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  PRSV: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  SRK: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  PCSAFT: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  TCPR: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  BWRS: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  LKP: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  CPA: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
  NRTL: [
    { name: "nrtl_a", direction: "ij", label: "a_ij", digits: 4 },
    { name: "nrtl_a", direction: "ji", label: "a_ji", digits: 4 },
    { name: "nrtl_b", direction: "ij", label: "b_ij [K]", digits: 2 },
    { name: "nrtl_b", direction: "ji", label: "b_ji [K]", digits: 2 },
    { name: "nrtl_alpha", direction: "pair", label: "α_ij", digits: 4 },
  ],
  WILSON: [
    { name: "wilson_a", direction: "ij", label: "a_ij", digits: 4 },
    { name: "wilson_a", direction: "ji", label: "a_ji", digits: 4 },
    { name: "wilson_b", direction: "ij", label: "b_ij [K]", digits: 2 },
    { name: "wilson_b", direction: "ji", label: "b_ji [K]", digits: 2 },
  ],
  UNIQUAC: [
    { name: "uniquac_b", direction: "ij", label: "b_ij [K]", digits: 2 },
    { name: "uniquac_b", direction: "ji", label: "b_ji [K]", digits: 2 },
  ],
  MARGULES: [
    { name: "margules_a", direction: "ij", label: "A_ij", digits: 4 },
    { name: "margules_a", direction: "ji", label: "A_ji", digits: 4 },
  ],
  VANLAAR: [
    { name: "vanlaar_a", direction: "ij", label: "A_ij", digits: 4 },
    { name: "vanlaar_a", direction: "ji", label: "A_ji", digits: 4 },
  ],
};

/** Locale key with the package suffix for activity-coefficient methods (e.g. `_nrtl`). */
function keyFor(base: string, pkg: ThermoPackage): string {
  return ["NRTL", "WILSON", "UNIQUAC", "MARGULES", "VANLAAR"].includes(pkg) ? `${base}_${pkg.toLowerCase()}` : base;
}

type Pair = { a: string; b: string; cells: (BinaryParameterRow | undefined)[]; source: string; reference?: string };

/** Group engine rows by component pair; the pair's source is user > missing > database. */
function pairs(rows: BinaryParameterRow[], columns: Column[]): Pair[] {
  const out: Pair[] = [];
  for (const row of rows) {
    if (row.name.startsWith("henry_")) continue; // shown with the dissolved gases
    if (out.some((p) => (p.a === row.i && p.b === row.j) || (p.a === row.j && p.b === row.i))) continue;
    const [a, b] = [row.i, row.j];
    const cells = columns.map((c) =>
      rows.find((r) => r.name === c.name && (
        c.direction === "pair" ? (r.i === a && r.j === b) || (r.i === b && r.j === a)
        : c.direction === "ij" ? r.i === a && r.j === b : r.i === b && r.j === a)),
    );
    const sources = cells.map((c) => c?.source);
    const source = sources.includes("user") ? "user" : sources.includes("missing") ? "missing" : (sources[0] ?? "missing");
    out.push({ a, b, cells, source, reference: cells.find((c) => c?.reference)?.reference });
  }
  return out;
}

/** Binary-parameter rows of the current property method from the engine (null while loading). */
function useBinaryRows(): BinaryParameterRow[] | null {
  const { doc } = useFlowsheet();
  const { status, client } = useEngine();
  const [rows, setRows] = useState<BinaryParameterRow[] | null>(null);
  const n = doc.components.length;
  const columns = COLUMNS[doc.thermo.package];

  useEffect(() => {
    if (!columns || n < 2 || status.state !== "ready" || !client) {
      setRows(null);
      return;
    }
    let alive = true;
    client
      .binaryParameters({ components: doc.components, thermo: doc.thermo })
      .then((r) => alive && setRows(r))
      .catch(() => alive && setRows(null));
    return () => {
      alive = false;
    };
  }, [client, status.state, columns, n, doc.components, doc.thermo]);
  return rows;
}

function BinaryParameters({ rows }: { rows: BinaryParameterRow[] | null }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const { status } = useEngine();
  const pkg = doc.thermo.package;
  const n = doc.components.length;
  const columns = COLUMNS[pkg];

  const name = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const grouped = rows && columns ? pairs(rows, columns) : null;

  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-base font-semibold">{t(keyFor("thermo.binary_title", pkg))}</h2>
      {!columns ? (
        <p className="text-sm text-muted">
          {t(pkg === "IDEAL" ? "thermo.binary_not_needed" : pkg === "GRAYSON" ? "thermo.binary_solubility" : pkg === "GERG2008" ? "thermo.binary_in_equation"
            : pkg === "IAPWS97" ? "thermo.water_parameters" : "thermo.group_parameters")}
        </p>
      ) : n < 2 ? (
        <p className="text-sm text-muted">{t("thermo.binary_need_two")}</p>
      ) : !grouped ? (
        <p className="text-sm text-muted">{status.state === "failed" ? t("engine.failed") : t("thermo.binary_waiting")}</p>
      ) : grouped.length === 0 ? (
        <p className="text-sm text-muted">{t("thermo.henry.no_pairs")}</p>
      ) : (
        <>
          <table className="w-full overflow-hidden rounded-md border border-border bg-surface text-sm">
            <thead className="bg-surface-muted text-left text-muted">
              <tr>
                <th className="px-3 py-1.5 font-medium">{t("thermo.pair")}</th>
                {columns.map((c) => (
                  <th key={c.label} className="num px-3 py-1.5 text-right font-medium">{c.label}</th>
                ))}
                <th className="px-3 py-1.5 font-medium">{t("thermo.source")}</th>
                <th className="w-10" />
              </tr>
            </thead>
            <tbody>
              {grouped.map((p) => (
                <tr key={`${p.a}|${p.b}`} className="border-t border-border">
                  <td className="px-3 py-1">{`${name(p.a)} – ${name(p.b)}`}</td>
                  {columns.map((c, k) => {
                    const cell = p.cells[k];
                    const [i, j] = c.direction === "ji" ? [p.b, p.a] : [p.a, p.b];
                    return (
                      <td key={c.label} className="px-3 py-1 text-right">
                        {cell && (
                          <ParamInput
                            label={t("thermo.edit_param", { param: c.label, i: name(i), j: name(j) })}
                            value={cell.value}
                            digits={c.digits}
                            lang={i18n.resolvedLanguage}
                            onSet={(value) => dispatch({ type: "set_binary", i, j, name: c.name, value, directional: c.direction !== "pair" })}
                          />
                        )}
                      </td>
                    );
                  })}
                  <td className="px-3 py-1">
                    <span title={p.reference} className={cn("rounded-sm px-1.5 py-0.5 text-xs", SOURCE_STYLE[p.source] ?? "bg-surface-muted text-muted")}>
                      {t(`thermo.sources.${p.source}`)}
                    </span>
                  </td>
                  <td className="px-1 text-right">
                    {p.source === "user" && (
                      <Button variant="ghost" size="sm" aria-label={t("thermo.reset")} title={t("thermo.reset")}
                        onClick={() => dispatch({ type: "clear_pair", i: p.a, j: p.b })}>
                        <RotateCcw aria-hidden />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {grouped.some((p) => p.source === "missing") && (
            <p className="text-xs text-warn-text">{t(keyFor("thermo.missing_note", pkg))}</p>
          )}
          <p className="text-xs text-subtle">{t(pkg === "BWRS" || pkg === "LKP" ? "thermo.database_note_none" : pkg === "PCSAFT" || pkg === "CPA" ? `thermo.database_note_${pkg.toLowerCase()}` : keyFor("thermo.database_note", pkg))}</p>
        </>
      )}
    </section>
  );
}

export function ParamInput({ label, value, digits, lang, onSet }: {
  label: string;
  value: number;
  digits: number;
  lang: string | undefined;
  onSet: (value: number) => void;
}) {
  // Without thousands separators, which cannot be read back.
  const show = (v: number) => v.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false });
  const shown = show(value);
  const [text, setText] = useDraftText(shown);
  const { typed, setTyped } = useNumberReading(text);
  const invalid = parseNumber(text) === null;

  const commit = () => {
    const parsed = parseNumber(text);
    if (parsed === null) return setText(shown);
    if (show(parsed) !== shown) onSet(parsed);
  };

  return (
    <span className="relative inline-block">
      <input
        aria-label={label}
        aria-invalid={invalid}
        inputMode={NUMBER_KEYPAD}
        value={text}
        onChange={(e) => { setText(e.target.value); setTyped(e.target.value); }}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
        className={cn(
          "num h-7 w-24 rounded-sm border bg-surface px-2 text-right text-sm",
          invalid ? "border-error" : "border-border-strong",
        )}
      />
      <NumberReading typed={typed} />
    </span>
  );
}
