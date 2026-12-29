import { useTranslation } from "react-i18next";
import { fixedLayer } from "@/drawing/model";
import { cn } from "@/lib/utils";
import type { Unit } from "@/opd/types";
import { canConnect, type Endpoint } from "@/state/flowsheet";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { unitDef } from "../catalog";
import { UnitSymbol } from "../icons";
import { pictureOf } from "../pictures";
import { currentSubtype } from "../SymbolPicker";

/** A pipe with its arrow head; dashed while nothing is connected. */
function Arrow({ empty }: { empty: boolean }) {
  return (
    <svg aria-hidden viewBox="0 0 100 8" preserveAspectRatio="none" className={cn("h-2 w-full", empty ? "text-border-strong" : "text-muted")}>
      <path d="M0 4 H94" stroke="currentColor" strokeWidth="1.5" strokeDasharray={empty ? "5 4" : undefined} vectorEffect="non-scaling-stroke" />
      <path d="M94 1 L100 4 L94 7 Z" fill="currentColor" />
    </svg>
  );
}

/**
 * The equipment with its inlets on the left and its outlets on the right (T1454). The name of a stream
 * on its arrow opens that stream; a free port offers the places it can be connected to.
 */
export function PortDrawing({ unit, symbol, onDrawing }: { unit: Unit; symbol: string; onDrawing: () => void }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { setSelection, setSettings } = useSelection();
  const def = unitDef(unit.type);
  if (!def) return null;
  const locked = readOnly || !!doc.assignment || fixedLayer(doc, "pipes");
  const picture = pictureOf(unit.type, currentSubtype(unit, doc.layout?.[unit.id]?.symbol));
  const others = doc.units.filter((u) => u.id !== unit.id);

  const port = (name: string, out: boolean) => {
    const mine: Endpoint = { unit: unit.id, port: name };
    const ends = (other: Endpoint) => (out ? { from: mine, to: other } : { from: other, to: mine });
    const streams = doc.streams.filter((s) => { const e = out ? s.from : s.to; return e.unit === unit.id && e.port === name; });
    const free = locked ? [] : others.flatMap((u) => (out ? unitDef(u.type)?.inlets : unitDef(u.type)?.outlets)?.map((p) => ({ unit: u.id, port: p })) ?? [])
      .filter((other) => { const { from, to } = ends(other); return canConnect(doc, from, to); });
    const text = t(`flowsheet.ports.${name}`);
    return (
      <li key={name} data-port={name} className="flex min-w-0 flex-col text-xs">
        <span className="flex min-w-0 items-baseline justify-between gap-1">
          <span className="truncate text-muted">{text}</span>
          {streams.map((s) => (
            <button key={s.id} type="button" title={t("equipment_window.open_stream", { id: s.id })}
              className="num shrink-0 text-sm font-medium text-accent-strong underline-offset-2 hover:underline"
              onClick={() => { setSelection({ kind: "stream", id: s.id }); setSettings({ kind: "stream", id: s.id }); }}>{s.id}</button>
          ))}
          {!streams.length && !free.length && <span className="shrink-0 text-muted">{t("equipment_window.empty_port")}</span>}
        </span>
        <Arrow empty={!streams.length} />
        {streams.map((s) => <span key={s.id} className="num truncate text-muted">{out ? s.to.unit : s.from.unit}</span>)}
        {free.length > 0 && (
          <select aria-label={t("connections.connect", { port: text })} value="" className="h-7 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-1 text-xs text-text"
            onChange={(e) => { const [u, p] = JSON.parse(e.target.value) as [string, string]; dispatch({ type: "connect", ...ends({ unit: u, port: p }) }); }}>
            <option value="" disabled>{t("connections.choose")}</option>
            {free.map((f) => <option key={`${f.unit} ${f.port}`} value={JSON.stringify([f.unit, f.port])}>{f.unit} · {t(`flowsheet.ports.${f.port}`)}</option>)}
          </select>
        )}
      </li>
    );
  };

  return (
    <section aria-label={t("connections.title")} className="grid grid-cols-[minmax(0,1fr)_5.5rem_minmax(0,1fr)] items-center gap-2 rounded-md border border-border bg-surface p-3">
      <ul className="flex min-w-0 flex-col gap-2">{def.inlets.map((p) => port(p, false))}</ul>
      <button type="button" aria-label={t("symbols.title")} title={t("symbols.title")} onClick={onDrawing} className="flex h-24 items-center justify-center rounded-sm p-1 hover:bg-surface-muted">
        {picture ? <img src={picture} alt="" className="size-full object-contain" /> : <UnitSymbol type={symbol} color={doc.layout?.[unit.id]?.color} className="size-full" />}
      </button>
      <ul className="flex min-w-0 flex-col gap-2">{def.outlets.map((p) => port(p, true))}</ul>
    </section>
  );
}
