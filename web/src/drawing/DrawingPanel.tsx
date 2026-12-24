import { Eye, EyeOff, Lock, LockOpen, MessageSquare, MoveHorizontal, StickyNote, Trash2, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { TextField } from "@/analysis/SafetyFields";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { Selection } from "@/state/SelectionProvider";
import { LAYERS, NOTE_KINDS, drawingOf, editNote, fixedLayer, layerOf, removeNote, setLayer, type DrawingRecord, type NoteKind } from "./model";

const ICONS = { note: StickyNote, callout: MessageSquare, dimension: MoveHorizontal };

/** Right pane for the drawing itself (T277, T278): its layers, and notes, callouts and dimensions. */
export function DrawingPanel({ selection, picked, onPick, onAdd, onClose }: {
  selection: Selection; picked: string | null; onPick: (id: string | null) => void; onAdd: (kind: NoteKind) => void; onClose: () => void;
}) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const drawing = drawingOf(doc);
  const save = (next: DrawingRecord) => dispatch({ type: "set_drawing", drawing: next });
  const note = drawing.notes.find((n) => n.id === picked);
  const fixed = readOnly || fixedLayer(doc, "notes");
  return (
    <aside aria-label={t("drawing.panel")} className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto bg-surface-muted p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium">{t("drawing.panel")}</h2>
        <button type="button" aria-label={t("drawing.close")} title={t("drawing.close")} onClick={onClose} className="rounded-sm p-1 text-muted hover:text-text"><X size={16} /></button>
      </div>
      <section className="flex flex-col gap-1.5">
        <h3 className="text-xs font-medium text-muted">{t("drawing.layers")}</h3>
        {LAYERS.map((layer) => {
          const { hidden, locked } = layerOf(doc, layer);
          const name = t(`drawing.layer.${layer}`);
          return (
            <div key={layer} className="flex items-center gap-1 rounded-sm border border-border bg-surface py-0.5 pl-2 pr-1 text-sm">
              <span className={cn("flex-1", hidden && "text-muted line-through")}>{name}</span>
              <button type="button" disabled={readOnly} aria-pressed={!!hidden} aria-label={t("drawing.hide", { name })} title={t(hidden ? "drawing.hidden" : "drawing.shown")}
                onClick={() => save(setLayer(drawing, layer, { hidden: !hidden }))} className={cn("rounded-sm p-1.5 hover:bg-surface-muted disabled:opacity-50", hidden ? "text-accent-strong" : "text-muted")}>
                {hidden ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
              <button type="button" disabled={readOnly} aria-pressed={!!locked} aria-label={t("drawing.lock", { name })} title={t(locked ? "drawing.locked" : "drawing.unlocked")}
                onClick={() => save(setLayer(drawing, layer, { locked: !locked }))} className={cn("rounded-sm p-1.5 hover:bg-surface-muted disabled:opacity-50", locked ? "text-accent-strong" : "text-muted")}>
                {locked ? <Lock size={15} /> : <LockOpen size={15} />}
              </button>
            </div>
          );
        })}
        <p className="text-xs text-subtle">{t("drawing.layers_note")}</p>
      </section>
      <section className="flex flex-col gap-2">
        <h3 className="text-xs font-medium text-muted">{t("drawing.add")}</h3>
        <div className="grid grid-cols-3 gap-2">
          {NOTE_KINDS.map((kind) => {
            const Icon = ICONS[kind];
            return (
              <button key={kind} type="button" disabled={fixed || (kind === "callout" && !selection)} onClick={() => onAdd(kind)}
                className="flex flex-col items-center gap-1.5 rounded-sm border border-border bg-surface px-1 py-2 text-center text-[11px] leading-tight hover:border-accent disabled:opacity-50 disabled:hover:border-border">
                <Icon size={18} />{t(`drawing.kind.${kind}`)}
              </button>
            );
          })}
        </div>
        <p className="text-xs text-muted">{selection ? t("drawing.callout_to", { id: selection.id }) : t("drawing.callout_pick")}</p>
      </section>
      {note && (
        <section className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-medium text-muted">{t(`drawing.kind.${note.kind}`)}{note.target ? ` · ${note.target.id}` : ""}</h3>
            <button type="button" disabled={fixed} aria-label={t("drawing.remove")} title={t("drawing.remove")} onClick={() => { save(removeNote(drawing, note.id)); onPick(null); }}
              className="rounded-sm p-1 text-muted hover:text-error disabled:opacity-50"><Trash2 size={15} /></button>
          </div>
          <TextField key={note.id} label={t("drawing.text")} value={note.text} lines={note.kind === "dimension" ? undefined : 4} disabled={fixed}
            onCommit={(text) => save(editNote(drawing, note.id, { text: text.slice(0, 500) }))} />
        </section>
      )}
      {drawing.notes.length > 0 && (
        <section className="flex flex-col gap-1.5">
          <h3 className="text-xs font-medium text-muted">{t("drawing.items", { n: drawing.notes.length })}</h3>
          {drawing.notes.map((n) => (
            <button key={n.id} type="button" aria-pressed={n.id === picked} onClick={() => onPick(n.id)}
              className={cn("flex items-baseline justify-between gap-3 rounded-sm border bg-surface px-2 py-1 text-left text-sm", n.id === picked ? "border-accent" : "border-border hover:border-border-strong")}>
              <span className="truncate">{n.text || "–"}</span>
              <span className="shrink-0 text-xs text-muted">{t(`drawing.kind.${n.kind}`)}</span>
            </button>
          ))}
        </section>
      )}
    </aside>
  );
}
