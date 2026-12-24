import { useTranslation } from "react-i18next";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { BinaryParameterRow } from "@/engine/bootstrap";
import type { BinaryParameter, ThermoPackage } from "@/opd/types";
import { ParamInput } from "@/pages/ThermoPage";
import { useFlowsheet } from "@/state/FlowsheetProvider";

/** Property methods whose dissolved gases can follow Henry's law (D071). */
export const HENRY_PACKAGES: ThermoPackage[] = ["NRTL", "WILSON"];
const NAMES = ["henry_a", "henry_b", "henry_c", "henry_d"] as const;
const HEADS = ["a", "b [K]", "c", "d [1/K]"];

/** Choice of the dissolved gases, and their constants in each solvent (T147B). */
export function HenryGases({ rows }: { rows: BinaryParameterRow[] | null }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const chosen = doc.thermo.henry_components ?? [];
  const name = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const constants = (rows ?? []).filter((r) => r.name.startsWith("henry_"));
  const pairs = constants.filter((r) => r.name === "henry_a").map(({ i, j }) => ({ i, j,
    cells: NAMES.map((n) => constants.find((r) => r.name === n && r.i === i && r.j === j)!) }));
  return (
    <section aria-label={t("thermo.henry.title")} className="flex flex-col gap-2">
      <h2 className="text-base font-semibold">{t("thermo.henry.title")}</h2>
      <p className="text-sm text-muted">{t("thermo.henry.intro")}</p>
      <div className="flex flex-wrap gap-x-4 gap-y-1 rounded-md border border-border bg-surface p-3">
        {doc.components.map((c) => (
          <label key={c.id} className="flex items-center gap-1.5 text-sm">
            <input type="checkbox" checked={chosen.includes(c.id)} className="accent-[var(--opd-accent)]"
              onChange={(e) => dispatch({ type: "set_henry", components: e.target.checked ? [...chosen, c.id] : chosen.filter((id) => id !== c.id) })} />
            {c.name}
          </label>
        ))}
      </div>
      {chosen.length === doc.components.length && <p className="text-sm text-warn-text">{t("thermo.henry.need_solvent")}</p>}
      {pairs.length > 0 && (
        <>
          <table className="w-full overflow-hidden rounded-md border border-border bg-surface text-sm">
            <thead className="bg-surface-muted text-left text-muted">
              <tr>
                <th className="px-3 py-1.5 font-medium">{t("thermo.henry.pair")}</th>
                {HEADS.map((h) => <th key={h} className="num px-2 py-1.5 text-right font-medium">{h}</th>)}
                <th className="px-3 py-1.5 font-medium">{t("thermo.source")}</th>
                <th className="w-10" />
              </tr>
            </thead>
            <tbody>
              {pairs.map(({ i, j, cells }) => (
                <tr key={`${i}|${j}`} className="border-t border-border">
                  <td className="px-3 py-1">{t("thermo.henry.in", { gas: name(i), solvent: name(j) })}</td>
                  {cells.map((cell, k) => (
                    <td key={cell.name} className="px-2 py-1 text-right">
                      <ParamInput label={t("thermo.edit_param", { param: HEADS[k], i: name(i), j: name(j) })} value={cell.value} digits={k === 3 ? 6 : 4} lang={i18n.resolvedLanguage}
                        onSet={(value) => dispatch({ type: "set_parameters", // one value of the user replaces the whole correlation
                          parameters: cells.map((c): BinaryParameter => ({ i, j, name: c.name, value: c === cell ? value : c.value, source: "user" })) })} />
                    </td>
                  ))}
                  <td className="px-3 py-1">
                    <span className={cells[0].source === "missing" ? "rounded-sm bg-surface-muted px-1.5 py-0.5 text-xs text-warn-text" : "rounded-sm bg-surface-muted px-1.5 py-0.5 text-xs text-muted"}>
                      {t(`thermo.sources.${cells[0].source}`)}
                    </span>
                  </td>
                  <td className="px-1 text-right">
                    {cells[0].source === "user" && (
                      <Button variant="ghost" size="sm" aria-label={t("thermo.reset")} title={t("thermo.reset")} onClick={() => dispatch({ type: "clear_pair", i, j })}>
                        <RotateCcw aria-hidden />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-xs text-subtle">{t("thermo.henry.note")}</p>
        </>
      )}
    </section>
  );
}
