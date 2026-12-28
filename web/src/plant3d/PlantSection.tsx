import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { PlantItem, PlantLine } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { arrange, overlaps } from "./arrange";
import { DimensionTable, LineTable } from "./DimensionTable";
import { drawn } from "./model";
import { MoveBar, useMove } from "./MoveBar";
import { route } from "./pipes";
import { PlantCanvas } from "./PlantCanvas";

/** The plant in three dimensions (Module 9): a concept drawing from the dimensions that the engine knows. three.js comes with this file only. */
export function PlantSection({ doc, results }: { doc: Flowsheet; /** Of the last run, if it still fits the flowsheet. */ results: RunResults | null }) {
  const { t } = useTranslation();
  const { client, status } = useEngine();
  const [items, setItems] = useState<PlantItem[] | null>(null);
  const [lines, setLines] = useState<PlantLine[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dark, setDark] = useState(false);
  const [moving, setMoving] = useState(false);
  const ready = status.state === "ready";
  const { units, streams } = doc;

  useEffect(() => {
    if (!client || !ready) return;
    let current = true;
    client.calculate("plant_dimensions", { ...doc, results }, {}).then((answer) => {
      if (!current) return;
      setError(answer.ok ? null : answer.issues[0]?.code ?? "");
      if (answer.plant_items) { setItems(answer.plant_items); setLines(answer.plant_lines ?? []); }
    }, (e: unknown) => current && setError(String(e)));
    return () => { current = false; };
    // The drawing depends on units, streams and results alone; moving a symbol on the flowsheet changes neither.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, ready, units, streams, results]);

  const all = useMemo(() => drawn(items ?? []), [items]);
  const { layout } = doc;
  const plant = useMemo(() => arrange(all, { units, streams }, Object.fromEntries(Object.entries(layout ?? {}).map(([id, l]) => [id, l.plant]))), [all, units, streams, layout]);
  const { placed } = plant;
  const pipes = useMemo(() => route(plant, { streams }, lines), [plant, streams, lines]);
  const clash = useMemo(() => overlaps(placed), [placed]);
  const { readOnly } = useFlowsheet();
  const fixed = readOnly || !!doc.assignment;
  const move = useMove(placed);

  if (error !== null) return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error })}</p>;
  if (!items) return <p role="status" className="text-sm text-muted">{t(ready ? "run.running" : "plant3d.waiting")}</p>;
  return (
    <>
      {!results && <p className="text-sm text-muted">{t("plant3d.not_solved")}</p>}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="secondary" aria-pressed={dark} onClick={() => setDark(!dark)}>{t("plant3d.dark")}</Button>
        {!fixed && <Button type="button" size="sm" variant="secondary" aria-pressed={moving} onClick={() => setMoving(!moving)}>{t("plant3d.move.title")}</Button>}
        {moving && !fixed && <MoveBar doc={doc} placed={placed} />}
      </div>
      <PlantCanvas placed={placed} pipes={pipes} dark={dark} onMove={moving && !fixed ? move.by : undefined} />
      {clash.length > 0 && <p role="status" className="text-sm text-warn-text">{t("plant3d.move.overlap", { items: clash.slice(0, 5).map((pair) => pair.join(" + ")).join(", ") })}</p>}
      <p className="max-w-3xl text-sm text-muted">{t("plant3d.marks")}</p>
      <DimensionTable items={all} doc={doc} />
      <LineTable lines={lines} doc={doc} />
    </>
  );
}
