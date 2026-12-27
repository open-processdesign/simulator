import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { resultName } from "@/results/UnitResults";
import type { MethodDifference, MethodSolution, UnitDifference } from "@/thermo/methodSolve";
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
  const [answers, setAnswers] = useState<Record<string, MethodDifference | string>>({});
  const key = `${reference.input}→${other.input}`, answer = answers[key];
  useEffect(() => {
    if (!client || answer) return;
    let alive = true;
    // The other method's parameters and the first one's streams; its study, drawing and notes are not needed.
    client.calculate("method_difference", { ...doc, thermo: reference.thermo, results: { ...reference.results, traces: undefined, profiles: undefined } }, { thermo: other.thermo })
      .then((r) => alive && setAnswers((old) => ({ ...old, [key]: r as unknown as MethodDifference })), (error: unknown) => alive && setAnswers((old) => ({ ...old, [key]: String(error) })));
    return () => { alive = false; };
  }, [client, answer, key, doc, reference, other]);

  const name = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_parting.${k}`, o);
  const number = (v: number, digits: number) => formatNumber(v, i18n.resolvedLanguage, digits);
  const show = (quantity: string, v: number) => `${number(units.toDisplay(quantity, v), units.digits(quantity))} ${units.unit(quantity)}`;
  const found = (u: UnitDifference) => {
    if (u.status === "failed") return u.issue ? issueText(t, u.issue) : "";
    if (u.status === "not_compared") return text("not_compared");
    return u.why.map((w) => w === "flow" ? text("flow", { value: number(100 * u.flow!, 1) })
      : w === "heat" ? text("heat", { name: resultName(t, u.heat!.name), first: show("duty", u.heat!.first), second: show("duty", u.heat!.second) })
      : text(w, { stream: u[w]!.stream, value: w === "temperature" ? show("temperature_difference", u[w]!.value) : number(u[w]!.value, 3) })).join("; ");
  };
  const body = () => {
    if (!answer) return <p role="status" className="text-sm text-muted">{text("running")}</p>;
    if (typeof answer === "string") return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: answer })}</p>;
    if (!answer.ok) return <IssueList issues={answer.issues} />;
    const first = answer.units.find((u) => u.unit === answer.first), limits = answer.thresholds;
    const rows = answer.units.filter((u) => u.status !== "same");
    return (
      <>
        <p className="text-sm font-medium">{first ? text(first.status === "failed" ? "first_failed" : first.loop ? "first_loop" : "first", { unit: first.unit }) : text("none")}</p>
        {rows.length > 0 && <Grid headers={[t("flowsheet.unit"), text("what")]} rows={rows.map((u) => ({ key: u.unit, cells: [u.unit, found(u)] }))} />}
        <p className="text-xs text-subtle">{text("help", { flow: number(100 * limits.flow, 0), temperature: show("temperature_difference", limits.temperature), vapour: number(limits.vapor_fraction, 2), heat: number(100 * limits.heat, 0) })}</p>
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
