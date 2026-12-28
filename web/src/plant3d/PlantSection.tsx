import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { PlantItem, PlantLine } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { formatNumber } from "@/lib/format";
import { arrange, ground, overlaps } from "./arrange";
import { colouring, SHOWN, type Shown } from "./colours";
import { Scale } from "./Scale";
import { DimensionTable, LineTable } from "./DimensionTable";
import type { View } from "./inside";
import { Inspector } from "./Inspector";
import { exportPlant } from "./exportPlant";
import { drawn, type Placed } from "./model";
import { paletteAt } from "./palette";
import { MoveBar, useMove } from "./MoveBar";
import { route, type Pipe } from "./pipes";
import { PlantCanvas } from "./PlantCanvas";
import "./plant3d.css";

const NONE: Pipe[] = [];

/** The plant in three dimensions (Module 9): a concept drawing from the dimensions that the engine knows. three.js comes with this file only. */
export function PlantSection({ doc, results }: { doc: Flowsheet; /** Of the last run, if it still fits the flowsheet. */ results: RunResults | null }) {
  const { t, i18n } = useTranslation();
  const shownIn = useUnits();
  const { client, status } = useEngine();
  const [items, setItems] = useState<PlantItem[] | null>(null);
  const [lines, setLines] = useState<PlantLine[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dark, setDark] = useState(false);
  const [moving, setMoving] = useState(false);
  const [labels, setLabels] = useState(true);
  const [walk, setWalk] = useState(false);
  const [compare, setCompare] = useState(false);
  const [view, setView] = useState<View>("closed");
  const [flow, setFlow] = useState(false);
  const [shown, setShown] = useState<Shown | "">("");
  const { selection, setSelection } = useSelection();
  const frame = useRef<HTMLDivElement>(null);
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
  const colours = useMemo(() => (results && shown ? colouring(results, shown) : null), [results, shown]);
  // Nothing moves in a pipe without a flow; the lines of a column itself have no stream, and no number to ask.
  const flowing = useMemo(() => pipes.filter((p) => !results || !p.stream || (results.streams[p.stream]?.molar_flow?.value ?? 0) > 0), [pipes, results]);
  const automatic = useMemo(() => (compare ? arrange(all, { units, streams }) : null), [compare, all, units, streams]);
  const automaticPipes = useMemo(() => (automatic ? route(automatic, { streams }, lines) : []), [automatic, streams, lines]);
  const save = () => { if (frame.current) void exportPlant(doc.name, all, placed, pipes, paletteAt(frame.current)); };
  const clash = useMemo(() => overlaps(placed), [placed]);
  const { readOnly } = useFlowsheet();
  const fixed = readOnly || !!doc.assignment;
  const move = useMove(placed);

  const selected = selection && (selection.kind === "unit" ? units : streams).some((x) => x.id === selection.id) ? selection : null;
  const groundOf = (list: Placed[]) => {
    const [w, d] = ground(list);
    return `${formatNumber(shownIn.toDisplay("length", w), i18n.resolvedLanguage, 0)} × ${formatNumber(shownIn.toDisplay("length", d), i18n.resolvedLanguage, 0)} ${shownIn.unit("length")}`;
  };
  const toggle = (on: boolean, set: (on: boolean) => void, label: string) =>
    <Button type="button" size="sm" variant="secondary" aria-pressed={on} className={on ? "border-accent bg-accent-soft" : ""} onClick={() => set(!on)}>{label}</Button>;

  if (error !== null) return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error })}</p>;
  if (!items) return <p role="status" className="text-sm text-muted">{t(ready ? "run.running" : "plant3d.waiting")}</p>;
  return (
    <>
      {!results && <p className="text-sm text-muted">{t("plant3d.not_solved")}</p>}
      <div className="flex flex-wrap items-center gap-2">
        {toggle(labels, setLabels, t("plant3d.labels"))}
        {toggle(walk, setWalk, t("plant3d.walk"))}
        {toggle(flow, setFlow, t("plant3d.flow"))}
        <select aria-label={t("plant3d.view.title")} value={view} onChange={(e) => setView(e.target.value as View)} className="h-7 rounded-sm border border-border-strong bg-surface px-1.5 text-xs">
          {(["closed", "glass", "cut"] as const).map((v) => <option key={v} value={v}>{t(`plant3d.view.${v}`)}</option>)}
        </select>
        {results && (
          <select aria-label={t("plant3d.colour")} value={shown} onChange={(e) => setShown(e.target.value as Shown | "")} className="h-7 rounded-sm border border-border-strong bg-surface px-1.5 text-xs">
            <option value="">{t("plant3d.colour")}: –</option>
            {SHOWN.map((s) => <option key={s} value={s}>{t(`flowsheet.specs.${s}`)}</option>)}
          </select>
        )}
        {!fixed && toggle(moving, setMoving, t("plant3d.move.title"))}
        {toggle(dark, setDark, t("plant3d.dark"))}
        {toggle(compare, setCompare, t("plant3d.compare"))}
        <Button type="button" size="sm" variant="secondary" onClick={save}>{t("plant3d.export")}</Button>
        {document.fullscreenEnabled && <Button type="button" size="sm" variant="secondary" onClick={() => void frame.current?.requestFullscreen()}>{t("plant3d.full")}</Button>}
        {moving && !fixed && <MoveBar doc={doc} placed={placed} chosen={selected?.kind === "unit" ? selected.id : ""} onChoose={(id) => setSelection({ kind: "unit", id })} />}
      </div>
      <div ref={frame} className="plant-frame flex flex-col gap-3 bg-bg lg:flex-row">
        <PlantCanvas placed={placed} pipes={pipes} dark={dark} labels={labels} walk={walk} view={view} colours={colours} flow={flow} flowing={flowing} selected={selected} onPick={setSelection} onMove={moving && !fixed ? move.by : undefined}
          title={compare ? t("plant3d.yours", { area: groundOf(placed) }) : undefined} />
        {automatic && <PlantCanvas placed={automatic.placed} pipes={automaticPipes} dark={dark} labels={labels} walk={false} view={view} colours={colours} flow={false} flowing={NONE} selected={selected} onPick={setSelection}
          title={t("plant3d.automatic", { area: groundOf(automatic.placed) })} />}
        {selected && <Inspector selected={selected} items={all} lines={lines} doc={doc} results={results} onClose={() => setSelection(null)} />}
      </div>
      {colours && shown && <Scale shown={shown} low={colours.low} high={colours.high} />}
      <p id="plant3d-keys" className="max-w-3xl text-xs text-subtle">{t(walk ? "plant3d.keys_walk" : "plant3d.keys")}</p>
      {clash.length > 0 && <p role="status" className="text-sm text-warn-text">{t("plant3d.move.overlap", { items: clash.slice(0, 5).map((pair) => pair.join(" + ")).join(", ") })}</p>}
      <p className="max-w-3xl text-sm text-muted">{t("plant3d.marks")}</p>
      <DimensionTable items={all} doc={doc} onSelect={(id) => setSelection({ kind: "unit", id })} />
      <LineTable lines={lines} doc={doc} />
    </>
  );
}
