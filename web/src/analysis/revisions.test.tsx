import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import flash from "../../../examples/flash-drum.opd.json";
import { EngineProvider, useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { Documents } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { AUTOMATIC, deleteRevision, keepRevision, revisions } from "@/state/revisions";
import { fakeEngine } from "@/test/render";
import { Revisions } from "./Revisions";

const doc = flash as unknown as Flowsheet;
const hotter = (k: number): Flowsheet => ({ ...doc, thermo: { ...doc.thermo, package: "SRK" }, description: `run ${k}` });

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

it("keeps the last automatic versions and every one of the user (T316)", () => {
  keepRevision(doc, "user", "first");
  for (let k = 0; k < AUTOMATIC + 5; k++) keepRevision(hotter(k), "run");
  keepRevision({ ...doc, name: "Another" }, "run");
  const mine = revisions().filter((r) => r.doc.name === doc.name);
  expect(mine).toHaveLength(AUTOMATIC + 1);
  expect(mine[0].doc.description).toBe(`run ${AUTOMATIC + 4}`);
  expect(mine[AUTOMATIC].note).toBe("first");
  keepRevision(hotter(AUTOMATIC + 4), "run");
  expect(revisions()).toHaveLength(AUTOMATIC + 2);
  deleteRevision(mine[AUTOMATIC].id);
  expect(revisions().some((r) => r.note === "first")).toBe(false);
});

it("gives up old automatic versions when the storage is full, never the user's", () => {
  keepRevision(doc, "user", "mine");
  keepRevision(hotter(1), "run");
  const set = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
    if ((JSON.parse(value) as unknown[]).length > 2) throw new DOMException("full", "QuotaExceededError");
    set.call(this, key, value);
  });
  expect(keepRevision(hotter(2), "run")).toBe(true);
  expect(revisions().map((r) => r.note ?? r.doc.description)).toEqual(["run 2", "mine"]);
  deleteRevision(revisions()[0].id);
  keepRevision(doc, "user", "second");
  expect(keepRevision(doc, "user", "third")).toBe(false);
  expect(revisions().map((r) => r.note)).toEqual(["second", "mine"]);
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
  return <>
    <output data-testid="model">{now.thermo.package}</output>
    <button onClick={() => dispatch({ type: "set_package", package: "SRK" } as never)}>Use SRK</button>
    <button disabled={status.state !== "ready"} onClick={() => void start()}>Run now</button>
    <Revisions />
  </>;
}

it("keeps a converged run, shows what changed since and restores it", async () => {
  localStorage.setItem("opd.draft", JSON.stringify(doc));
  render(<EngineProvider create={() => ({ ...fakeEngine(), simulate: async () => ({ result: { converged: true, engine: "t", engine_version: "t", issues: [],
    document: { results: { engine: "t", engine_version: "t", converged: true, units: {}, streams: {} } } }, ms: 1 }) })}>
    <Documents><Editor /></Documents></EngineProvider>);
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
