import { useTranslation } from "react-i18next";
import { BookmarkPlus, FolderOpen, Trash2, Ungroup } from "lucide-react";
import { SelectField, TextField } from "@/analysis/SafetyFields";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { editSub, freePorts, portsOf, type OpenPort, type Subflowsheet } from "./model";

/** Properties of a subflowsheet (T275): its name and the ports of its boundary. */
export function SubPanel({ sub, onOpen, onDissolve, onKeep, kept, readOnly }: { sub: Subflowsheet; onOpen: () => void; onDissolve: () => void; onKeep: () => void; /** Whether saving it as a block worked. */ kept?: boolean; readOnly: boolean }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const save = (next: Flowsheet) => dispatch({ type: "set_subflowsheets", subflowsheets: next.subflowsheets });
  const ports = portsOf(doc, sub.id);
  const label = (p: { unit: string; port: string }) => `${p.unit} · ${t(`flowsheet.ports.${p.port}`)}`;
  const others = (p: OpenPort) => (sub.ports ?? []).filter((k) => k.unit !== p.unit || k.port !== p.port);
  return (
    <aside aria-label={t("sub.title")} className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto bg-surface-muted p-4">
      <h2 className="text-sm font-medium"><span className="num">{sub.id}</span> · {t("sub.title")}</h2>
      <TextField key={sub.id} label={t("sub.name")} value={sub.name} disabled={readOnly} onCommit={(name) => name.trim() && save(editSub(doc, sub.id, { name: name.trim().slice(0, 80) }))} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={onOpen}><FolderOpen aria-hidden className="size-4" />{t("sub.open")}</Button>
        <Button size="sm" variant="secondary" disabled={readOnly} onClick={onDissolve}><Ungroup aria-hidden className="size-4" />{t("sub.dissolve")}</Button>
        <Button size="sm" variant="secondary" onClick={onKeep}><BookmarkPlus aria-hidden className="size-4" />{t("sub.keep")}</Button>
      </div>
      {kept !== undefined && <p role="status" className={kept ? "text-xs text-ok" : "text-xs text-error"}>{t(kept ? "sub.kept" : "sub.no_room", { name: sub.name })}</p>}
      {(["in", "out"] as const).map((side) => (
        <section key={side} className="flex flex-col gap-2">
          <h3 className="text-xs font-medium text-muted">{t(`sub.${side}`)}</h3>
          {ports.filter((p) => p.side === side).map((p) => (
            <div key={`${p.unit}:${p.port}`} className="flex items-end gap-1 rounded-sm border border-border bg-surface p-2">
              <div className="min-w-0 flex-1">
                <TextField label={`${label(p)} · ${p.stream ?? t("sub.free")}`} value={p.name ?? ""} disabled={readOnly}
                  onCommit={(name) => save(editSub(doc, sub.id, { ports: [...others(p), { unit: p.unit, port: p.port, ...(name.trim() ? { name: name.trim().slice(0, 40) } : {}) }] }))} />
              </div>
              {!p.stream && <button type="button" disabled={readOnly} aria-label={t("sub.close_port", { port: label(p) })} title={t("sub.close_port", { port: label(p) })}
                onClick={() => save(editSub(doc, sub.id, { ports: others(p) }))} className="rounded-sm p-1.5 text-muted hover:text-error disabled:opacity-50"><Trash2 size={15} /></button>}
            </div>
          ))}
          {!ports.some((p) => p.side === side) && <p className="text-xs text-subtle">–</p>}
        </section>
      ))}
      {!readOnly && freePorts(doc, sub.id).length > 0 && (
        <SelectField label={t("sub.add_port")} value="" options={[{ value: "", label: t("sub.pick_port") }, ...freePorts(doc, sub.id).map((p) => ({ value: `${p.unit}:${p.port}`, label: label(p) }))]}
          onChange={(value) => { const [unit, port] = value.split(":"); if (port) save(editSub(doc, sub.id, { ports: [...(sub.ports ?? []), { unit, port }] })); }} />
      )}
      <p className="text-xs text-subtle">{t("sub.note")}</p>
    </aside>
  );
}
