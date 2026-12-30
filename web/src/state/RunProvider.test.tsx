import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EngineProvider, useEngine } from "@/engine/EngineProvider";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine } from "@/test/render";
import { FlowsheetProvider, useFlowsheet } from "./FlowsheetProvider";
import { revisions } from "./revisions";
import { RunProvider, useRun } from "./RunProvider";

const doc: Flowsheet = { ...emptyFlowsheet("A"), components: [{ id: "water", name: "Water" }],
  units: [{ id: "H", type: "heater" }, { id: "Q", type: "heater" }] };
type Reply = Awaited<ReturnType<EngineClient["simulate"]>>;
const solved: Reply = { ms: 1, result: { converged: true, engine: "test", engine_version: "test", issues: [],
  document: { results: { engine: "test", engine_version: "test", converged: true, streams: {}, units: {} } } } };

afterEach(() => vi.unstubAllGlobals());

async function setup(cooperative = false, historyId?: string) {
  vi.stubGlobal("crossOriginIsolated", cooperative);
  const answers: ((reply: Reply) => void)[] = [];
  const simulate = vi.fn<EngineClient["simulate"]>(() => new Promise<Reply>((resolve) => answers.push(resolve)));
  const terminate = vi.fn();
  const create = vi.fn(() => ({ ...fakeEngine(), simulate, terminate }));
  const wrapper = ({ children }: { children: ReactNode }) => <EngineProvider create={create}>
    <FlowsheetProvider initial={doc}><RunProvider historyId={historyId}>{children}</RunProvider></FlowsheetProvider>
  </EngineProvider>;
  const { result } = renderHook(() => ({ ...useRun(), ...useFlowsheet(), engine: useEngine().status }), { wrapper });
  await waitFor(() => expect(result.current.engine.state).toBe("ready"));
  const start = () => { act(() => { void result.current.start(); }); };
  const reply = async (index: number, value = solved) => { await act(async () => answers[index](value)); };
  return { result, start, reply, simulate, terminate, create };
}

it("sends one solve for two clicks and retains the dated success after a failure", async () => {
  const { result, start, reply, simulate } = await setup();
  act(() => { void result.current.start(); void result.current.start(); });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  await reply(0);
  expect(result.current.runStatus).toBe("solved");
  const last = result.current.lastSuccess;
  expect(last?.identity).toMatchObject({ id: 1, document: expect.any(String), revision: 0, scope: "full",
    method: "PR", basis: "SI", state: "succeeded", startedAt: expect.any(String), finishedAt: expect.any(String) });
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(2));
  await reply(1, { ...solved, result: { ...solved.result, converged: false, document: {} } });
  expect(result.current.runStatus).toBe("failed");
  expect(result.current.stale).toBe(true);
  expect(result.current.lastSuccess).toBe(last);
});

it("discards a late reply after an edit even if undo restores the exact inputs", async () => {
  const { result, start, reply, simulate } = await setup();
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  act(() => result.current.dispatch({ type: "set_package", package: "SRK" }));
  act(() => result.current.undo());
  await reply(0);
  expect(result.current.runStatus).toBe("cancelled");
  expect(result.current.lastSuccess).toBeNull();
});

it("never publishes a reply into a replacement document with identical physical inputs", async () => {
  const { result, start, reply, simulate } = await setup();
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  const old = result.current.identity;
  act(() => result.current.dispatch({ type: "replace", doc: { ...doc, name: "B" } }));
  await waitFor(() => expect(result.current.engine.state).toBe("ready"));
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(2));
  expect(result.current.identity?.document).not.toBe(old?.document);
  await reply(0);
  expect(result.current.runStatus).toBe("running");
  expect(result.current.lastSuccess).toBeNull();
  await reply(1);
  expect(result.current.lastSuccess?.doc.name).toBe("B");
});

it("allows a restart after cancel and discards the late answer from the old request", async () => {
  const { result, start, reply, simulate, terminate, create } = await setup();
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  act(() => { result.current.cancel(); result.current.cancel(); });
  expect(result.current.runStatus).toBe("cancelled");
  expect(terminate).toHaveBeenCalledTimes(1);
  expect(create).toHaveBeenCalledTimes(2);
  await waitFor(() => expect(result.current.engine.state).toBe("ready"));
  act(() => { void result.current.restart(); });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(2));
  await reply(1);
  await reply(0);
  expect(result.current.lastSuccess?.identity.id).toBe(2);
  expect(result.current.runStatus).toBe("solved");
});

it("accepts a reply after a display-only edit", async () => {
  const { result, start, reply, simulate } = await setup();
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  act(() => result.current.dispatch({ type: "set_label", id: "H", label: "Hot side" }));
  await reply(0);
  expect(result.current.runStatus).toBe("solved");
});

const selection = { unit_ids: ["H"], direction: "downstream" } as const;
const plan = { units: ["H"], inlets: [], outlets: [], streams: [], recycles: [] };
const previewReply: Reply = { ...solved, result: { ...solved.result, converged: false, document: {}, plan } };
const scopeReply: Reply = { ...solved, result: { ...solved.result, executed: ["H"], plan } };

async function previewScope(run: Awaited<ReturnType<typeof setup>>, index: number) {
  const inspecting = run.result.current.inspectScope({ ...selection, unit_ids: [...selection.unit_ids] });
  await waitFor(() => expect(run.simulate).toHaveBeenCalledTimes(index + 1));
  expect(run.simulate.mock.calls[index][1]).toMatchObject({ unit_ids: ["H"], direction: "downstream", preview: true });
  await run.reply(index, previewReply);
  return (await inspecting)!;
}

it("drops a late directional answer and retains the full solve as history", async () => {
  const pair = await setup();
  const { result, start, reply, simulate } = pair;
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  await reply(0);
  const base = result.current.lastSuccess;
  const preview = await previewScope(pair, 1);
  act(() => { void result.current.startScope(preview); });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(3));
  expect(simulate.mock.calls[2]).toEqual([doc, expect.objectContaining({ unit_ids: ["H"], prior: expect.any(Object) })]);
  act(() => result.current.dispatch({ type: "set_package", package: "SRK" }));
  await reply(2, scopeReply);
  expect(result.current.lastSuccess).toBe(base);
  expect(result.current.snapshot.full).toBeNull();
  expect(result.current.runStatus).toBe("cancelled");
});

it("publishes a scoped snapshot without a full baseline", async () => {
  const pair = await setup();
  const { result, reply, simulate } = pair;
  const preview = await previewScope(pair, 0);
  act(() => { void result.current.startScope(preview); });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(2));
  await reply(1, scopeReply);
  expect(result.current.identity?.scope).toMatchObject({ units: ["H"] });
  expect(result.current.runStatus).toBe("partial");
  expect(result.current.snapshot.full).toBeNull();
});

it("records terminal attempts once and keeps the raw scoped response without the full overlay", async () => {
  localStorage.clear();
  const pair = await setup(false, "history");
  const { result, start, reply, simulate } = pair;
  const units = { H: { duty: { value: 4, unit: "W" } }, Q: { duty: { value: 7, unit: "W" } } };
  const full = { ...solved, result: { ...solved.result, document: { results: {
    engine: "test", engine_version: "test", converged: true, streams: {}, units,
  } } } };
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  await reply(0, full);
  const preview = await previewScope(pair, 1);
  act(() => { void result.current.startScope(preview); });
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(3));
  await reply(2, scopeReply);
  expect(result.current.lastSuccess?.results.units).toEqual({ Q: units.Q });
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(4));
  act(() => result.current.cancel());
  await reply(3, full);
  await waitFor(() => expect(result.current.engine.state).toBe("ready"));
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(5));
  await reply(4, { ...solved, result: { ...solved.result, converged: false, document: {} } });
  await waitFor(() => expect(revisions()).toHaveLength(4));
  const byRequest = [...revisions()].sort((a, b) => a.run!.request - b.run!.request);
  expect(byRequest.map(r => r.run?.status)).toEqual(["succeeded", "succeeded", "cancelled", "failed"]);
  expect(byRequest.map(r => r.results?.units)).toEqual([units, {}, undefined, undefined]);
  expect(byRequest[1].run).toMatchObject({ scope: plan, engineVersion: "test", revision: 0 });
});

it("declines a preview after an edit before executing", async () => {
  const pair = await setup();
  const preview = await previewScope(pair, 0);
  act(() => pair.result.current.dispatch({ type: "set_package", package: "SRK" }));
  await expect(pair.result.current.startScope(preview)).resolves.toBe("discarded");
  expect(pair.simulate).toHaveBeenCalledTimes(1);
});

it("stops a scope once, waits for acknowledgement, and restarts from current inputs", async () => {
  const revoke = vi.fn();
  vi.stubGlobal("URL", Object.assign(class extends URL {}, { createObjectURL: () => "blob:stop", revokeObjectURL: revoke }));
  const pair = await setup(true);
  const { result, reply, simulate, terminate } = pair;
  const preview = await previewScope(pair, 0);
  act(() => { void result.current.startScope(preview); });
  expect(simulate.mock.calls[1][2]).toBe("blob:stop");
  act(() => { result.current.cancel(); result.current.cancel(); });
  expect(revoke).toHaveBeenCalledTimes(1);
  expect(result.current.run).toEqual({ state: "running", stopping: true });
  await expect(result.current.start()).resolves.toBe("discarded");
  await reply(1, { ...scopeReply, result: { ...scopeReply.result, cancelled: true, converged: false } });
  expect(result.current.runStatus).toBe("cancelled");
  expect(terminate).not.toHaveBeenCalled();
  act(() => result.current.dispatch({ type: "set_package", package: "SRK" }));
  act(() => { void result.current.restart(); });
  expect(simulate.mock.calls[2][0]).toMatchObject({ thermo: { package: "SRK" } });
  expect(simulate.mock.calls[2][1]).toMatchObject({ ...selection, preview: true });
  await reply(2, previewReply);
  expect(simulate.mock.calls[3][1]).toMatchObject(selection);
  await reply(3, scopeReply);
  expect(result.current.lastSuccess?.identity).toMatchObject({ id: 2, method: "SRK" });
});

it("clears the full result and scoped overlay while retaining all physical inputs", async () => {
  const pair = await setup();
  const { result, start, reply, simulate } = pair;
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  await reply(0);
  const preview = await previewScope(pair, 1);
  act(() => { void result.current.startScope(preview); });
  await reply(2, scopeReply);
  expect(result.current.snapshot.display).not.toBeNull();
  const inputs = result.current.doc;
  act(() => result.current.clearResults());
  expect(result.current.runStatus).toBe("idle");
  expect(result.current.lastSuccess).toBeNull();
  expect(result.current.snapshot).toMatchObject({ full: null, objects: null, display: null });
  expect(result.current.doc).toBe(inputs);
});
