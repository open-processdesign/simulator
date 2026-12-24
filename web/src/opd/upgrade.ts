/**
 * Opening files of earlier format versions (T1029, docs/FILE_FORMAT.md).
 * A step turns a document of one version into the next. There is none yet: every file so far has version 0.1.
 * The engine has the same list in `opd_engine/migrate.py`; a new step goes into both.
 */
export const FORMAT_VERSION = "0.1";

type Doc = Record<string, unknown>;
export type Steps = Record<string, { to: string; change: (doc: Doc) => Doc }>;
const STEPS: Steps = {};

const isFlowsheet = (data: unknown): data is Doc => !!data && typeof data === "object" && (data as Doc).format === "opd-flowsheet";

/** The document in the present version; anything else is returned as it is and refused by the caller's checks. */
export function upgrade(data: unknown, steps: Steps = STEPS): unknown {
  if (!isFlowsheet(data)) return data;
  let doc: Doc = data;
  for (let step = steps[String(doc.version)]; step; step = steps[String(doc.version)]) {
    doc = { ...step.change({ ...doc }), version: step.to };
  }
  return doc;
}

/** Saved by a later version of the program than this one. */
export function isNewer(data: unknown): boolean {
  if (!isFlowsheet(data) || typeof data.version !== "string" || !/^\d+\.\d+$/.test(data.version)) return false;
  const [major, minor] = data.version.split(".").map(Number);
  const [ownMajor, ownMinor] = FORMAT_VERSION.split(".").map(Number);
  return major > ownMajor || (major === ownMajor && minor > ownMinor);
}
