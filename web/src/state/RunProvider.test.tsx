import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EngineProvider, useEngine } from "@/engine/EngineProvider";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine } from "@/test/render";
import { FlowsheetProvider, useFlowsheet } from "./FlowsheetProvider";
import { RunProvider, useRun } from "./RunProvider";

const doc: Flowsheet = { ...emptyFlowsheet("A"), components: [{ id: "water", name: "Water" }],
  units: [{ id: "H", type: "heater" }] };
type Reply = Awaited<ReturnType<EngineClient["simulate"]>>;
const solved: Reply = { ms: 1, result: { converged: true, engine: "test", engine_version: "test", issues: [],
  document: { results: { engine: "test", engine_version: "test", converged: true, streams: {}, units: {} } } } };

async function setup() {
  const answers: ((reply: Reply) => void)[] = [];
  const simulate = vi.fn<EngineClient["simulate"]>(() => new Promise<Reply>((resolve) => answers.push(resolve)));
  const create = () => ({ ...fakeEngine(), simulate });
  const wrapper = ({ children }: { children: ReactNode }) => <EngineProvider create={create}>
    <FlowsheetProvider initial={doc}><RunProvider>{children}</RunProvider></FlowsheetProvider>
  </EngineProvider>;
  const { result } = renderHook(() => ({ ...useRun(), ...useFlowsheet(), engine: useEngine().status }), { wrapper });
  await waitFor(() => expect(result.current.engine.state).toBe("ready"));
  const start = () => { act(() => { void result.current.start(); }); };
  const reply = async (index: number, value = solved) => { await act(async () => answers[index](value)); };
  return { result, start, reply, simulate };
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
  const { result, start, reply, simulate } = await setup();
  start();
  await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
  act(() => result.current.cancel());
  expect(result.current.runStatus).toBe("cancelled");
  start();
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

it("declines a preview after an edit before executing", async () => {
  const pair = await setup();
  const preview = await previewScope(pair, 0);
  act(() => pair.result.current.dispatch({ type: "set_package", package: "SRK" }));
  await expect(pair.result.current.startScope(preview)).resolves.toBe("discarded");
  expect(pair.simulate).toHaveBeenCalledTimes(1);
});
