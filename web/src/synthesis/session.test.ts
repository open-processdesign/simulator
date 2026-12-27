import { beforeEach, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import type { EngineClient } from "@/engine/client";
import type { Comparison } from "./comparison";
import { clearSessions, compare, stop, useSession } from "./session";
import type { Step } from "./steps";
import halted from "./fixtures/halted.json";
import ternary from "./fixtures/ternary.json";

const calculated = (data: unknown) => ({ ...structuredClone(data as Comparison), origin: "calculated" as const });
/** As it will be when every step is in the engine; the names stand for the calls. */
const ALL = (["sequences", "screening", "rigorous", "cost", "report"] as const).map((key) => ({ key, call: key })) as unknown as Step[];
const client = (calculate: (name: string) => Promise<unknown>) => ({ calculate: vi.fn(calculate) }) as unknown as EngineClient & { calculate: ReturnType<typeof vi.fn> };
const called = (c: { calculate: ReturnType<typeof vi.fn> }) => c.calculate.mock.calls.map(([name]) => name);
const session = () => renderHook(() => useSession("p")).result.current;

beforeEach(clearSessions);

it("hands the comparison from step to step", async () => {
  const c = client(async () => ({ ok: true, comparison: calculated(ternary), issues: [] }));
  await compare("p", c, { doc: 1 }, { request: 1 }, {}, ALL);
  expect(called(c)).toEqual(["sequences", "screening", "rigorous", "cost", "report"]);
  expect(c.calculate.mock.calls[0].slice(1)).toEqual([{ doc: 1 }, { request: 1 }]);
  expect(c.calculate.mock.calls[1].slice(1)).toEqual([null, calculated(ternary)]);
  expect(session()).toMatchObject({ state: "done", finished: ["sequences", "screening", "rigorous", "cost", "report"] });
});

it("leaves out the steps that the engine does not have", async () => {
  const c = client(async () => ({ ok: true, comparison: calculated(ternary), issues: [] }));
  await compare("p", c, {}, {}, {}, ALL.map((s) => (s.key === "rigorous" || s.key === "cost" ? { key: s.key } : s)));
  expect(called(c)).toEqual(["sequences", "screening", "report"]);
});

it("runs only the report after an azeotrope", async () => {
  const c = client(async (name) => ({ ok: true, comparison: calculated(name === "sequences" ? ternary : halted), issues: [] }));
  await compare("p", c, {}, {}, {}, ALL);
  expect(called(c)).toEqual(["sequences", "screening", "report"]);
});

it("keeps what is known when the user stops, and still gives the reasons", async () => {
  const c = client(async (name) => { if (name === "screening") stop("p"); return { ok: true, comparison: calculated(ternary), issues: [] }; });
  await compare("p", c, {}, {}, {}, ALL);
  expect(called(c)).toEqual(["sequences", "screening", "report"]);
  expect(session()).toMatchObject({ state: "done", stopping: false, comparison: calculated(ternary) });
});

it("shows the issues of a request that the engine refuses, and the error of a crash", async () => {
  const issue = { severity: "error", code: "sequence_feed", message_key: "issues.sequence_feed", target: null, params: {} };
  await compare("p", client(async () => ({ ok: false, comparison: null, issues: [issue] })), {}, {}, {}, ALL);
  expect(session()).toMatchObject({ state: "done", issues: [issue], finished: [] });
  await compare("p", client(async () => { throw new Error("worker gone"); }), {}, {}, {}, ALL);
  expect(session()).toMatchObject({ state: "failed", error: "Error: worker gone", issues: [] });
});
