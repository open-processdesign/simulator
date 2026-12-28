import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp } from "lucide-react";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Placed } from "./model";
import type { Colouring } from "./colours";
import type { View } from "./inside";
import { paletteAt } from "./palette";
import type { Pipe } from "./pipes";
import { SLOW } from "./pace";
import { PERSON, Viewer, type Pick, type Way } from "./viewer";

const PAD: [Way, typeof ArrowUp][] = [["left", ArrowLeft], ["up", ArrowUp], ["down", ArrowDown], ["right", ArrowRight]];

/** The drawing itself. It lives as long as the section is open; closing it gives everything back. */
export function PlantCanvas({ placed, pipes, dark, labels, walk, view, colours, flow, flowing, selected, onPick, onMove, title }: {
  placed: Placed[]; pipes: Pipe[]; dark: boolean; labels: boolean; walk: boolean; view: View; colours: Colouring | null; flow: boolean; flowing: Pipe[]; selected: Pick; onPick: (pick: Pick) => void;
  /** Which of two arrangements this is. */
  title?: string;
  /** Lets the pointer move equipment. */
  onMove?: (unit: string, by: [number, number]) => void;
}) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const host = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const [failed, setFailed] = useState(false);
  const [grid, setGrid] = useState(1);
  const [detail, setDetail] = useState(0);

  useEffect(() => {
    const element = host.current!;
    let view: Viewer;
    try {
      view = new Viewer(element, paletteAt(element));
    } catch {
      setFailed(true);
      return;
    }
    viewer.current = view;
    view.onDetail = setDetail;
    const lost = () => setFailed(true);
    view.canvas.addEventListener("webglcontextlost", lost);
    return () => {
      viewer.current = null;
      view.canvas.removeEventListener("webglcontextlost", lost);
      view.dispose();
    };
  }, []);

  useEffect(() => { if (host.current) viewer.current?.setPalette(paletteAt(host.current)); }, [dark]);
  useEffect(() => { if (viewer.current) Object.assign(viewer.current, { onMove: onMove ?? null, onPick }); }, [onMove, onPick]);

  const framed = useRef(false);
  useEffect(() => {
    const view = viewer.current;
    if (!view) return;
    view.show(placed, pipes, !framed.current);
    framed.current = placed.length > 0;
    setGrid(view.grid);
  }, [placed, pipes]);
  useEffect(() => { viewer.current?.setLabels(labels); }, [labels, placed]);
  useEffect(() => { viewer.current?.select(selected); }, [selected]);
  useEffect(() => { viewer.current?.setView(view); }, [view]);
  useEffect(() => { viewer.current?.setColours(colours); }, [colours]);
  useEffect(() => { if (viewer.current) { viewer.current.flowing = flowing; viewer.current.draw(); } }, [flowing]);
  useEffect(() => { viewer.current?.setFlow(flow, !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches); }, [flow]);
  const walked = useRef(false);
  useEffect(() => {
    if (walk !== walked.current) viewer.current?.walk(walk);
    walked.current = walk;
  }, [walk]);

  if (failed) return <p role="alert" className="rounded-md border border-warn bg-surface px-3 py-2 text-sm text-warn-text">{t("plant3d.no_webgl")}</p>;
  const metres = (v: number, digits: number) => `${formatNumber(units.toDisplay("length", v), i18n.resolvedLanguage, digits)} ${units.unit("length")}`;
  const key = (e: KeyboardEvent, on: boolean) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (on && e.key === "Escape") onPick(null);
    else if (viewer.current?.key(e.key, on)) e.preventDefault();
  };
  return (
    <div data-theme={dark ? "dark" : undefined} data-detail={detail} className="relative h-[66vh] min-h-80 min-w-0 flex-1 overflow-hidden rounded-md border border-border bg-bg text-text">
      <div ref={host} role="application" tabIndex={0} aria-label={t("plant3d.picture", { count: placed.length }) + (title ? `, ${title}` : "")} aria-describedby="plant3d-keys"
        className="absolute inset-0 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent"
        onKeyDown={(e) => key(e, true)} onKeyUp={(e) => key(e, false)} onBlur={() => PAD.forEach(([way]) => viewer.current?.hold(way, false))} />
      <p className="pointer-events-none absolute left-3 top-3 rounded-sm bg-surface/85 px-2 py-1 text-xs font-medium">{t("plant3d.concept")}{title && <span className="block font-normal text-muted">{title}</span>}</p>
      <p className="pointer-events-none absolute bottom-3 left-3 max-w-[60%] rounded-sm bg-surface/85 px-2 py-1 text-xs text-muted">
        {t("plant3d.scale", { grid: metres(grid, units.set === "ENGLISH" ? 1 : 0), person: metres(PERSON, 2) })}{detail > 0 && <span className="block">{t("plant3d.simpler", { limit: SLOW })}</span>}</p>
      {walk && (
        <div role="group" aria-label={t("plant3d.walk")} className="absolute bottom-3 right-3 flex gap-1">
          {PAD.map(([way, Icon]) => (
            <button key={way} type="button" aria-label={t(`plant3d.ways.${way}`)} className="grid size-10 touch-none select-none place-items-center rounded-sm border border-border-strong bg-surface text-text active:bg-accent-soft"
              onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); viewer.current?.hold(way, true); }}
              onPointerUp={() => viewer.current?.hold(way, false)} onPointerCancel={() => viewer.current?.hold(way, false)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); viewer.current?.hold(way, true); } }} onKeyUp={() => viewer.current?.hold(way, false)}><Icon aria-hidden className="size-4" /></button>
          ))}
        </div>
      )}
    </div>
  );
}
