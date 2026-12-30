import type { AnalysisResult } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { runInput } from "@/state/runIdentity";
import type { ChartRun } from "./chartSource";

export type AnalysisKind = "pump" | "phase" | "envelope";
export type AnalysisInput =
  | { kind: "pump"; stream: string }
  | { kind: "phase"; type: "txy" | "pxy"; pair: string[]; constant: number }
  | { kind: "envelope"; fractions: Record<string, number> };

type Dataset = {
  input: AnalysisInput;
  key: string;
  physical: string;
  result: AnalysisResult;
  run: ChartRun;
  parent?: number;
};

const latest = new Map<string, Dataset>();
let sequence = 0;

const physical = (doc: Flowsheet, kind: AnalysisKind) => kind === "pump"
  ? runInput(doc) : JSON.stringify([doc.components, doc.thermo]);

export function captureChartAnalysis(document: string, doc: Flowsheet, input: AnalysisInput, parent?: number) {
  const id = ++sequence;
  const signature = physical(doc, input.kind);
  return (result: AnalysisResult | undefined) => {
    if (!result?.ok || !Object.values(result.columns ?? {}).some(c => c.values.length)) return;
    const slot = document + "/" + input.kind;
    if (Number(latest.get(slot)?.run.id) > id) return;
    const key = input.kind === "pump" ? input.stream : input.kind === "phase" ? JSON.stringify([input.type, ...input.pair])
      : JSON.stringify(doc.components.filter(c => input.fractions[c.id] > 0).map(c => c.id));
    latest.delete(slot);
    latest.set(slot, { input, key, physical: signature, result, parent,
      run: { id, document: document + "/" + input.kind, date: new Date().toISOString() } });
    if (latest.size > 24) latest.delete(latest.keys().next().value!);
    window.dispatchEvent(new Event("opd:chart-data"));
  };
}

export function chartAnalysis(document: string, kind: AnalysisKind, doc: Flowsheet, current?: number) {
  const saved = latest.get(document + "/" + kind);
  if (!saved || saved.physical !== physical(doc, kind)) return undefined;
  if (kind === "pump" && (current === undefined || current !== saved.parent)) return undefined;
  return saved;
}
