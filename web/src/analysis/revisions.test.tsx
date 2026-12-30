import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import flash from "../../../examples/flash-drum.opd.json";
import { EngineProvider, useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { DocumentTabs, Documents, useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { PER_DOCUMENT, REVISIONS_KEY, TOTAL_REVISIONS, deleteRevision, editRevision, keepRevision, keepRun, revisions, type RunSnapshot } from "@/state/revisions";
import { fakeEngine } from "@/test/render";
import { Revisions } from "./Revisions";

const doc = flash as unknown as Flowsheet;
const hotter = (k: number): Flowsheet => ({ ...doc, thermo: { ...doc.thermo, package: "SRK" }, description: `run ${k}` });
const run: RunSnapshot = { request: 1, session: "session", revision: 0, scope: "full", method: "PR", basis: "SI",
  startedAt: "2026-12-30T10:00:00Z", durationMs: 10, status: "succeeded", engineVersion: "test" };
const answer = { engine: "test", engine_version: "test", converged: true, units: {}, streams: {} };
const keep = (document: string, k: number, status = run.status, input = hotter(k), results: RunResults = answer) =>
  keepRun(document, input, new Date(Date.parse(run.startedAt) + k).toISOString(), { ...run, status, request: k }, results);

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

it("evicts the oldest unpinned entry per document and enforces a shared count limit", () => {
  keep("first", 0);
  editRevision(revisions()[0].id, { pinned: true, note: "first" });
  for (let k = 1; k <= PER_DOCUMENT + 4; k++) keep("first", k);
  expect(revisions()).toHaveLength(PER_DOCUMENT);
  expect(revisions().at(-1)?.note).toBe("first");
  expect(revisions().at(-2)?.run?.request).toBe(6);
  for (let k = 100; k < 100 + TOTAL_REVISIONS; k++) keep(String(k), k);
  expect(revisions()).toHaveLength(TOTAL_REVISIONS);
  expect(revisions().at(-1)?.note).toBe("first");
});

it("gives up old automatic versions when the storage is full, never the user's", () => {
  keepRevision(doc, "user", "mine", "first");
  keep("first", 1);
  const set = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
    if ((JSON.parse(value) as unknown[]).length > 2) throw new DOMException("full", "QuotaExceededError");
    set.call(this, key, value);
  });
  expect(keep("first", 2)).toBe(true);
  expect(revisions().map((r) => r.note ?? r.doc.description).sort()).toEqual(["mine", "run 2"]);
  deleteRevision(revisions().find(r => r.run)!.id);
  keepRevision(doc, "user", "second", "first");
  expect(keepRevision(doc, "user", "third", "first")).toBe(false);
  expect(revisions().map(r => r.note).sort()).toEqual(["mine", "second"]);
});

it("rejects oversized entries atomically and omits results from unsuccessful attempts", () => {
  expect(keep("first", 1, "failed")).toBe(true);
  expect(keep("first", 2, "cancelled")).toBe(true);
  const original = localStorage.getItem(REVISIONS_KEY);
  expect(keep("second", 3, "succeeded", { ...doc, description: "x".repeat(600_000) })).toBe(false);
  expect(localStorage.getItem(REVISIONS_KEY)).toBe(original);
  expect(revisions().map(r => [r.run?.status, r.results])).toEqual([["cancelled", undefined], ["failed", undefined]]);
});

it("reads an existing input-only revision without assigning a same-name tab", () => {
  localStorage.setItem(REVISIONS_KEY, JSON.stringify([{ id: "old", time: run.startedAt, reason: "run", doc }]));
  keep("a", 1);
  expect(revisions().find(r => r.id === "old")).toMatchObject({ reason: "run", doc: { name: doc.name } });
  expect(revisions().find(r => r.id === "old")?.document).toBeUndefined();
});

it("ignores damaged storage", () => {
  localStorage.setItem("opd.revisions.v1", '[{"id":"x"}, 3, null]');
  expect(revisions()).toEqual([]);
  localStorage.setItem("opd.revisions.v1", "{");
  expect(revisions()).toEqual([]);
});

function Editor() {
  const { doc: now, dispatch } = useFlowsheet();
  const { start } = useRun();
  const { status } = useEngine();
  const desk = useDocuments()!;
  return <>
    <output data-testid="model">{now.thermo.package}</output>
    <button onClick={() => dispatch({ type: "set_package", package: "SRK" } as never)}>Use SRK</button>
    <button disabled={status.state !== "ready"} onClick={() => void start()}>Run now</button>
    <button onClick={() => desk.open([doc])}>Open twin</button>
    <button onClick={() => desk.activate(desk.book.sheets.find(s => s.id !== desk.book.active)!.id)}>Switch</button>
    <Revisions />
  </>;
}

function Workspace() {
  return <EngineProvider create={() => ({ ...fakeEngine(), simulate: async () => ({ result: {
    converged: true, engine: "t", engine_version: "t", issues: [], document: { results: answer },
  }, ms: 1 }) })}><Documents><DocumentTabs /><Editor /></Documents></EngineProvider>;
}

it("reports a refused history write while the solve and document save still complete", async () => {
  localStorage.setItem("opd.draft", JSON.stringify(doc));
  const set = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
    if (key === REVISIONS_KEY) throw new DOMException("full", "QuotaExceededError");
    set.call(this, key, value);
  });
  render(<Workspace />);
  await waitFor(() => expect(screen.getByText("Run now")).toBeEnabled());
  fireEvent.click(screen.getByText("Run now"));
  expect(await screen.findByRole("alert")).toHaveTextContent("The history change was not saved.");
  expect(screen.getByRole("tab", { name: doc.name }).querySelector("svg")).toHaveClass("text-ok");
  window.dispatchEvent(new Event("pagehide"));
  expect(JSON.parse(localStorage.getItem("opd.documents.v1")!).docs[0].name).toBe(doc.name);
  expect(revisions()).toHaveLength(0);
});

it("isolates same-name runs across tab switches and a reload", async () => {
  localStorage.setItem("opd.draft", JSON.stringify(doc));
  const { unmount } = render(<Workspace />);
  await waitFor(() => expect(screen.getByText("Run now")).toBeEnabled());
  fireEvent.click(screen.getByText("Run now"));
  await screen.findByText("Converged run");
  fireEvent.click(screen.getByText("Open twin"));
  expect(screen.queryByText("Converged run")).not.toBeInTheDocument();
  fireEvent.click(screen.getByText("Run now"));
  await screen.findByText("Converged run");
  expect(new Set(revisions().map(r => r.document)).size).toBe(2);
  fireEvent.click(screen.getByText("Switch"));
  expect(screen.getAllByText("Converged run")).toHaveLength(1);
  window.dispatchEvent(new Event("pagehide"));
  unmount();
  render(<Workspace />);
  expect(screen.getAllByText("Converged run")).toHaveLength(1);
  fireEvent.click(screen.getByText("Switch"));
  expect(screen.getAllByText("Converged run")).toHaveLength(1);
});

it("keeps a converged run, shows what changed since and restores it", async () => {
  localStorage.setItem("opd.draft", JSON.stringify(doc));
  render(<Workspace />);
  expect(screen.getByText("No versions of this process yet.")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByText("Run now")).toBeEnabled());
  fireEvent.click(screen.getByText("Run now"));
  expect(await screen.findByText("Converged run")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Use SRK"));
  await waitFor(() => expect(screen.getByTestId("model")).toHaveTextContent("SRK"));
  fireEvent.click(screen.getByRole("button", { name: "Differences" }));
  const table = await screen.findByRole("region", { name: "Differences from this version" });
  expect(within(table).getByRole("row", { name: /Property method/ })).toHaveTextContent("Peng–RobinsonSoave–Redlich–Kwong");
  fireEvent.click(screen.getByRole("button", { name: "Restore" }));
  expect(screen.getByTestId("model")).toHaveTextContent(doc.thermo.package);
  expect(screen.getByText("Before a restore")).toBeInTheDocument();
  expect(revisions()[0].doc.thermo.package).toBe("SRK");
});
