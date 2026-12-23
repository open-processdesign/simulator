/**
 * Work of a class, checked in the instructor's browser (T320, D201). Nothing is uploaded: student
 * files are read from disk, solved here and forgotten when the view closes.
 */
import { diffProcesses } from "@/analysis/processDiff";
import type { Flowsheet, StreamState } from "@/opd/types";
import { parseDocument, type ParseResult } from "@/state/persistence";
import type { RunResults } from "@/state/RunProvider";
import { checkTarget, resultValue, type InputRef } from "./assignment";

export type AssignmentDoc = Flowsheet & { assignment: NonNullable<Flowsheet["assignment"]> };
export const isAssignment = (doc: Flowsheet): doc is AssignmentDoc => Array.isArray(doc.assignment?.targets) && Array.isArray(doc.assignment.inputs);

const SET = "opd-assignment-set";

/** Several assignments in one file for the students; opening it opens each one in a tab. */
export function assignmentSet(title: string, assignments: AssignmentDoc[]): string {
  return JSON.stringify({ format: SET, version: "0.1", title, assignments }, null, 2) + "\n";
}

/** The processes of a file: one flowsheet, or every assignment of a set. */
export function parseDocuments(text: string): { ok: true; docs: Flowsheet[] } | Extract<ParseResult, { ok: false }> {
  let data: { format?: unknown; version?: unknown; assignments?: unknown } | null;
  try { data = JSON.parse(text) as { format?: unknown; version?: unknown; assignments?: unknown } | null; } catch { return { ok: false, reason: "json" }; }
  if (data?.format !== SET) {
    const one = parseDocument(text);
    return one.ok ? { ok: true, docs: [one.doc] } : one;
  }
  if (data.version !== "0.1" || !Array.isArray(data.assignments) || !data.assignments.length) return { ok: false, reason: "format" };
  const docs: Flowsheet[] = [];
  for (const entry of data.assignments) {
    const one = parseDocument(JSON.stringify(entry));
    if (!one.ok) return one;
    docs.push(one.doc);
  }
  return { ok: true, docs };
}

/** The assignment a student file was made from: the salted targets are different in every assignment. */
export function assignmentOf(student: Flowsheet, assignments: AssignmentDoc[]): AssignmentDoc | undefined {
  if (!isAssignment(student)) return undefined;
  const key = (d: AssignmentDoc) => JSON.stringify(d.assignment.targets.map((t) => [t.salt, t.hash]));
  return assignments.find((a) => key(a) === key(student));
}

const read = (doc: Flowsheet, i: InputRef): unknown => (i.kind === "unit" ? doc.units.find((u) => u.id === i.id)?.specs?.[i.name]
  : (doc.streams.find((s) => s.id === i.id)?.state as Record<string, unknown> | undefined)?.[i.name]);

/** The instructor's process with the student's values of the open inputs, so that other changes cannot help. */
export function withAnswers(assignment: AssignmentDoc, student: Flowsheet): Flowsheet {
  const values = assignment.assignment.inputs.map((i) => ({ ...i, value: read(student, i) })).filter((i) => i.value !== undefined);
  const { results: _r, ...doc } = assignment;
  return {
    ...doc,
    units: doc.units.map((u) => {
      const own = values.filter((v) => v.kind === "unit" && v.id === u.id);
      return own.length ? { ...u, specs: { ...u.specs, ...Object.fromEntries(own.map((v) => [v.name, v.value])) } as typeof u.specs } : u;
    }),
    streams: doc.streams.map((s) => {
      const own = values.filter((v) => v.kind === "stream" && v.id === s.id);
      return own.length ? { ...s, state: { ...s.state, ...Object.fromEntries(own.map((v) => [v.name, v.value])) } as StreamState } : s;
    }),
  };
}

export const emptyInputs = (assignment: AssignmentDoc, student: Flowsheet) => assignment.assignment.inputs.filter((i) => read(student, i) === undefined);

/** Locked inputs that differ in the student's file. */
export const changedInputs = (assignment: AssignmentDoc, student: Flowsheet) => diffProcesses(withAnswers(assignment, student), student);

/** One entry per checked result: within tolerance, outside, or not calculated. */
export const checkAll = (assignment: AssignmentDoc, results: RunResults): Promise<(boolean | null)[]> =>
  Promise.all(assignment.assignment.targets.map(async (target) => {
    const found = resultValue(results, target);
    return found ? checkTarget(target, found.value) : null;
  }));
