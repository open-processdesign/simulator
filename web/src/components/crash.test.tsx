import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import "@/i18n";
import { FlowsheetProvider, useFlowsheet } from "@/state/FlowsheetProvider";
import { BOOK_KEY } from "@/state/persistence";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { PageGuard, ViewGuard } from "./CrashScreen";

const doc: Flowsheet = { ...emptyFlowsheet("Lost column"), units: [{ id: "F-1", type: "feed", specs: {} } as never] };
let saved: string[];

beforeEach(() => {
  saved = [];
  vi.spyOn(console, "error").mockImplementation(() => {});
  URL.createObjectURL = () => "blob:x";
  URL.revokeObjectURL = () => {};
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { saved.push(this.download); });
  localStorage.clear();
});
afterEach(() => vi.restoreAllMocks());

function Breaks(): never { throw new Error("no specs"); }

/** Fails while the process has units. */
function View() {
  const { doc } = useFlowsheet();
  if (doc.units.length) throw new Error("no specs");
  return <p>drawn</p>;
}
function Rest({ name }: { name: string }) {
  const { dispatch } = useFlowsheet();
  return <>
    <button onClick={() => dispatch({ type: "remove_unit", id: "F-1" } as never)}>remove the unit</button>
    <ViewGuard name={name}>{name === "bad" ? <View /> : <p>other view</p>}</ViewGuard>
  </>;
}

test("a broken view leaves the menus, saves the flowsheet and goes away with the view", async () => {
  const { rerender } = render(<FlowsheetProvider initial={doc}><Rest name="bad" /></FlowsheetProvider>);
  expect(screen.getByRole("alert")).toHaveTextContent("no specs");
  expect(screen.getByRole("button", { name: "remove the unit" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Save the flowsheet" }));
  expect(saved).toEqual(["lost-column.opd.json"]);
  rerender(<FlowsheetProvider initial={doc}><Rest name="good" /></FlowsheetProvider>);
  expect(screen.getByText("other view")).toBeInTheDocument();
});

test("an edit that removes the cause brings the view back", async () => {
  render(<FlowsheetProvider initial={doc}><Rest name="bad" /></FlowsheetProvider>);
  await userEvent.click(screen.getByRole("button", { name: "remove the unit" }));
  expect(screen.getByText("drawn")).toBeInTheDocument();
});

test("a broken page offers the stored flowsheets, also those the app itself cannot read", async () => {
  localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [doc, { ...doc, name: "Second", version: "9" }, emptyFlowsheet("Blank"), null], index: 0 }));
  render(<PageGuard><Breaks /></PageGuard>);
  await userEvent.click(screen.getByRole("button", { name: "Save 2 flowsheets" }));
  expect(saved).toEqual(["lost-column.opd.json", "second.opd.json"]);
});

test("a flowsheet that breaks every start can be set aside without deleting it", async () => {
  localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [doc], index: 0 }));
  render(<PageGuard><Breaks /></PageGuard>);
  await userEvent.click(screen.getByRole("button", { name: "Start without the open flowsheets" }));
  expect(localStorage.getItem(BOOK_KEY)).toBeNull();
  expect(localStorage.getItem("opd.documents.aside")).toContain("Lost column");
});

test("a broken page without stored flowsheets still offers to reload", () => {
  render(<PageGuard><Breaks /></PageGuard>);
  expect(screen.getByRole("button", { name: "Reload the page" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Save/ })).toBeNull();
});
