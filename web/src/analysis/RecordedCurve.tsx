import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";

type CurveRecord = Record<string, unknown> & { id: string; source: string; attribution?: string };

/** Fills a tool with the engine's published curve and names its source (T300, T301). */
export function RecordedCurve({ set, onLoad }: { set: "pump_catalog" | "compressor_catalog"; onLoad: (record: CurveRecord) => void }) {
  const { t } = useTranslation();
  const { client, status } = useEngine();
  const [record, setRecord] = useState<CurveRecord | null>(null);
  const load = async () => {
    const answer = await client!.calculate(set, null, {}) as unknown as { records: CurveRecord[] };
    setRecord(answer.records[0]);
    onLoad(answer.records[0]);
  };
  const source = record && (record.attribution ?? new URL(record.source).hostname);
  return (
    <div className="flex flex-col items-start gap-1">
      <Button type="button" variant="secondary" size="sm" disabled={!client || status.state !== "ready"} onClick={() => void load()}>{t("analysis.recorded_curve.load")}</Button>
      {record && <p className="text-xs text-subtle">{t("analysis.recorded_curve.kept", { source })} <a href={record.source} target="_blank" rel="noreferrer" className="text-accent-strong underline">{t("analysis.recorded_curve.from")}</a></p>}
    </div>
  );
}
