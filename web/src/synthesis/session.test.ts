import { beforeEach, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import type { EngineClient } from "@/engine/client";
import type { SequenceReport } from "@/report/sequences";
import type { Comparison } from "./comparison";
import { clearSessions, compare, improve, stop, useSession } from "./session";
import halted from "./fixtures/halted.json";
import costlier from "./fixtures/costlier.json";

const calculated = (data: unknown) => { const { comparison, report } = structuredClone(data as { comparison: Comparison; report: SequenceReport }); return { comparison: { ...comparison, origin: "calculated" as const }, report }; };
const COSTS = { operating_hours: 8000, capital_charge: 0.2, relative_uncertainty: 0.3 };
const ALL = ["distillation_sequences", "screen_sequences", "evaluate_sequences", "evaluate_sequences", "cost_sequences"]; // the rigorous step once per sequence
const client = (calculate: (name: string, ...rest: unknown[]) => Promise<unknown>) => ({ calculate: vi.fn(calculate) }) as unknown as EngineClient & { calculate: ReturnType<typeof vi.fn> };
const steps = (c: { calculate: ReturnType<typeof vi.fn> }) => c.calculate.mock.calls.map(([name]) => name).filter((name) => name !== "sequence_report");
const session = () => renderHook(() => useSession("p")).result.current;
const good = async () => ({ ok: true, ...calculated(costlier), issues: [] });

beforeEach(() => {
  clearSessions();
  URL.createObjectURL = vi.fn(() => "blob:signal");
  URL.revokeObjectURL = vi.fn();
});

it("hands the comparison from step to step and asks for the reasons after each", async () => {
  const c = client(good), { comparison } = calculated(costlier);
  await compare("p", c, { doc: 1 }, { request: 1 }, COSTS);
  expect(c.calculate.mock.calls.map(([name]) => name)).toEqual(ALL.flatMap((name) => [name, "sequence_report"]));
  expect(c.calculate.mock.calls[0].slice(1)).toEqual([{ doc: 1 }, { request: 1 }]);
  expect(c.calculate.mock.calls[1].slice(1)).toEqual([null, comparison]);
  expect(c.calculate.mock.calls[2].slice(1)).toEqual([null, comparison]);
  expect([4, 6].map((k) => c.calculate.mock.calls[k][2])).toEqual(comparison.candidates.map(({ id }) => ({ candidate: id })));
  expect(c.calculate.mock.calls[8].slice(1)).toEqual([comparison, { ...COSTS, budget: 0 }]);
  expect(session()).toMatchObject({ state: "done", finished: ["sequences", "screening", "rigorous", "cost"], report: costlier.report });
});

it("calculates nothing more after an azeotrope", async () => {
  let latest: unknown = costlier;
  const c = client(async (name) => { if (name === "screen_sequences") latest = halted; return { ok: true, ...calculated(latest), issues: [] }; });
  await compare("p", c, {}, {}, COSTS);
  expect(steps(c)).toEqual(ALL.slice(0, 2));
  expect(session()).toMatchObject({ state: "done", report: halted.report });
});

it("keeps what is known when the user stops", async () => {
  const c = client(async (name) => { if (name === "screen_sequences") stop("p"); return good(); });
  await compare("p", c, {}, {}, COSTS);
  expect(steps(c)).toEqual(ALL.slice(0, 2));
  expect(session()).toMatchObject({ state: "done", stopping: false, finished: ["sequences", "screening"] });
});

it("shows each rigorous solution as it comes, and can be stopped between them", async () => {
  const c = client(async (name) => {
    if (name === "evaluate_sequences") { expect(session()).toMatchObject({ step: "rigorous", progress: { done: 0, budget: 2 } }); stop("p"); }
    return good();
  });
  await compare("p", c, {}, {}, COSTS);
  expect(steps(c)).toEqual(ALL.slice(0, 3));
  expect(session()).toMatchObject({ state: "done", finished: ["sequences", "screening"], progress: undefined, report: costlier.report });
});

it("asks once for the mixtures that have no rigorous solution", async () => {
  const data = calculated(costlier);
  data.comparison.candidates.forEach((x) => { x.validation = "not_validated"; });
  const c = client(async () => ({ ok: true, ...data, issues: [] }));
  await compare("p", c, {}, {}, COSTS);
  expect(steps(c)).toEqual(["distillation_sequences", "screen_sequences", "evaluate_sequences", "cost_sequences"]);
});

it("searches on from the best designs, says how far it is, and can be stopped", async () => {
  await compare("p", client(good), {}, {}, COSTS);
  const c = client(async (name, ...rest) => {
    if (name === "cost_sequences") {
      (rest[2] as (p: { step: number }) => void)({ step: 2 });
      expect(session()).toMatchObject({ state: "running", step: "search", progress: { done: 3, budget: 8 } });
      expect(URL.revokeObjectURL).not.toHaveBeenCalled();
      stop("p"); // reaches the worker through the address
      expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:signal");
    }
    return good();
  });
  await improve("p", c, 8);
  const [name, comparison, request, , signal] = c.calculate.mock.calls[0];
  expect([name, comparison, request, signal]).toEqual(["cost_sequences", calculated(costlier).comparison, { ...COSTS, budget: 8 }, "blob:signal"]);
  expect(session()).toMatchObject({ state: "done", stopping: false, progress: undefined, finished: ["sequences", "screening", "rigorous", "cost"] });
});

it("keeps the earlier results if a search fails", async () => {
  await compare("p", client(good), {}, {}, COSTS);
  await improve("p", client(async () => { throw new Error("worker gone"); }), 8);
  expect(session()).toMatchObject({ state: "failed", error: "Error: worker gone", report: costlier.report });
});

it("shows the issues of a request that the engine refuses, and the error of a crash", async () => {
  const issue = { severity: "error", code: "sequence_feed", message_key: "issues.sequence_feed", target: null, params: {} };
  await compare("p", client(async () => ({ ok: false, comparison: null, issues: [issue] })), {}, {}, COSTS);
  expect(session()).toMatchObject({ state: "done", issues: [issue], finished: [] });
  await compare("p", client(async () => { throw new Error("worker gone"); }), {}, {}, COSTS);
  expect(session()).toMatchObject({ state: "failed", error: "Error: worker gone", issues: [] });
});
