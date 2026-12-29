import { useTranslation } from "react-i18next";
import { InputBlock, InputRow, tableInput } from "@/components/InputTable";
import { fixedLayer } from "@/drawing/model";
import type { Unit } from "@/opd/types";
import { canConnect, type Endpoint } from "@/state/flowsheet";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { unitDef } from "./catalog";

/**
 * Ports of a unit as lists: what each is connected to, and where a free one can go (T1022). The same
 * as drawing a line on the canvas, for the keyboard, a screen reader or a small touch screen.
 */
export function Connections({ unit, onStream }: { unit: Unit; onStream?: (id: string) => void }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const def = unitDef(unit.type);
  if (!def || (doc.assignment && !onStream)) return null;
  const others = doc.units.filter((u) => u.id !== unit.id);
  const row = (port: string, out: boolean) => {
    const mine: Endpoint = { unit: unit.id, port };
    const ends = (other: Endpoint) => (out ? { from: mine, to: other } : { from: other, to: mine });
    const streams = doc.streams.filter((s) => { const e = out ? s.from : s.to; return e.unit === unit.id && e.port === port; });
    const free = others.flatMap((u) => (out ? unitDef(u.type)?.inlets : unitDef(u.type)?.outlets)?.map((p) => ({ unit: u.id, port: p })) ?? [])
      .filter((other) => { const { from, to } = ends(other); return canConnect(doc, from, to); });
    const name = t(`flowsheet.ports.${port}`);
    const key = `${out}${port}`;
    const values = <div className="flex min-w-0 flex-col items-end gap-1">
      {streams.map((s) => {
        const line = <>{s.id} {out ? "→" : "←"} {out ? s.to.unit : s.from.unit}</>;
        return onStream ? <a key={s.id} href="#" className="num break-all text-end text-accent-strong underline"
          onClick={(e) => { e.preventDefault(); onStream(s.id); }}>{line}</a> : <span key={s.id} className="num">{line}</span>;
      })}
      {!doc.assignment && !fixedLayer(doc, "pipes") && free.length > 0 ? (
        <select disabled={readOnly} aria-label={t("connections.connect", { port: name })} value="" className={onStream ? tableInput : `${tableInput} max-w-[11.5rem]`}
          onChange={(e) => { const [u, p] = JSON.parse(e.target.value) as [string, string]; dispatch({ type: "connect", ...ends({ unit: u, port: p }) }); }}>
          <option value="" disabled>{t("connections.choose")}</option>
          {free.map((f) => <option key={`${f.unit} ${f.port}`} value={JSON.stringify([f.unit, f.port])}>{f.unit} · {t(`flowsheet.ports.${f.port}`)}</option>)}
        </select>
      ) : !streams.length && <span className="text-muted">{t("connections.none")}</span>}
    </div>;
    return onStream ? <InputRow key={key} label={name}>{values}</InputRow>
      : <div key={key} className="flex items-center justify-between gap-2"><span className="text-muted">{name}</span>{values}</div>;
  };
  const rows = <>{def.inlets.map((p) => row(p, false))}{def.outlets.map((p) => row(p, true))}</>;
  if (onStream) return <><InputBlock><h3 className="font-semibold">{t("connections.title")}</h3></InputBlock>{rows}</>;
  return (
    <details className="rounded-md border border-border bg-surface p-3 text-sm">
      <summary className="cursor-pointer font-semibold">{t("connections.title")}</summary>
      <div className="mt-2 flex flex-col gap-2">
        {rows}
      </div>
    </details>
  );
}
