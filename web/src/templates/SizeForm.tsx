import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { base, size } from "./size";

export function SizeForm({ doc, open }: { doc: Flowsheet; open: (project: Flowsheet) => void }) {
  const { client, status } = useEngine();
  const { t } = useTranslation();
  const original = base(doc);
  const [fields, setFields] = useState({ capacity: String(original.capacity), purity: "",
    recovery: String(original.recovery), factor: String(original.factor), velocity: "" });
  const [answer, setAnswer] = useState<Awaited<ReturnType<typeof size>>>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run() {
    if (!client || busy) return;
    setBusy(true);
    setError("");
    setAnswer(undefined);
    try {
      setAnswer(await size(doc, { capacity: Number(fields.capacity), purity: Number(fields.purity),
        recovery: Number(fields.recovery), factor: Number(fields.factor), velocity: Number(fields.velocity) }, client));
    } catch (e) {
      const key = e instanceof Error && e.message.endsWith("Range") ? e.message : "failed";
      setError(t("templateSize." + key, { max: original.capacity, factor: original.factor }));
    } finally { setBusy(false); }
  }
  return <details className="text-xs">
    <summary className="cursor-pointer py-1 font-medium text-accent-strong">{t("templateSize.title")}</summary>
    <p>{t("templateSize.scope", { max: original.capacity, factor: original.factor })}</p>
    <fieldset className="my-2 grid min-w-0 gap-2" disabled={busy}>
      {(Object.keys(fields) as (keyof typeof fields)[]).map(key =>
        <label key={key}>{t("templateSize." + key)}
          <input type="number" step="any" className="block w-full rounded border border-border bg-surface p-1"
            value={fields[key]} onChange={event => {
              setAnswer(undefined); setError(""); setFields({ ...fields, [key]: event.target.value });
            }} />
        </label>)}
      <Button size="sm" disabled={status.state !== "ready"} onClick={run}>{t(busy ? "templateSize.running" : "templateSize.run")}</Button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    {answer && <div role="status" className="space-y-1">
      <p>{t("templateSize.actual", { value: answer.actual.toPrecision(7) })}</p>
      {answer.project ? <>
        <p>{t("templateSize.sized", { d: answer.diameter.toPrecision(4), n: answer.stages.toPrecision(4),
          q: (answer.duty / 1000).toPrecision(5) })}</p>
        <Button size="sm" onClick={() => open(answer.project!)}>{t("templateSize.open")}</Button>
      </> : <p>{t("templateSize.miss")}</p>}
    </div>}
  </details>;
}
