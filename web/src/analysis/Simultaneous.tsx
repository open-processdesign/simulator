import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation, ValueTable } from "./shared";
import { useNames, Values } from "./StudyTools";

/** Recycle loops and design targets solved together as one system of equations (T286A, T289). */
export function Simultaneous() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { outcome, run, ready } = useCalculation("simultaneous");
  const [method, setMethod] = useState("auto");
  const [unknowns, setUnknowns] = useState("tears");
  const [search, setSearch] = useState(false);
  const targets = doc.study?.adjust ?? [];
  const text = (key: string, options: Record<string, unknown> = {}) => t(`analysis.simultaneous.${key}`, options);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={doc.units.length ? undefined : text("empty")} onRun={() => void run(doc, { method, ...(unknowns === "streams" ? { unknowns } : {}), ...(search ? { search } : {}) })}
      inputs={<>
        <Choice label={text("method")} value={method} onChange={setMethod} options={["auto", "newton", "homotopy"].map((value) => ({ value, label: text(`methods.${value}`) }))} />
        <p className="text-xs text-subtle">{text("method_help")}</p>
        <Choice label={text("system")} value={unknowns} onChange={setUnknowns} options={["tears", "streams"].map((value) => ({ value, label: text(`systems.${value}`) }))} />
        <p className="text-xs text-subtle">{text("system_help")}</p>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={search} onChange={(e) => setSearch(e.target.checked)} />{text("search")}</label>
        <p className="text-xs text-subtle">{text("search_help")}</p>
        <div className="border-t border-border pt-2 text-sm">
          <p className="font-medium">{text("targets")}</p>
          {targets.length ? <ul className="mt-1 flex flex-col gap-1 text-muted">{targets.map((a, k) => <li key={k}>{text("target", { result: names.label(a.observe), input: names.label(a.variable) })}</li>)}</ul>
            : <p className="mt-1 text-xs text-subtle">{text("no_targets")}</p>}
        </div>
      </>}>
      {(r) => {
        const s = r.simultaneous!;
        const v = (key: string) => r.values?.[key]?.value ?? null;
        const figure = (key: string) => ({ label: text(key), kind: "number", value: v(key), digits: 0 });
        const points = s.history.map((h, k) => [k, Math.log10(Math.max(h.residual, 1e-16))] as [number, number]);
        return (
          <>
            <p className="text-sm">{text(s.method === "homotopy" ? "solved_homotopy" : "solved_newton")}</p>
            <KeyFigures items={["iterations", "unknowns", "nonzeros", "unit_evaluations"].map(figure)} />
            {s.adjusted.length > 0 && <Card title={text("found")}>
              <Values rows={s.adjusted.flatMap((a) => [{ variable: a.variable, q: a.value }, { variable: a.observe, q: a.observed }])} names={names} />
            </Card>}
            {s.states && s.states.length > 0 && (() => {
              const cut = Object.keys(s.states[0].streams);
              return <Card title={text("states")}>
                <ValueTable columns={[{ label: text("state"), kind: "number", digits: 0 }, { label: `${text("hottest")}: ${s.states[0].hottest}`, kind: "temperature", digits: 1 },
                  ...cut.flatMap((id) => [{ label: `T ${id}`, kind: "temperature", digits: 1 }, { label: `F ${id}`, kind: "molar_flow", digits: 3 }])]}
                  rows={s.states.map((p, k) => [k + 1, p.temperature.value, ...cut.flatMap((id) => [p.streams[id].temperature.value, p.streams[id].molar_flow.value])])} />
                <p className="mt-2 text-xs text-subtle">{s.states.length > 1 ? text("states_help", { stream: cut.join(", ") }) : text("one_state")}</p>
              </Card>;
            })()}
            {points.length > 1 && <Card title={text("chart")}>
              <XYChart title={text("chart")} xLabel={text("step")} yLabel={text("residual")} lines={[{ id: "r", name: text("residual"), color: "var(--opd-series-1)", points }]} />
            </Card>}
            <p className="text-xs text-subtle">{text("note")}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
