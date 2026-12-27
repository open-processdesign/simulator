import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { ASK, useAnswers, type MethodDifference, type MethodSolution } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid } from "./CostTools";
import { Card, Choice } from "./shared";

/** The unit at which another method parts from the first one (T1419). `solutions`: the converged ones, the reference first. */
export function MethodParting({ doc, solutions }: { doc: Flowsheet; solutions: MethodSolution[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const [reference, ...others] = solutions;
  const [picked, setPicked] = useState<ThermoPackage | null>(null);
  const other = others.find((s) => s.method === picked) ?? others[0];
  const [answer] = useAnswers<MethodDifference>(client, [ASK.difference(doc, reference, other)]);

  const { method: name, parting } = methodTexts(t, units, i18n.resolvedLanguage, doc);
  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_parting.${k}`, o);
  const body = () => {
    if (!answer) return <p role="status" className="text-sm text-muted">{text("running")}</p>;
    if (typeof answer === "string") return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: answer })}</p>;
    if (!answer.ok) return <IssueList issues={answer.issues} />;
    const rows = answer.units.filter((u) => u.status !== "same");
    return (
      <>
        <p className="text-sm font-medium">{parting.first(answer)}</p>
        {rows.length > 0 && <Grid headers={[t("flowsheet.unit"), text("what")]} rows={rows.map((u) => ({ key: u.unit, cells: [u.unit, parting.unit(u)] }))} />}
        <p className="text-xs text-subtle">{parting.help(answer)}</p>
      </>
    );
  };
  return (
    <Card title={text("title")}>
      {others.length > 1 ? <Choice label={text("against", { name: name(reference.method) })} value={other.method} onChange={(v) => setPicked(v as ThermoPackage)} options={others.map((s) => ({ value: s.method, label: name(s.method) }))} />
        : <p className="text-sm text-muted">{text("against", { name: name(reference.method) })}: {name(other.method)}</p>}
      {body()}
    </Card>
  );
}
