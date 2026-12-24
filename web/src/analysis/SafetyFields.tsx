import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { AnalysisResult, Calculation } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { useDraftText } from "@/components/useDraftText";
import type { Flowsheet } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import type { NodeRef } from "@/safety/record";

const BOX = "rounded-sm border border-border-strong bg-surface text-sm text-text disabled:opacity-60";

/** Text that is stored when the field is left, so that one edit is one undo step. */
export function TextField({ label, value, onCommit, lines, disabled }: {
  label: string; value: string; onCommit: (value: string) => void; lines?: number; disabled?: boolean;
}) {
  const [text, setText] = useDraftText(value);
  const id = useId();
  const props = { id, value: text, disabled, onBlur: () => { if (text !== value) onCommit(text); } };
  return (
    <div className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      <label htmlFor={id}>{label}</label>
      {lines ? <textarea {...props} rows={lines} onChange={(e) => setText(e.target.value)} className={`${BOX} resize-y px-2 py-1`} />
        : <input {...props} onChange={(e) => setText(e.target.value)} className={`${BOX} h-7 px-2`} />}
    </div>
  );
}

export function DateField({ label, value, onChange, disabled }: { label: string; value: string; onChange: (value: string) => void; disabled?: boolean }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted">
      {label}
      <input type="date" value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={`${BOX} h-7 px-2`} />
    </label>
  );
}

export function SelectField({ label, value, options, onChange, disabled, hideLabel }: {
  label: string; value: string; options: { value: string; label: string }[]; onChange: (value: string) => void; disabled?: boolean; hideLabel?: boolean;
}) {
  return (
    <label className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      {!hideLabel && label}
      <select aria-label={label} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={`${BOX} h-7 px-1.5`}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

export const nodeKey = (node: NodeRef) => `${node.kind}:${node.id}`;

/** Every unit and stream of the document as a choice. */
export function useNodes(doc: Flowsheet) {
  const { t } = useTranslation();
  return [
    ...doc.units.map((u) => ({ node: { kind: "unit", id: u.id } as NodeRef, label: `${u.id} · ${t(`units.${u.type}`, { defaultValue: u.type })}` })),
    ...doc.streams.map((s) => ({ node: { kind: "stream", id: s.id } as NodeRef, label: `${s.id} · ${s.from.unit} → ${s.to.unit}` })),
  ];
}

/** The engine's check of an entered record, repeated when the record changes. */
export function useCheck(name: Calculation, doc: unknown, request: unknown | null) {
  const { client, status } = useEngine();
  const [answer, setAnswer] = useState<{ key: string; result?: AnalysisResult; error?: string }>({ key: "" });
  const input = useRef({ doc, request });
  input.current = { doc, request };
  const key = request === null ? "" : JSON.stringify([name, doc, request]);
  const ready = status.state === "ready";
  useEffect(() => {
    if (!client || !ready || !key) return;
    let current = true;
    client.calculate(name, input.current.doc, input.current.request)
      .then((result) => { if (current) setAnswer({ key, result }); })
      .catch((error: unknown) => { if (current) setAnswer({ key, error: String(error) }); });
    return () => { current = false; };
  }, [client, ready, name, key]);
  // The last answer stays visible while the next one is worked out, unless the record is empty.
  return key ? answer : { key: "" };
}

/** Error or input messages of a check; nothing when it went well. */
export function CheckMessages({ answer }: { answer: ReturnType<typeof useCheck> }) {
  const { t } = useTranslation();
  if (answer.error) return <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: answer.error })}</p>;
  return answer.result?.issues.length ? <IssueList issues={answer.result.issues} /> : null;
}

export function Badge({ tone = "plain", children }: { tone?: "plain" | "ok" | "warn" | "error"; children: ReactNode }) {
  const color = { plain: "border-border-strong text-muted", ok: "border-ok text-ok", warn: "border-warn text-warn-text", error: "border-error text-error" }[tone];
  return <span className={`inline-block whitespace-nowrap rounded-sm border px-1.5 text-xs ${color}`}>{children}</span>;
}

export function SafetyNote() {
  const { t } = useTranslation();
  return <p className="text-xs text-subtle">{t("safety.note")}</p>;
}
