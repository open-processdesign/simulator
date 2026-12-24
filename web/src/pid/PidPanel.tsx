import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/analysis/SafetyFields";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { defaultPosition } from "@/state/flowsheet";
import type { Selection } from "@/state/SelectionProvider";
import {
  FAILS, PLACES, VALVE_TYPES, VARIABLES, addInstrument, addValve, allowedFunctions, editInstrument, editValve, freeSpot, isRelief, pidOf, removeItem,
  type Fail, type Instrument, type InstrumentFunction, type PidRecord, type PidValve, type Place, type ValveType, type Variable,
} from "./model";
import { pipesOf } from "./pipes";
import { Bubble, ReliefValve, ValveBody } from "./symbols";

/** Right pane of the P&ID mode: add to the selected unit or stream, edit the picked item, and list everything. */
export function PidPanel({ selection, picked, onPick }: { selection: Selection; picked: string | null; onPick: (id: string | null) => void }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const pid = pidOf(doc);
  const save = (next: PidRecord, id: string | null) => { dispatch({ type: "set_pid", pid: next }); onPick(id); };
  const instrument = pid.instruments.find((i) => i.id === picked);
  const valve = pid.valves.find((v) => v.id === picked);
  const items = [...pid.instruments, ...pid.valves].sort((a, b) => a.id.localeCompare(b.id, "en", { numeric: true }));
  return (
    <aside aria-label={t("pid.panel")} className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto bg-surface-muted p-4">
      {instrument ? <InstrumentForm key={instrument.id} instrument={instrument} pid={pid} save={save} disabled={readOnly} />
        : valve ? <ValveForm key={valve.id} valve={valve} pid={pid} save={save} disabled={readOnly} />
        : selection && !readOnly ? <AddItems key={selection.id} target={selection} pid={pid} save={save} />
        : <p className="text-sm text-muted">{t("pid.pick")}</p>}
      <section className="flex flex-col gap-1.5">
        <h3 className="text-xs font-medium text-muted">{t("pid.items", { n: items.length })}</h3>
        {items.map((item) => (
          <button key={item.id} type="button" aria-pressed={item.id === picked} onClick={() => onPick(item.id)}
            className={cn("flex items-baseline justify-between gap-3 rounded-sm border bg-surface px-2 py-1 text-left text-sm", item.id === picked ? "border-accent" : "border-border hover:border-border-strong")}>
            <span className="num font-medium">{item.id}</span>
            <span className="truncate text-xs text-muted">
              {"measures" in item ? `${t(`pid.functions.${item.function}`)} · ${item.measures.id}` : `${t(`pid.valves.${item.type}`)} · ${item.stream}`}
            </span>
          </button>
        ))}
      </section>
      <p className="text-xs text-subtle">{t("pid.note")}</p>
    </aside>
  );
}

type Save = (next: PidRecord, id: string | null) => void;

function AddItems({ target, pid, save }: { target: NonNullable<Selection>; pid: PidRecord; save: Save }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const [variable, setVariable] = useState<Variable>("T");
  const place = (id: string) => doc.layout?.[id] ?? defaultPosition(doc.units.findIndex((u) => u.id === id));
  const add = (fn: InstrumentFunction) => {
    const next = addInstrument(pid, { kind: target.kind, id: target.id }, variable, fn,
      freeSpot(doc, target, place, pipesOf(doc, place).map((p) => p.points), fn === "SV"));
    save(next.pid, next.id);
  };
  const tile = "flex flex-col items-center gap-1.5 rounded-sm border border-border bg-surface px-1 py-2 text-center text-[11px] leading-tight hover:border-accent";
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-medium">{t("pid.add_to", { id: target.id })}</h2>
      <SelectField label={t("pid.variable")} value={variable} onChange={(v) => setVariable(v as Variable)}
        options={VARIABLES.map((v) => ({ value: v, label: `${v} · ${t(`pid.variables.${v}`)}` }))} />
      <div className="grid grid-cols-3 gap-2">
        {allowedFunctions(variable).map((fn) => (
          <button key={fn} type="button" className={tile} onClick={() => add(fn)}>
            {fn === "SV" ? <ReliefValve size={32} /> : <Bubble letters={variable + fn} number="" place={fn === "IC" ? "panel" : "field"} shared={fn === "IC"} size={32} />}
            {t(`pid.functions.${fn}`)}
          </button>
        ))}
      </div>
      {target.kind === "stream" && <>
        <h3 className="text-xs font-medium text-muted">{t("pid.valve")}</h3>
        <div className="grid grid-cols-3 gap-2">
          {VALVE_TYPES.map((type) => (
            <button key={type} type="button" className={tile} onClick={() => { const next = addValve(pid, target.id, type); save(next.pid, next.id); }}>
              <ValveIcon type={type} />
              {t(`pid.valves.${type}`)}
            </button>
          ))}
        </div>
      </>}
    </section>
  );
}

const ValveIcon = ({ type }: { type: ValveType }) => (
  <svg viewBox="-20 -25 40 36" width={36} height={32} aria-hidden><path d="M-20 0 H20" stroke="currentColor" strokeWidth={1.4} /><ValveBody type={type} /></svg>
);

function Head({ id, detail, onRemove, disabled }: { id: string; detail: string; onRemove: () => void; disabled: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="flex items-center justify-between gap-2">
      <h2 className="min-w-0"><span className="num font-medium">{id}</span> <span className="text-sm text-muted">{detail}</span></h2>
      {!disabled && <Button variant="ghost" size="sm" aria-label={t("pid.remove", { id })} title={t("pid.remove", { id })} onClick={onRemove}><Trash2 size={15} /></Button>}
    </div>
  );
}

function InstrumentForm({ instrument: i, pid, save, disabled }: { instrument: Instrument; pid: PidRecord; save: Save; disabled: boolean }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const [clash, setClash] = useState(false);
  const edit = (change: Partial<Omit<Instrument, "id">>) => {
    const next = editInstrument(pid, i.id, change);
    setClash(!next);
    if (next) save(next.pid, next.id);
  };
  const link = (value: string) => {
    if (!value.startsWith("new:")) return edit({ valve: value || undefined });
    save(addValve(pid, value.slice(4), "control", i.id).pid, i.id);
  };
  return (
    <section className="flex flex-col gap-3">
      <Head id={i.id} detail={i.measures.id} disabled={disabled} onRemove={() => save(removeItem(pid, i.id), null)} />
      <div className="grid grid-cols-2 gap-3">
        <SelectField label={t("pid.variable")} value={i.variable} disabled={disabled} onChange={(v) => edit({ variable: v as Variable })}
          options={VARIABLES.map((v) => ({ value: v, label: `${v} · ${t(`pid.variables.${v}`)}` }))} />
        <SelectField label={t("pid.function")} value={i.function} disabled={disabled} onChange={(v) => edit({ function: v as InstrumentFunction })}
          options={allowedFunctions(i.variable).map((f) => ({ value: f, label: `${f} · ${t(`pid.functions.${f}`)}` }))} />
        <TextField label={t("pid.number")} value={String(i.number)} disabled={disabled} onCommit={(v) => edit({ number: /^\d+$/.test(v.trim()) ? Number(v) : NaN })} />
        {!isRelief(i) && <SelectField label={t("pid.place")} value={i.place} disabled={disabled} onChange={(v) => edit({ place: v as Place })}
          options={PLACES.map((p) => ({ value: p, label: t(`pid.places.${p}`) }))} />}
      </div>
      {clash && <p role="alert" className="text-sm text-error">{t("pid.clash")}</p>}
      {!isRelief(i) && <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={!!i.shared} disabled={disabled} onChange={(e) => edit({ shared: e.target.checked || undefined })} />
        {t("pid.shared")}
      </label>}
      {i.function === "IC" && <SelectField label={t("pid.moves")} value={i.valve ?? ""} disabled={disabled} onChange={link}
        options={[
          { value: "", label: t("pid.no_valve") },
          ...pid.valves.filter((v) => v.type === "control").map((v) => ({ value: v.id, label: `${v.id} · ${v.stream}` })),
          ...doc.streams.map((s) => ({ value: `new:${s.id}`, label: t("pid.new_valve", { id: s.id }) })),
        ]} />}
    </section>
  );
}

function ValveForm({ valve: v, pid, save, disabled }: { valve: PidValve; pid: PidRecord; save: Save; disabled: boolean }) {
  const { t } = useTranslation();
  const edit = (change: Partial<Omit<PidValve, "id">>) => save(editValve(pid, v.id, change), v.id);
  const loop = pid.instruments.filter((i) => i.valve === v.id).map((i) => i.id).join(", ");
  return (
    <section className="flex flex-col gap-3">
      <Head id={v.id} detail={v.stream} disabled={disabled} onRemove={() => save(removeItem(pid, v.id), null)} />
      <div className="grid grid-cols-2 gap-3">
        <SelectField label={t("pid.valve")} value={v.type} disabled={disabled} onChange={(type) => edit({ type: type as ValveType })}
          options={VALVE_TYPES.map((type) => ({ value: type, label: t(`pid.valves.${type}`) }))} />
        {v.type === "control" && <SelectField label={t("pid.fail")} value={v.fail ?? ""} disabled={disabled} onChange={(fail) => edit({ fail: (fail || undefined) as Fail | undefined })}
          options={[{ value: "", label: "–" }, ...FAILS.map((f) => ({ value: f, label: t(`pid.fails.${f}`) }))]} />}
      </div>
      <SelectField label={t("pid.position")} value={String(v.at)} disabled={disabled} onChange={(at) => edit({ at: Number(at) })}
        options={[...new Set([0.12, 0.25, 0.38, 0.62, 0.75, 0.88, v.at])].sort((a, b) => a - b).map((at) => ({ value: String(at), label: `${Math.round(at * 100)} %` }))} />
      {loop && <p className="text-sm text-muted">{t("pid.moved_by", { id: loop })}</p>}
    </section>
  );
}
