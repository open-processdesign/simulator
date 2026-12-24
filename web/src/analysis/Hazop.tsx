import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { cn } from "@/lib/utils";
import { dropLostRatings, isoToday, rankMatrix, riskClass, safetyOf, type HazopAction, type HazopRow, type HazopSheet, type Level, type Rating, type RiskMatrix } from "@/safety/record";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { nextId } from "@/state/flowsheet";
import { Badge, CheckMessages, DateField, SafetyNote, SelectField, TextField, nodeKey, useCheck, useNodes } from "./SafetyFields";
import { Card } from "./shared";

const STATUS = ["open", "reviewed", "closed"] as const;

/** Background of a risk class: one hue, stronger with the rank. */
const shade = (matrix: RiskMatrix, id: string) => {
  const rank = matrix.classes.findIndex((c) => c.id === id);
  return `color-mix(in srgb, var(--opd-accent) ${matrix.classes.length > 1 ? Math.round((rank * 55) / (matrix.classes.length - 1)) : 0}%, var(--opd-surface))`;
};

function ClassTag({ matrix, rating }: { matrix?: RiskMatrix; rating?: Rating | null }) {
  const found = riskClass(matrix, rating);
  return found && matrix ? <span className="rounded-sm border border-border-strong px-1.5 text-xs" style={{ background: shade(matrix, found.id) }}>{found.label}</span> : <span className="text-subtle">–</span>;
}

/** HAZOP worksheet with actions and a risk matrix (T264, T265). */
export function Hazop() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { client, status } = useEngine();
  const nodes = useNodes(doc);
  const sheet = safetyOf(doc).hazop;
  const [chosen, setChosen] = useState(nodes[0] ? nodeKey(nodes[0].node) : "");
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const latest = useRef(sheet);
  latest.current = sheet;
  const today = isoToday();
  const answer = useCheck("hazop", { units: doc.units, streams: doc.streams }, sheet.rows.length ? { ...sheet, as_of: today } : null);
  const summary = answer.result?.ok ? answer.result.summary : undefined;
  // A matrix with several falling cells is one thing to correct.
  const findings = (answer.result?.findings ?? []).filter((f, k, all) => f.row_index !== undefined || all.findIndex((x) => x.check === f.check) === k);

  const save = (next: Partial<HazopSheet>) => dispatch({ type: "set_safety", input: { hazop: { ...latest.current, ...next } } });
  const change = (index: number, next: Partial<HazopRow>) => save({ rows: latest.current.rows.map((r, k) => (k === index ? { ...r, ...next } : r)) });
  const known = new Set(nodes.map((n) => nodeKey(n.node)));
  // Rows of a unit or stream that was deleted stay reachable.
  const lost = [...new Set(sheet.rows.map((r) => nodeKey(r.node)))].filter((k) => !known.has(k));
  const options = [...nodes.map((n) => ({ value: nodeKey(n.node), label: n.label })), ...lost.map((k) => ({ value: k, label: t("safety.hazop.deleted_node", { id: k.slice(k.indexOf(":") + 1) }) }))]
    .map((o) => { const n = sheet.rows.filter((r) => nodeKey(r.node) === o.value).length; return n ? { ...o, label: `${o.label} (${n})` } : o; });
  const node = options.some((o) => o.value === chosen) ? chosen : options[0]?.value ?? "";
  const rows = sheet.rows.map((row, index) => ({ row, index })).filter(({ row }) => nodeKey(row.node) === node);

  const prepare = async () => {
    if (!client) return;
    const target = nodes.find((n) => nodeKey(n.node) === node)!.node;
    try {
      const result = await client.calculate("hazop_template", { units: doc.units, streams: doc.streams }, { nodes: [target] });
      const present = new Set(latest.current.rows.map((r) => r.id));
      save({ rows: [...latest.current.rows, ...((result.rows ?? []) as unknown as HazopRow[]).filter((r) => !present.has(r.id))] });
      setError("");
    } catch (e) {
      setError(String(e));
    }
  };
  const goTo = (index: number) => {
    const row = sheet.rows[index];
    if (row) { setChosen(nodeKey(row.node)); setOpen(index); }
  };

  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-80 max-w-full"><SelectField label={t("safety.hazop.node")} value={node} options={options} onChange={(v) => { setChosen(v); setOpen(null); }} /></div>
        <Button type="button" disabled={readOnly || status.state !== "ready" || !known.has(node)} onClick={() => void prepare()}>{t("safety.hazop.prepare")}</Button>
        {summary && <Badge tone={summary.review_complete ? "ok" : "plain"}>{t(summary.review_complete ? "safety.hazop.complete" : "safety.hazop.incomplete")}</Badge>}
      </div>
      {error && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error })}</p>}
      <CheckMessages answer={answer} />
      {summary && (
        <p className="text-sm text-muted">
          {t("safety.hazop.counts", { open: summary.rows_by_status.open, reviewed: summary.rows_by_status.reviewed, closed: summary.rows_by_status.closed, actions: summary.open_actions.length, overdue: summary.overdue_actions.length })}
          {summary.nodes_without_rows.length > 0 && ` ${t("safety.hazop.uncovered", { list: summary.nodes_without_rows.map((n) => n.id).join(", ") })}`}
        </p>
      )}
      <Card title={t("safety.hazop.worksheet")}>
        {!rows.length ? <p className="text-sm text-muted">{t("safety.hazop.empty")}</p> : (
          <ul className="flex flex-col">
            {rows.map(({ row, index }) => (
              <li key={`${row.id}-${index}`} className="border-b border-border last:border-b-0">
                <button type="button" aria-expanded={open === index} onClick={() => setOpen(open === index ? null : index)}
                  className={cn("flex w-full items-center gap-3 px-1 py-1.5 text-left text-sm hover:bg-surface-muted", open === index && "bg-surface-muted")}>
                  <span className="w-44 shrink-0 font-medium">{t(`safety.parameters.${row.parameter}`, { defaultValue: row.parameter })}: {t(`safety.guides.${row.guide_word}`, { defaultValue: row.guide_word })}</span>
                  <span className="min-w-0 flex-1 truncate text-muted">{row.causes || row.consequences || "–"}</span>
                  {sheet.risk_matrix && <span className="flex shrink-0 items-center gap-1"><ClassTag matrix={sheet.risk_matrix} rating={row.risk_rating?.before} />→<ClassTag matrix={sheet.risk_matrix} rating={row.risk_rating?.after} /></span>}
                  <span className="w-24 shrink-0 text-right"><Badge tone={row.status === "open" ? "plain" : "ok"}>{t(`safety.hazop.status_${row.status}`)}</Badge></span>
                </button>
                {open === index && <RowEditor row={row} matrix={sheet.risk_matrix} today={today} disabled={readOnly} taken={sheet.rows.flatMap((r) => r.actions.map((a) => a.id))}
                  onChange={(next) => change(index, next)} onRemove={() => { setOpen(null); save({ rows: sheet.rows.filter((_, k) => k !== index) }); }} />}
              </li>
            ))}
          </ul>
        )}
      </Card>
      {findings.length > 0 && (
        <Card title={t("safety.findings")}>
          <ul className="flex flex-col gap-1 text-sm">
            {findings.map((f, k) => {
              const row = sheet.rows[f.row_index ?? -1];
              return (
                <li key={k}>
                  {row && <button type="button" className="mr-1 text-accent-strong hover:underline" onClick={() => goTo(f.row_index!)}>
                    {row.node.id}, {t(`safety.parameters.${row.parameter}`, { defaultValue: row.parameter })}: {t(`safety.guides.${row.guide_word}`, { defaultValue: row.guide_word })}</button>}
                  {t(`safety.checks.${f.check}`, { defaultValue: f.check })}
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      <MatrixCard sheet={sheet} disabled={readOnly} counts={answer.result?.ok ? answer.result.risk?.counts_by_cell : undefined} above={answer.result?.ok ? answer.result.risk?.above_tolerance.length : undefined} onSave={save} />
      <p className="text-xs text-subtle">{t("safety.hazop.help")}</p>
      <SafetyNote />
    </div>
  );
}

function RowEditor({ row, matrix, today, taken, disabled, onChange, onRemove }: {
  row: HazopRow; matrix?: RiskMatrix; today: string; taken: string[]; disabled: boolean; onChange: (next: Partial<HazopRow>) => void; onRemove: () => void;
}) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState({ text: "", responsible: "", due_date: "" });
  const setAction = (id: string, next: Partial<HazopAction>) => onChange({ actions: row.actions.map((a) => (a.id === id ? { ...a, ...next } : a)) });
  const complete = draft.text.trim() !== "" && draft.responsible.trim() !== "" && draft.due_date !== "";
  const add = () => {
    onChange({ actions: [...row.actions, { id: nextId("A", taken), text: draft.text.trim(), responsible: draft.responsible.trim(), due_date: draft.due_date, status: "open" }] });
    setDraft({ text: "", responsible: "", due_date: "" });
  };
  const rate = (stage: "before" | "after", next: Rating | null) => onChange({ risk_rating: { ...row.risk_rating, [stage]: next } });
  return (
    <div className="flex flex-col gap-3 bg-surface-muted px-3 pb-3 pt-1">
      <div className="grid gap-3 md:grid-cols-3">
        {(["causes", "consequences", "safeguards"] as const).map((key) => (
          <TextField key={key} label={t(`safety.hazop.${key}`)} value={row[key]} lines={3} disabled={disabled} onCommit={(v) => onChange({ [key]: v })} />
        ))}
      </div>
      {matrix && (
        <div className="grid gap-3 md:grid-cols-2">
          {(["before", "after"] as const).map((stage) => (
            <RatingFields key={stage} title={t(`safety.hazop.risk_${stage}`)} matrix={matrix} rating={row.risk_rating?.[stage]} disabled={disabled} onChange={(r) => rate(stage, r)} />
          ))}
        </div>
      )}
      <div className="flex flex-col gap-1.5">
        <h3 className="text-xs font-semibold">{t("safety.hazop.actions")}</h3>
        {row.actions.map((a) => (
          <div key={a.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <span className="num text-muted">{a.id}</span>
            <span className={cn("min-w-0 flex-1", a.status === "done" && "text-muted line-through")}>{a.text}</span>
            <span className="text-muted">{a.responsible}</span>
            <span className={cn("num", a.status === "open" && a.due_date < today ? "text-error" : "text-muted")}>{a.due_date}</span>
            <label className="flex items-center gap-1 text-xs text-muted">
              <input type="checkbox" checked={a.status === "done"} disabled={disabled} onChange={(e) => setAction(a.id, e.target.checked ? { status: "done", completion_date: today } : { status: "open", completion_date: null })} />
              {t("safety.hazop.done")}
            </label>
            <Button type="button" size="sm" variant="ghost" disabled={disabled} onClick={() => onChange({ actions: row.actions.filter((x) => x.id !== a.id) })}>{t("actions.remove")}</Button>
          </div>
        ))}
        <form className="grid items-end gap-2 md:grid-cols-[1fr_12rem_10rem_auto]" onSubmit={(e) => { e.preventDefault(); if (complete) add(); }}>
          {(["text", "responsible"] as const).map((key) => (
            <label key={key} className="flex flex-col gap-1 text-xs text-muted">{t(`safety.hazop.action_${key}`)}
              <input value={draft[key]} disabled={disabled} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} className="h-7 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text" />
            </label>
          ))}
          <DateField label={t("safety.hazop.action_due")} value={draft.due_date} disabled={disabled} onChange={(v) => setDraft({ ...draft, due_date: v })} />
          <Button type="submit" size="sm" variant="secondary" disabled={disabled || !complete}>{t("safety.hazop.add_action")}</Button>
        </form>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <SelectField label={t("safety.hazop.status")} value={row.status} disabled={disabled} options={STATUS.map((s) => ({ value: s, label: t(`safety.hazop.status_${s}`) }))}
          onChange={(v) => onChange({ status: v as HazopRow["status"], ...(v !== "open" && !row.review_date ? { review_date: today } : {}) })} />
        <TextField label={t("safety.hazop.reviewer")} value={row.reviewer} disabled={disabled} onCommit={(v) => onChange({ reviewer: v })} />
        <DateField label={t("safety.hazop.review_date")} value={row.review_date ?? ""} disabled={disabled} onChange={(v) => onChange({ review_date: v || null })} />
        <Button type="button" size="sm" variant="ghost" className="ml-auto" disabled={disabled} onClick={onRemove}>{t("safety.hazop.remove_row")}</Button>
      </div>
    </div>
  );
}

function RatingFields({ title, matrix, rating, onChange, disabled }: { title: string; matrix: RiskMatrix; rating?: Rating | null; onChange: (r: Rating | null) => void; disabled: boolean }) {
  const { t } = useTranslation();
  const [half, setHalf] = useState<Partial<Rating>>({});
  useEffect(() => setHalf({}), [rating]);
  const now = { ...rating, ...half };
  // The engine takes a rating only with both coordinates.
  const pick = (key: keyof Rating, value: string) => {
    if (!value) { setHalf({}); return onChange(null); }
    const next = { ...now, [key]: value };
    if (next.severity && next.likelihood) onChange({ severity: next.severity, likelihood: next.likelihood });
    else setHalf(next);
  };
  const choices = (levels: Level[]) => [{ value: "", label: "–" }, ...levels.map((l) => ({ value: l.id, label: l.label }))];
  return (
    <fieldset className="flex flex-wrap items-end gap-3">
      <legend className="mb-1 text-xs font-semibold">{title}</legend>
      <SelectField label={t("safety.matrix.severity")} value={now.severity ?? ""} options={choices(matrix.severity)} disabled={disabled} onChange={(v) => pick("severity", v)} />
      <SelectField label={t("safety.matrix.likelihood")} value={now.likelihood ?? ""} options={choices(matrix.likelihood)} disabled={disabled} onChange={(v) => pick("likelihood", v)} />
      <span className="pb-1 text-sm"><ClassTag matrix={matrix} rating={rating} /></span>
    </fieldset>
  );
}

function MatrixCard({ sheet, counts, above, onSave, disabled }: {
  sheet: HazopSheet; counts?: Record<"before" | "after", Record<string, Record<string, number>>>; above?: number; onSave: (next: Partial<HazopSheet>) => void; disabled: boolean;
}) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const matrix = sheet.risk_matrix;
  if (!matrix) return (
    <Card title={t("safety.matrix.title")}>
      <p className="text-sm text-muted">{t("safety.matrix.none")}</p>
      <Button type="button" variant="secondary" className="self-start" disabled={disabled} onClick={() => onSave({ risk_matrix: rankMatrix(5, 5, 3) })}>{t("safety.matrix.start")}</Button>
    </Card>
  );
  const own = ({ example: _e, ...m }: RiskMatrix, next: Partial<RiskMatrix>) => onSave({ risk_matrix: { ...m, ...next } });
  const resize = (s: number, l: number, c: number) => {
    const next = rankMatrix(s, l, c, matrix);
    onSave({ risk_matrix: next, rows: dropLostRatings(sheet.rows, next),
      ...(next.classes.some((x) => x.id === sheet.highest_tolerable_class) ? {} : { highest_tolerable_class: undefined }) });
  };
  const size = [matrix.severity.length, matrix.likelihood.length, matrix.classes.length];
  const rename = (axis: "severity" | "likelihood" | "classes", k: number, label: string) => { if (label.trim()) own(matrix, { [axis]: matrix[axis].map((l, i) => (i === k ? { ...l, label: label.trim() } : l)) }); };
  const sizes = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, k) => ({ value: String(from + k), label: String(from + k) }));
  const count = (stage: "before" | "after", s: string, l: string) => counts?.[stage][s]?.[l] ?? 0;
  return (
    <Card title={t("safety.matrix.title")}>
      {matrix.example && <p className="text-sm text-warn-text">{t("safety.matrix.example")}</p>}
      <div className="flex flex-wrap items-end gap-3">
        <SelectField label={t("safety.matrix.tolerable")} value={sheet.highest_tolerable_class ?? ""} disabled={disabled}
          options={[{ value: "", label: t("safety.matrix.not_set") }, ...matrix.classes.map((c) => ({ value: c.id, label: c.label }))]} onChange={(v) => onSave({ highest_tolerable_class: v || undefined })} />
        <Button type="button" size="sm" variant="secondary" aria-pressed={editing} disabled={disabled} onClick={() => setEditing(!editing)}>{t(editing ? "safety.matrix.done" : "safety.matrix.edit")}</Button>
        {!!above && <Badge tone="error">{t("safety.matrix.above", { count: above })}</Badge>}
      </div>
      {editing && (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <SelectField label={t("safety.matrix.severity_levels")} value={String(size[0])} options={sizes(2, 7)} onChange={(v) => resize(Number(v), size[1], size[2])} />
            <SelectField label={t("safety.matrix.likelihood_levels")} value={String(size[1])} options={sizes(2, 7)} onChange={(v) => resize(size[0], Number(v), size[2])} />
            <SelectField label={t("safety.matrix.class_count")} value={String(size[2])} options={sizes(2, 6)} onChange={(v) => resize(size[0], size[1], Number(v))} />
            {matrix.classes.map((c, k) => <TextField key={c.id} label={t("safety.matrix.class_name", { n: k + 1 })} value={c.label} onCommit={(v) => rename("classes", k, v)} />)}
          </div>
          <p className="text-xs text-subtle">{t("safety.matrix.edit_help")}</p>
        </>
      )}
      <div className="overflow-x-auto">
        <table className="text-sm">
          <thead className="text-xs text-muted">
            <tr><th className="px-2 py-1 text-left font-medium">{t("safety.matrix.severity")} ↓ / {t("safety.matrix.likelihood")} →</th>
              {matrix.likelihood.map((l, j) => <th key={l.id} className="px-1 py-1 font-medium">
                {editing ? <TextField label={t("safety.matrix.level", { axis: t("safety.matrix.likelihood"), n: j + 1 })} value={l.label} onCommit={(v) => rename("likelihood", j, v)} /> : l.label}</th>)}</tr>
          </thead>
          <tbody>
            {matrix.severity.map((s, i) => ({ s, i })).reverse().map(({ s, i }) => (
              <tr key={s.id}>
                <th className="px-2 py-1 text-left text-xs font-medium text-muted">
                  {editing ? <TextField label={t("safety.matrix.level", { axis: t("safety.matrix.severity"), n: i + 1 })} value={s.label} onCommit={(v) => rename("severity", i, v)} /> : s.label}</th>
                {matrix.likelihood.map((l, j) => {
                  const id = matrix.cells[i][j], label = matrix.classes.find((c) => c.id === id)?.label ?? id;
                  const before = count("before", s.id, l.id), after = count("after", s.id, l.id);
                  return (
                    <td key={l.id} className="h-11 min-w-24 border border-border-strong px-2 text-center" style={{ background: shade(matrix, id) }}>
                      {editing ? <SelectField hideLabel label={`${s.label} × ${l.label}`} value={id} options={matrix.classes.map((c) => ({ value: c.id, label: c.label }))}
                        onChange={(v) => own(matrix, { cells: matrix.cells.map((line, a) => line.map((c, b) => (a === i && b === j ? v : c))) })} />
                        : <><span>{label}</span>{before + after > 0 && <span className="num block text-xs">{before} → {after}</span>}</>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-subtle">{t("safety.matrix.help")}</p>
    </Card>
  );
}
