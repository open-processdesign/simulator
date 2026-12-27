import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Flowsheet, Quantity } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";

type Case = {
  document: Flowsheet; equipment: Record<string, Record<string, Quantity>>;
  missing: string[]; extrapolated: boolean; capital?: Quantity; annual?: Quantity;
};
type Result = { cases?: Case[]; reason?: string; stream?: string };
const targets: Record<string, string> = { valve: "expander", expander: "valve",
  compressor: "multistage_compressor", multistage_compressor: "compressor", heat_exchanger: "heat_exchanger" };
const show = (q: Quantity) => `${q.value.toPrecision(6)} ${q.unit}`;

export function EquipmentAlternatives() {
  const { doc } = useFlowsheet();
  const { t } = useTranslation();
  if (doc.assignment || !doc.units.some(u => targets[u.type])) return null;
  return <details className="mb-4 rounded-md border border-border bg-surface p-3">
    <summary className="cursor-pointer text-sm font-semibold">{t("equipmentChoices.title")}</summary>
    <Comparison key={JSON.stringify(doc)} doc={doc} />
  </details>;
}

function Comparison({ doc }: { doc: Flowsheet }) {
  const { t } = useTranslation();
  const text = (k: string) => t(`equipmentChoices.${k}`);
  const [unit, select] = useState("");
  const [flow, setFlow] = useState("");
  const [fields, set] = useState<Record<string, string>>({});
  const [submitted, submit] = useState("");
  const { ready, run, outcome } = useCalculation("equipment_alternative");
  const desk = useDocuments();
  const target = targets[doc.units.find(u => u.id === unit)?.type ?? ""];
  const hx = target === "heat_exchanger";
  const needed = hx ? (flow === "plate" ? ["plates", "angle"] : []) :
    target === "multistage_compressor" ? ["efficiency", "stages", "intercool"] :
    target && target !== "valve" ? ["efficiency"] : [];
  const request = { unit, ...hx ? { flow } : {}, ...Object.fromEntries(needed.map(k => [k, Number(fields[k])])) };
  const current = JSON.stringify(request);
  const valid = target && (!hx || flow) && needed.every(k => fields[k] && Number(fields[k]) > 0);
  const choose = { value: "", label: t("analysis.study.choose") };
  if (doc.study) return <p className="text-sm">{text("study")}</p>;
  return <div className="mt-3"><ToolLayout ready={ready} outcome={submitted === current ? outcome : { state: "idle" }}
    blocked={valid ? undefined : text("inputs")} action={text("compare")} idle={text("idle")}
    onRun={() => { if (valid && ready) { submit(current); void run(doc, request); } }}
    inputs={<>
      <Choice label={text("unit")} value={unit} options={[choose, ...doc.units.filter(u => targets[u.type])
        .map(u => ({ value: u.id, label: u.id + " · " + text(u.type) }))]}
        onChange={id => { select(id); set({}); setFlow(""); }} />
      {target && <p className="text-xs text-muted">{text(target)} · {text(hx ? "thermal" : "trim")}</p>}
      {hx && <Choice label={text("flow")} value={flow} onChange={setFlow}
        options={[choose, ...["co_current", "counter_current", "plate"].map(value => ({ value, label: text(value) }))]} />}
      {needed.map(k => <label key={k} className="flex justify-between text-sm">{text(k)}
        <input className="num w-24 rounded-sm border border-border-strong bg-surface text-right" type="number"
          step={["stages","plates"].includes(k) ? 1 : "any"} max={k === "efficiency" ? 1 : undefined}
          value={fields[k] ?? ""} onChange={e => set({ ...fields, [k]: e.target.value })} />
      </label>)}
    </>}>
    {raw => {
      const { reason, stream, cases } = raw as Result;
      if (reason) return <p role="alert">{text(reason)} {stream}</p>;
      return <div className="grid gap-3 text-sm 2xl:grid-cols-2">{cases?.map((item, i) =>
        <Card key={i} title={text(i ? "replacement" : "baseline")}>
          {Object.entries(item.equipment).map(([id, metrics]) => <div key={id}>
            <strong>{id} · {text(item.document.units.find(u => u.id === id)!.type)}</strong>
            {Object.entries(metrics).map(([k, q]) => <p key={k}>{text(k)} · {show(q)}</p>)}
          </div>)}
          <p>{text("annual")} · {item.annual ? show(item.annual) : text("unknown")}</p>
          <p>{text("capital")} · {item.capital ? show(item.capital) : text("unknown")}</p>
          {!!item.missing.length && <p>{text("missing")} · {item.missing.join(", ")}</p>}
          {item.extrapolated && <p>{text("extrapolated")}</p>}
          <Button size="sm" variant="secondary" disabled={!desk} onClick={() => desk?.open([structuredClone(item.document)])}>
            {text("open")}
          </Button>
        </Card>)}</div>;
    }}
  </ToolLayout></div>;
}
