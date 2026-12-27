import { StudyBudget } from "./StudyBudget";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult, Column } from "@/engine/bootstrap";
import type { StudyVariable } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
import { DataTables } from "./DataTable";
import { Grid, useShow } from "./CostTools";
import { List, NeedRun, Range, VariableChoice, useNames, useOptions } from "./StudyTools";

type Goal = { objective?: StudyVariable; goal: "minimize" | "maximize" };
type Bounded = { variable?: StudyVariable; lower?: number; upper?: number };
type Limit = { observe?: StudyVariable; lower?: number; upper?: number };

/** The front as columns, inputs first, for the table and the CSV file. */
function columnsOf(result: AnalysisResult, label: (v: StudyVariable) => string): Record<string, Column> {
  const points = result.points ?? [];
  const column = (list: "variables" | "objectives", v: StudyVariable, k: number): [string, Column] =>
    [`${list}_${k}`, { label: label(v), unit: points[0]?.[list][k].unit ?? "1", values: points.map((p) => p[list][k].value) }];
  return Object.fromEntries([...(result.variables ?? []).map((v, k) => column("variables", v, k)), ...(result.objectives ?? []).map((o, k) => column("objectives", o.objective, k))]);
}

/** Best compromises between two or three goals (T294). */
export function ParetoTool() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const show = useShow();
  const { inputs, outputs, solved } = useOptions();
  const { outcome, run, ready } = useCalculation("pareto");
  const [goals, setGoals] = useState<Goal[]>([{ goal: "minimize" }, { goal: "maximize" }]);
  const [variables, setVariables] = useState<Bounded[]>([{}]);
  const [constraints, setConstraints] = useState<Limit[]>([]);
  const [divisions, setDivisions] = useState(4);
  const [most, setMost] = useState(60);
  const name = (key: string) => t(`analysis.pareto.${key}`);
  const ordered = (x: { lower?: number; upper?: number }) => x.lower === undefined || x.upper === undefined || x.lower < x.upper;
  const complete = goals.length > 1 && goals.every((g) => g.objective) && variables.length > 0
    && variables.every((x) => x.variable && x.lower !== undefined && x.upper !== undefined && ordered(x))
    && constraints.every((x) => x.observe && (x.lower !== undefined || x.upper !== undefined) && ordered(x));
  const whole = (v: number | null, low: number, high: number, set: (v: number) => void) => v !== null && set(Math.min(high, Math.max(low, Math.round(v))));
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={complete ? undefined : t("analysis.study.incomplete")}
      onRun={() => void run(doc, { objectives: goals, variables, constraints, divisions, max_solutions: most })}
      inputs={<>
      <StudyBudget doc={doc} mode="pareto" request={complete ? { objectives: goals, variables, constraints, divisions, max_solutions: most } : undefined} />
        <NeedRun show={!solved} />
        <List title={name("goal")} items={goals} onChange={setGoals} blank={{ goal: "minimize" }} max={3}>
          {(item, set) => <>
            <Choice label={t("analysis.study.goal")} value={item.goal} onChange={(v) => set({ goal: v as "minimize" })}
              options={["minimize", "maximize"].map((v) => ({ value: v, label: t(`analysis.study.${v}`) }))} />
            <VariableChoice label={t("analysis.study.objective")} value={item.objective} options={outputs} onChange={(o) => set({ objective: o?.variable })} />
          </>}
        </List>
        <List title={t("analysis.study.input")} items={variables} onChange={setVariables} blank={{}} max={5}>
          {(item, set) => <>
            <VariableChoice label={t("analysis.study.by_changing")} value={item.variable} options={inputs}
              onChange={(o) => set({ variable: o?.variable, lower: o?.value && 0.9 * o.value, upper: o?.value && 1.1 * o.value })} />
            <Range variable={item.variable} item={item} set={set} />
          </>}
        </List>
        <List title={t("analysis.study.constraint")} items={constraints} onChange={setConstraints} blank={{}} max={10}>
          {(item, set) => <>
            <VariableChoice label={t("analysis.study.result")} value={item.observe} options={outputs} onChange={(o) => set({ observe: o?.variable, lower: undefined, upper: undefined })} />
            <Range variable={item.observe} item={item} set={set} />
          </>}
        </List>
        <QuantityField label={name("divisions")} name="number" value={divisions} onCommit={(v) => whole(v, 2, 12, setDivisions)} />
        <QuantityField label={name("most")} name="number" value={most} onCommit={(v) => whole(v, 1, 5000, setMost)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const objectives = result.objectives ?? [], points = result.points ?? [], knee = result.knee;
        const axis = (k: number) => { const v = objectives[k].objective, u = names.unit(v, points[0].objectives[k].unit); return `${names.label(v)}${u ? ` [${u}]` : ""}`; };
        const at = (p: (typeof points)[number], a: number, b: number): [number, number] => [names.show(objectives[a].objective, p.objectives[a].value), names.show(objectives[b].objective, p.objectives[b].value)];
        const pairs = objectives.length === 3 ? [[0, 1], [0, 2], [1, 2]] : [[0, 1]];
        const row = (v: StudyVariable, q: { value: number; unit: string }, note: string) => ({ key: `${note}${v.kind}${v.id}${v.field}`,
          cells: [names.label(v), note, `${show("number", names.show(v, q.value), 4)} ${names.unit(v, q.unit)}`] });
        return !!points.length && (
          <>
            <KeyFigures items={[{ label: name("points"), kind: "number", value: points.length, digits: 0 }, { label: name("solutions"), kind: "number", value: result.solutions ?? null, digits: 0 }]} />
            {result.limit_reached && <p className="text-sm text-warn-text">{name("limit_reached")}</p>}
            <Card title={name("chart")}>
              {pairs.map(([a, b]) => (
                <XYChart key={`${a}${b}`} title={`${name("chart")} ${names.label(objectives[a].objective)} / ${names.label(objectives[b].objective)}`} xLabel={axis(a)} yLabel={axis(b)}
                  lines={[{ id: "front", name: name("front"), color: "var(--opd-series-1)", dots: true, points: points.map((p) => at(p, a, b)) }]}
                  marks={knee ? [{ x: at(knee, a, b)[0], y: at(knee, a, b)[1], label: name("knee") }] : []} />
              ))}
            </Card>
            {knee && <Card title={name("knee")}>
              <Grid headers={[name("quantity"), name("role"), name("value")]} rows={[...objectives.map((o, k) => row(o.objective, knee.objectives[k], t(`analysis.study.${o.goal}`))),
                ...(result.variables ?? []).map((v, k) => row(v, knee.variables[k], t("analysis.study.input")))]} />
              <p className="text-xs text-subtle">{name("knee_help")}</p>
            </Card>}
            <DataTables result={{ ok: true, issues: [], columns: columnsOf(result, names.label) }} />
          </>
        );
      }}
    </ToolLayout>
  );
}
