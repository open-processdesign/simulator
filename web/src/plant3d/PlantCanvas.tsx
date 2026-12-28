import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Placed } from "./model";
import { paletteAt } from "./palette";
import type { Pipe } from "./pipes";
import { PERSON, Viewer } from "./viewer";

/** The drawing itself. It lives as long as the section is open; closing it gives everything back. */
export function PlantCanvas({ placed, pipes, dark, onMove }: { placed: Placed[]; pipes: Pipe[]; dark: boolean; /** Lets the pointer move equipment. */ onMove?: (unit: string, by: [number, number]) => void }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const host = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const [failed, setFailed] = useState(false);
  const [grid, setGrid] = useState(1);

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
    const lost = () => setFailed(true);
    view.canvas.addEventListener("webglcontextlost", lost);
    return () => {
      viewer.current = null;
      view.canvas.removeEventListener("webglcontextlost", lost);
      view.dispose();
    };
  }, []);

  useEffect(() => { if (host.current) viewer.current?.setPalette(paletteAt(host.current)); }, [dark]);

  useEffect(() => { if (viewer.current) viewer.current.onMove = onMove ?? null; }, [onMove]);

  const framed = useRef(false);
  useEffect(() => {
    const view = viewer.current;
    if (!view) return;
    view.show(placed, pipes, !framed.current);
    framed.current = placed.length > 0;
    setGrid(view.grid);
  }, [placed, pipes]);

  if (failed) return <p role="alert" className="rounded-md border border-warn bg-surface px-3 py-2 text-sm text-warn-text">{t("plant3d.no_webgl")}</p>;
  const metres = (v: number, digits: number) => `${formatNumber(units.toDisplay("length", v), i18n.resolvedLanguage, digits)} ${units.unit("length")}`;
  return (
    <div data-theme={dark ? "dark" : undefined} className="relative h-[66vh] min-h-80 overflow-hidden rounded-md border border-border bg-bg text-text">
      <div ref={host} role="img" aria-label={t("plant3d.picture", { count: placed.length })} className="absolute inset-0" />
      <p className="pointer-events-none absolute left-3 top-3 rounded-sm bg-surface/85 px-2 py-1 text-xs font-medium">{t("plant3d.concept")}</p>
      <p className="pointer-events-none absolute bottom-3 left-3 rounded-sm bg-surface/85 px-2 py-1 text-xs text-muted">
        {t("plant3d.scale", { grid: metres(grid, units.set === "ENGLISH" ? 1 : 0), person: metres(PERSON, 2) })}</p>
    </div>
  );
}
