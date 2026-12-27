/**
 * The property methods for the mixture of a process, side by side (T1416). It lives outside the page, so that it goes on
 * while the user looks at something else. The engine is asked method by method, so that there is progress and a stop.
 */
import { useSyncExternalStore } from "react";
import type { Calculation, EngineIssue } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { CASES } from "@/analysis/validationCases";
import { METHODS } from "./methods";

export interface PairParameters { i: string; j: string; source: string; reference?: string; temperature?: [number, number]; groups?: string[][] }
export interface MethodParameters { method: ThermoPackage; components: { component: string; needs: string[] }[]; pairs: PairParameters[] }
export interface PairBehaviour {
  i: string; j: string; pressure: number; status: "searched" | "gas" | "failed" | "unfinished"; boiling: [number, number] | null;
  azeotropes: { kind: "homogeneous" | "heterogeneous"; x: number; temperature: number }[]; liquids: { temperature: number; x: [number, number]; boiling: boolean }[];
}
export interface MethodBehaviour { method: ThermoPackage; status: string; pairs: PairBehaviour[] }
/** What the parameters fitted to measurements say about a boiling pair. */
export interface Fact {
  i: string; j: string; pressure: number; split: boolean | null; azeotrope: boolean | null; methods: ThermoPackage[]; why_open: string | null;
  x?: [number, number]; temperature?: [number, number]; solubility?: { component: string; x: number; temperature: number; reference?: string };
}
export interface MethodReason {
  code: string; source: string; i?: string; j?: string; methods?: ThermoPackage[]; components?: string[]; pairs?: [string, string][];
  missing?: { component: string; needs: string[] }[]; own?: { x: number; temperature: number }; x?: [number, number]; percent?: number;
  temperature?: number | [number, number] | null; pressure?: number | null; limit?: number;
}
export interface Verdict { method: ThermoPackage; verdict: "left_out" | "remains"; reasons: MethodReason[]; cautions: MethodReason[] }
export interface Judgement { facts: Fact[]; open: Fact[]; unclassed: string[]; methods: Verdict[]; conclusion: "remaining" | "none_remains" | "nothing_known" }

/** Published measurements of the mixture or of a part of it, and the methods that the Validation Center compares with them. */
export interface PublishedCase {
  case: string; title: { en: string; tr: string }; source: { text: string; url?: string }; components: string[]; whole: boolean; methods: ThermoPackage[];
  temperature: [number, number]; pressure: [number, number]; points: number;
}

export interface MethodSearch {
  state: "idle" | "running" | "done" | "failed";
  /** The mixture that was asked about; another one makes the answer old. */
  mixture?: string;
  running?: ThermoPackage;
  done: number;
  total: number;
  parameters: MethodParameters[];
  behaviour: MethodBehaviour[];
  judgement?: Judgement;
  evidence: PublishedCase[];
  issues: EngineIssue[];
  error?: string;
  stopping: boolean;
  /** Stopped before every method was asked. */
  stopped: boolean;
}

/** Seconds per method in which its azeotropes and second liquids are searched. */
export const BUDGET = 20;
/** These say what is known of a pair, so they are asked even where they are left out for another pair. */
export const WITNESSES: ThermoPackage[] = ["NRTL", "UNIQUAC", "WILSON", "UNIFAC_DORTMUND", "PR", "SRK", "LKP", "GERG2008", "PCSAFT", "CPA"];
/** They take most of the time, so they come last: whoever stops earlier has the rest. */
const SLOW: ThermoPackage[] = ["PSRK", "PCSAFT", "CPA"];

const IDLE: MethodSearch = { state: "idle", done: 0, total: 0, parameters: [], behaviour: [], evidence: [], issues: [], stopping: false, stopped: false };
const searches = new Map<string, MethodSearch>();
const listeners = new Set<() => void>();
const set = (id: string, search: MethodSearch) => { searches.set(id, search); listeners.forEach((l) => l()); };
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };

export const useMethodSearch = (id: string) => useSyncExternalStore(subscribe, () => searches.get(id) ?? IDLE);
export const clearMethodSearches = () => { searches.clear(); listeners.forEach((l) => l()); };

/** What the answer depends on: everything but the chosen method, which the search does not look at. */
export const mixtureOf = (doc: Pick<Flowsheet, "components" | "thermo">) =>
  JSON.stringify([doc.components, doc.thermo.binary_parameters ?? [], doc.thermo.k_values ?? []]);

/** Ends after the method that runs; what is known by then is judged and stays. */
export function stopSearch(id: string) {
  const search = searches.get(id);
  if (search?.state === "running") set(id, { ...search, stopping: true });
}

/** `doc.results`: those of the last run if they still hold; then the search is at the pressures and temperatures of the separators. */
export async function searchMethods(id: string, client: EngineClient, doc: Omit<Flowsheet, "results"> & { results?: unknown }) {
  if (searches.get(id)?.state === "running") return;
  let search: MethodSearch = { ...IDLE, state: "running", mixture: mixtureOf(doc) };
  const update = (part: Partial<MethodSearch>) => { search = { ...search, stopping: searches.get(id)?.stopping ?? false, ...part }; set(id, search); };
  const ask = async <T,>(call: Calculation, request: unknown): Promise<T> => {
    const answer = await client.calculate(call, doc, request) as unknown as T & { ok: boolean; issues: EngineIssue[] };
    if (!answer.ok) throw new Refused(answer.issues);
    return answer;
  };
  const judge = (behaviour: MethodBehaviour[]) => ask<Judgement>("eliminate_methods", { behaviour });
  update({ stopping: false });
  try {
    update({ parameters: (await ask<{ methods: MethodParameters[] }>("method_parameters", {})).methods });
    update({ evidence: (await ask<{ cases: PublishedCase[] }>("method_evidence", { cases: CASES.filter((c) => c.group === "vle") })).cases });
    const lacking = new Set(search.parameters.filter((m) => m.components.length > 0).map((m) => m.method));
    const open = new Set((await judge([])).methods.filter((m) => m.reasons.every((r) => r.code === "nonpolar_only")).map((m) => m.method));
    // Raoult's law has no azeotrope and one liquid; nothing is to be calculated.
    const asked = [...WITNESSES, ...METHODS.map((m) => m.id).filter((m) => !WITNESSES.includes(m))]
      .sort((a, b) => SLOW.indexOf(a) - SLOW.indexOf(b))
      .filter((m) => m !== "IDEAL" && !lacking.has(m) && (open.has(m) || WITNESSES.includes(m)));
    const total = doc.components.length > 1 ? asked.length : 0;
    update({ total });
    for (const method of asked.slice(0, total)) {
      if (search.stopping) break;
      update({ running: method });
      const { methods } = await ask<{ methods: MethodBehaviour[] }>("method_behaviour", { methods: [method], budget: BUDGET });
      update({ behaviour: [...search.behaviour, ...methods], done: search.done + 1 });
    }
    update({ running: undefined });
    update({ state: "done", judgement: await judge(search.behaviour), stopping: false, stopped: search.done < total });
  } catch (error) {
    update({ state: "failed", running: undefined, stopping: false, ...(error instanceof Refused ? { issues: error.issues } : { error: String(error) }) });
  }
}

class Refused extends Error {
  constructor(readonly issues: EngineIssue[]) { super("refused"); }
}
