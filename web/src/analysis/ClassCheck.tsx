import { Check, Download, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { refLabel } from "@/assignment/AssignmentViews";
import { assignmentOf, assignmentSet, changedInputs, checkAll, emptyInputs, isAssignment, parseDocuments, withAnswers, type AssignmentDoc } from "@/assignment/classroom";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { issueText } from "@/flowsheet/SidePanel";
import type { Flowsheet } from "@/opd/types";
import { downloadText, tableCsv } from "@/results/csv";
import type { RunResults } from "@/state/RunProvider";
import { Card } from "./shared";

interface Work { file: string; doc: Flowsheet; assignment: AssignmentDoc }
interface Mark { file: string; assignment: AssignmentDoc; checks: (boolean | null)[]; empty: number; changed: number; error?: string }

const baseName = (file: string) => file.replace(/(\.opd)?\.json$/i, "");
const passed = (m: Mark) => m.checks.filter(Boolean).length;

/** Assignments of a class: one file for the students, and all their files checked at once (T320). */
export function ClassCheck() {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const [assignments, setAssignments] = useState<AssignmentDoc[]>([]);
  const [title, setTitle] = useState("");
  const [work, setWork] = useState<Work[]>([]);
  const [marks, setMarks] = useState<Mark[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [progress, setProgress] = useState<number | null>(null);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  /** Every process of the chosen files; what cannot be read is named. */
  const read = async (files: File[]) => {
    const found: { file: string; doc: Flowsheet }[] = [], failed: string[] = [];
    for (const file of files) {
      try {
        const parsed = parseDocuments(await file.text());
        if (parsed.ok) found.push(...parsed.docs.map((doc) => ({ file: file.name, doc })));
        else failed.push(t(`file.error_${parsed.reason}`, { file: file.name }));
      } catch {
        failed.push(t("documents.readError", { file: file.name }));
      }
    }
    return { found, failed };
  };
  const addAssignments = async (files: File[]) => {
    const { found, failed } = await read(files);
    const next = [...assignments];
    for (const { file, doc } of found) {
      if (!isAssignment(doc)) failed.push(t("analysis.class_check.not_assignment", { file }));
      else if (!assignmentOf(doc, next)) next.push(doc);
    }
    setAssignments(next);
    setProblems(failed);
  };
  const addWork = async (files: File[]) => {
    const { found, failed } = await read(files);
    const next: Work[] = [];
    for (const { file, doc } of found) {
      const assignment = assignmentOf(doc, assignments);
      if (assignment) next.push({ file, doc, assignment });
      else failed.push(t("analysis.class_check.no_match", { file }));
    }
    // A file chosen again replaces the earlier one.
    setWork([...work.filter((w) => !next.some((n) => n.file === w.file && n.assignment === w.assignment)), ...next]);
    setMarks([]);
    setProblems(failed);
  };
  const check = async () => {
    if (!client) return;
    const out: Mark[] = [];
    for (const [k, { file, doc, assignment }] of work.entries()) {
      setProgress(k + 1);
      const mark: Mark = { file, assignment, checks: assignment.assignment.targets.map(() => null), empty: emptyInputs(assignment, doc).length, changed: changedInputs(assignment, doc).length };
      if (!mark.empty) {
        try {
          const { result } = await client.simulate(withAnswers(assignment, doc));
          const issue = result.issues.find((i) => i.severity === "error");
          if (result.converged) mark.checks = await checkAll(assignment, result.document.results as unknown as RunResults);
          else mark.error = issue ? issueText(t, issue) : t("analysis.compare.no_result");
        } catch (e) {
          mark.error = String(e);
        }
      }
      if (!mounted.current) return;
      out.push(mark);
    }
    setMarks(out);
    setProgress(null);
  };
  const notes = (m: Mark) => [
    m.empty ? t("analysis.class_check.empty", { count: m.empty }) : "", m.error ?? "", m.changed ? t("analysis.class_check.changed", { count: m.changed }) : "",
  ].filter(Boolean).join(" ");
  const word = (c: boolean | null) => t(`assignment.${c ? "ok" : c === null ? "missing" : "not_ok"}`);
  const groups = assignments.map((a) => ({ a, rows: marks.filter((m) => m.assignment === a) })).filter((g) => g.rows.length);
  const save = () => downloadText(tableCsv(groups.map(({ a, rows }) => ({
    headers: [a.assignment.title, t("analysis.class_check.passed"), ...a.assignment.targets.map((r) => refLabel(t, r)), t("analysis.class_check.notes")],
    rows: rows.map((m) => [baseName(m.file), `${passed(m)}/${m.checks.length}`, ...m.checks.map(word), notes(m)]),
  })), i18n.resolvedLanguage), "class.csv");

  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <Card title={t("analysis.class_check.assignments")}>
        {!assignments.length ? <p className="text-sm text-muted">{t("analysis.class_check.assignments_help")}</p> : (
          <ul className="flex flex-col gap-1 text-sm">
            {assignments.map((a) => (
              <li key={JSON.stringify(a.assignment.targets)} className="flex items-center gap-3">
                <span className="min-w-0 flex-1 truncate font-medium">{a.assignment.title}</span>
                <span className="text-muted">{t("analysis.class_check.size", { inputs: a.assignment.inputs.length, targets: a.assignment.targets.length })}</span>
                <Button type="button" size="sm" variant="ghost" onClick={() => { setAssignments(assignments.filter((x) => x !== a)); setWork(work.filter((w) => w.assignment !== a)); setMarks([]); }}>{t("actions.remove")}</Button>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Picker label={t("analysis.class_check.add_assignments")} onFiles={addAssignments} />
          {assignments.length > 1 && <>
            <input value={title} onChange={(e) => setTitle(e.target.value)} aria-label={t("analysis.class_check.set_title")} placeholder={t("analysis.class_check.set_title")}
              className="h-8 w-64 rounded-sm border border-border-strong bg-surface px-2 text-sm" />
            <Button type="button" variant="secondary" disabled={!title.trim()} onClick={() => downloadText(assignmentSet(title.trim(), assignments), "assignments.opd.json", "application/json")}>
              <Download aria-hidden />{t("analysis.class_check.save_set")}</Button>
          </>}
        </div>
      </Card>
      {assignments.length > 0 && (
        <Card title={t("analysis.class_check.work")}>
          <p className="text-sm text-muted">{work.length ? t("analysis.class_check.files", { count: work.length }) : t("analysis.class_check.work_help")}</p>
          <div className="flex flex-wrap items-center gap-3">
            <Picker label={t("analysis.class_check.add_work")} onFiles={addWork} />
            <Button type="button" disabled={!work.length || status.state !== "ready" || progress !== null} onClick={() => void check()}>{t("analysis.class_check.check")}</Button>
            {work.length > 0 && <Button type="button" variant="ghost" disabled={progress !== null} onClick={() => { setWork([]); setMarks([]); }}>{t("analysis.class_check.clear")}</Button>}
            <span role="status" className="text-sm text-muted">{progress !== null && t("analysis.class_check.progress", { n: progress, total: work.length })}</span>
          </div>
        </Card>
      )}
      {problems.length > 0 && <ul role="alert" className="flex flex-col gap-1 text-sm text-error">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      {groups.map(({ a, rows }) => (
        <Card key={JSON.stringify(a.assignment.targets)} title={a.assignment.title}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border text-left text-xs text-muted">
                <tr>{[t("analysis.class_check.file"), t("analysis.class_check.passed"), ...a.assignment.targets.map((r) => refLabel(t, r)), t("analysis.class_check.notes")].map((h, k) => <th key={k} className="px-2 py-1.5 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((m) => (
                  <tr key={m.file} className="border-b border-border last:border-b-0">
                    <td className="px-2 py-1">{baseName(m.file)}</td>
                    <td className="num px-2 py-1">{passed(m)}/{m.checks.length}</td>
                    {m.checks.map((c, k) => <td key={k} className="px-2 py-1">{c ? <Check aria-label={word(c)} className="size-4 text-ok" /> : c === null ? <span aria-label={word(c)}>–</span> : <X aria-label={word(c)} className="size-4 text-error" />}</td>)}
                    <td className="px-2 py-1 text-muted">{notes(m)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ))}
      {groups.length > 0 && <Button type="button" variant="secondary" className="self-start" onClick={save}><Download aria-hidden />{t("analysis.csv")}</Button>}
      <p className="text-xs text-subtle">{t("analysis.class_check.help")}</p>
    </div>
  );
}

function Picker({ label, onFiles }: { label: string; onFiles: (files: File[]) => Promise<void> }) {
  const input = useRef<HTMLInputElement>(null);
  return <>
    <Button type="button" variant="secondary" onClick={() => input.current?.click()}>{label}</Button>
    <input ref={input} type="file" hidden multiple aria-label={label} accept=".json,application/json"
      onChange={(e) => { void onFiles(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
  </>;
}
