import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { PlantItem } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { arrange } from "./arrange";
import { DimensionTable } from "./DimensionTable";
import { drawn } from "./model";
import { PlantCanvas } from "./PlantCanvas";

/** The plant in three dimensions (Module 9): a concept drawing from the dimensions that the engine knows. three.js comes with this file only. */
export function PlantSection({ doc, results }: { doc: Flowsheet; /** Of the last run, if it still fits the flowsheet. */ results: RunResults | null }) {
  const { t } = useTranslation();
  const { client, status } = useEngine();
  const [items, setItems] = useState<PlantItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dark, setDark] = useState(false);
  const ready = status.state === "ready";
  const { units, streams } = doc;

  useEffect(() => {
    if (!client || !ready) return;
    let current = true;
    client.calculate("plant_dimensions", { ...doc, results }, {}).then((answer) => {
      if (!current) return;
      setError(answer.ok ? null : answer.issues[0]?.code ?? "");
      if (answer.plant_items) setItems(answer.plant_items);
    }, (e: unknown) => current && setError(String(e)));
    return () => { current = false; };
    // The drawing depends on units, streams and results alone; moving a symbol on the flowsheet changes neither.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, ready, units, streams, results]);

  const all = useMemo(() => drawn(items ?? []), [items]);
  const placed = useMemo(() => arrange(all), [all]);

  if (error !== null) return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error })}</p>;
  if (!items) return <p role="status" className="text-sm text-muted">{t(ready ? "run.running" : "plant3d.waiting")}</p>;
  return (
    <>
      {!results && <p className="text-sm text-muted">{t("plant3d.not_solved")}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="secondary" aria-pressed={dark} onClick={() => setDark(!dark)}>{t("plant3d.dark")}</Button>
      </div>
      <PlantCanvas placed={placed} dark={dark} />
      <p className="max-w-3xl text-sm text-muted">{t("plant3d.marks")}</p>
      <DimensionTable items={all} doc={doc} />
    </>
  );
}
