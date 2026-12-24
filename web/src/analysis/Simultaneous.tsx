import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
import { useNames, Values } from "./StudyTools";

/** Recycle loops and design targets solved together as one system of equations (T286A, T289). */
export function Simultaneous() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { outcome, run, ready } = useCalculation("simultaneous");
  const [method, setMethod] = useState("auto");
  const targets = doc.study?.adjust ?? [];
  const text = (key: string, options: Record<string, unknown> = {}) => t(`analysis.simultaneous.${key}`, options);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={doc.units.length ? undefined : text("empty")} onRun={() => void run(doc, { method })}
      inputs={<>
        <Choice label={text("method")} value={method} onChange={setMethod} options={["auto", "newton", "homotopy"].map((value) => ({ value, label: text(`methods.${value}`) }))} />
        <p className="text-xs text-subtle">{text("method_help")}</p>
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
