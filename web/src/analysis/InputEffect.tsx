import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet, Quantity, StudyVariable } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { domain, validRange } from "./studyLimits";

type Props = { doc: Flowsheet; variable: StudyVariable; objective?: StudyVariable; lower?: number; upper?: number; unit: string };

export function InputEffect({ doc, variable, objective, lower, upper, unit }: Props) {
  const { t } = useTranslation();
  const { client, status } = useEngine();
  const [effect, setEffect] = useState<Quantity | "busy" | "failed">();
  const rule = domain(doc, variable);
  const valid = validRange(doc, variable, lower, upper);
  async function measure() {
    if (!client || !objective || lower === undefined || upper === undefined || !valid) return;
    setEffect("busy");
    try {
      const sensitivity = { variable, values: [lower, upper], observe: [objective] };
      const { result } = await client.simulate({ ...doc, study: { ...doc.study, optimize: undefined, sensitivity } });
      const rows = (result.document.results as RunResults | undefined)?.study?.sensitivity?.rows;
      const [a, b] = rows?.map(row => "outputs" in row ? row.outputs[0] : undefined) ?? [];
      if (!result.converged || !a || !b || a.unit !== b.unit || !Number.isFinite(b.value - a.value)) {
        setEffect("failed");
      } else setEffect({ value: b.value - a.value, unit: a.unit });
    } catch {
      setEffect("failed");
    }
  }
  return <div className="space-y-1 text-xs text-muted">
    <p>{rule.range} {rule.range && unit !== "1" && unit} {t(`studyLimits.${rule.reason}`)}</p>
    {!valid && lower !== undefined && upper !== undefined && <p role="alert">{t("studyLimits.invalid")}</p>}
    <Button size="sm" type="button" variant="secondary" disabled={!objective || !valid || status.state !== "ready" || effect === "busy"} onClick={measure}>
      {t("studyLimits.measure")}
    </Button>
    {effect && <p role="status">{typeof effect === "string" ? t(`studyLimits.${effect}`)
      : <>{t("studyLimits.delta")} {effect.value.toPrecision(6)} {effect.unit}</>}</p>}
  </div>;
}
