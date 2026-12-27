import { beforeEach, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import type { EngineClient } from "@/engine/client";
import type { SequenceReport } from "@/report/sequences";
import type { Comparison } from "./comparison";
import { clearSessions, compare, stop, useSession } from "./session";
import type { Step } from "./steps";
import halted from "./fixtures/halted.json";
import costlier from "./fixtures/costlier.json";

const calculated = (data: unknown) => { const { comparison, report } = structuredClone(data as { comparison: Comparison; report: SequenceReport }); return { comparison: { ...comparison, origin: "calculated" as const }, report }; };
/** As it will be when every step is in the engine; the names stand for the calls. */
const ALL = (["sequences", "screening", "rigorous", "cost"] as const).map((key) => ({ key, call: key })) as unknown as Step[];
const client = (calculate: (name: string) => Promise<unknown>) => ({ calculate: vi.fn(calculate) }) as unknown as EngineClient & { calculate: ReturnType<typeof vi.fn> };
const steps = (c: { calculate: ReturnType<typeof vi.fn> }) => c.calculate.mock.calls.map(([name]) => name).filter((name) => name !== "sequence_report");
const session = () => renderHook(() => useSession("p")).result.current;
const good = async () => ({ ok: true, ...calculated(costlier), issues: [] });

beforeEach(clearSessions);

it("hands the comparison from step to step and asks for the reasons after each", async () => {
  const c = client(good), { comparison } = calculated(costlier);
  await compare("p", c, { doc: 1 }, { request: 1 }, ALL);
  expect(c.calculate.mock.calls.map(([name]) => name)).toEqual(["sequences", "sequence_report", "screening", "sequence_report", "rigorous", "sequence_report", "cost", "sequence_report"]);
  expect(c.calculate.mock.calls[0].slice(1)).toEqual([{ doc: 1 }, { request: 1 }]);
  expect(c.calculate.mock.calls[1].slice(1)).toEqual([null, comparison]);
  expect(c.calculate.mock.calls[2].slice(1)).toEqual([null, comparison]);
  expect(session()).toMatchObject({ state: "done", finished: ["sequences", "screening", "rigorous", "cost"], report: costlier.report });
});

it("leaves out the steps that the engine does not have", async () => {
  const c = client(good);
  await compare("p", c, {}, {}, ALL.map((s) => (s.key === "rigorous" || s.key === "cost" ? { key: s.key } : s)));
  expect(steps(c)).toEqual(["sequences", "screening"]);
});

it("calculates nothing more after an azeotrope", async () => {
  let latest: unknown = costlier;
  const c = client(async (name) => { if (name === "screening") latest = halted; return { ok: true, ...calculated(latest), issues: [] }; });
  await compare("p", c, {}, {}, ALL);
  expect(steps(c)).toEqual(["sequences", "screening"]);
  expect(session()).toMatchObject({ state: "done", report: halted.report });
});

it("keeps what is known when the user stops", async () => {
  const c = client(async (name) => { if (name === "screening") stop("p"); return good(); });
  await compare("p", c, {}, {}, ALL);
  expect(steps(c)).toEqual(["sequences", "screening"]);
  expect(session()).toMatchObject({ state: "done", stopping: false, finished: ["sequences", "screening"] });
});

it("shows the issues of a request that the engine refuses, and the error of a crash", async () => {
  const issue = { severity: "error", code: "sequence_feed", message_key: "issues.sequence_feed", target: null, params: {} };
  await compare("p", client(async () => ({ ok: false, comparison: null, issues: [issue] })), {}, {}, ALL);
  expect(session()).toMatchObject({ state: "done", issues: [issue], finished: [] });
  await compare("p", client(async () => { throw new Error("worker gone"); }), {}, {}, ALL);
  expect(session()).toMatchObject({ state: "failed", error: "Error: worker gone", issues: [] });
});
