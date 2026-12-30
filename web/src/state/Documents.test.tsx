import { beforeEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Documents, BOOK_KEY, DocumentTabs, useDocuments } from "./Documents";
import { useFlowsheet } from "./FlowsheetProvider";
import { useRun } from "./RunProvider";
import { EngineProvider } from "@/engine/EngineProvider";
import type { EngineClient } from "@/engine/client";
import { fakeEngine } from "@/test/render";
import { emptyFlowsheet as blank, type Flowsheet } from "@/opd/types";
import i18n from "@/i18n";
import * as persistence from "./persistence";
import { recentCopy, recentDocuments } from "./recentDocuments";

// A process with content; blank ones close without a question and make way for others.
const emptyFlowsheet = (name: string): Flowsheet => ({
  ...blank(name), components: [{ id: "water", name: "water", cas: "7732-18-5" }], units: [{ id: "Feed", type: "feed" }],
});

function Fixture() {
  const { doc, dispatch, undo, readOnly } = useFlowsheet();
  const desk = useDocuments()!;
  const { run, start } = useRun();
  return <>
    <DocumentTabs />
    <output>{doc.name + "/" + run.state + "/" + readOnly}</output>
    <button onClick={() => dispatch({ type: "set_name", name: "Changed" })}>Rename</button>
    <button onClick={undo}>Undo change</button>
    <button onClick={() => void start()}>Start run</button>
    <button onClick={() => desk.open([emptyFlowsheet("Beta"), emptyFlowsheet("Gamma")])}>Batch</button>
  </>;
}
const mount = () => render(<EngineProvider create={() => ({
  ...fakeEngine(), simulate: async () => ({ result: { converged: true, engine: "test", engine_version: "test", issues: [],
    document: { results: { engine: "test", engine_version: "test", converged: true, units: {}, streams: {} } } }, ms: 1 }),
})}><Documents><Fixture /></Documents></EngineProvider>);

beforeEach(async () => {
  await i18n.changeLanguage("en");
  localStorage.clear();
  localStorage.setItem("opd.draft", JSON.stringify(emptyFlowsheet("Alpha")));
});
it("isolates undo and run results and restores all drafts after reload", async () => {
  const app = mount();
  await screen.findByText("Alpha/idle/false");
  fireEvent.click(screen.getByText("Rename"));
  fireEvent.click(screen.getByText("Start run"));
  await screen.findByText("Changed/done/false");
  fireEvent.click(screen.getByText("Batch"));
  fireEvent.click(screen.getByText("Undo change"));
  expect(screen.getByText("Gamma/idle/false")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "Changed" }));
  expect(screen.getByText("Changed/done/false")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Undo change"));
  await waitFor(() => expect(JSON.parse(localStorage.getItem(BOOK_KEY)!).docs.map((d: { name: string }) => d.name)).toEqual(["Alpha","Beta","Gamma"]));
  app.unmount();
  mount();
  expect(screen.getByText("Alpha/idle/false")).toBeInTheDocument();
  expect(screen.getAllByRole("tab")).toHaveLength(3);
});

it("accepts a background reply only in the tab that started it (V05)", async () => {
  let complete: (value: Awaited<ReturnType<EngineClient["simulate"]>>) => void = () => undefined;
  const simulate = vi.fn(() => new Promise<Awaited<ReturnType<EngineClient["simulate"]>>>((resolve) => { complete = resolve; }));
  render(<EngineProvider create={() => ({ ...fakeEngine(), simulate })}>
    <Documents><Fixture /></Documents>
  </EngineProvider>);
  await waitFor(() => expect(screen.getByText("Alpha/idle/false")).toBeInTheDocument());
  await waitFor(() => {
    if (!simulate.mock.calls.length) fireEvent.click(screen.getByText("Start run"));
    expect(simulate).toHaveBeenCalledTimes(1);
  });
  fireEvent.click(screen.getByText("Batch"));
  complete({ ms: 1, result: { converged: true, engine: "test", engine_version: "test", issues: [],
    document: { results: { engine: "test", engine_version: "test", converged: true, units: {}, streams: {} } } } });
  await waitFor(() => expect(screen.getByRole("tab", { name: "Alpha" })).toHaveAttribute("title", "Alpha · Current"));
  expect(screen.getByText("Gamma/idle/false")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "Alpha" }));
  expect(screen.getByText("Alpha/done/false")).toBeInTheDocument();
});
it("cancels a dirty close and discards changes only after confirmation", async () => {
  mount();
  fireEvent.click(screen.getByText("Batch"));
  fireEvent.click(screen.getByText("Rename"));
  fireEvent.click(screen.getAllByLabelText("Close Changed")[0]);
  fireEvent.click(await screen.findByRole("button", { name: "Cancel" }));
  expect(screen.getAllByRole("tab")).toHaveLength(3);
  expect(screen.getByText("Changed/idle/false")).toBeInTheDocument();
  fireEvent.click(screen.getAllByLabelText("Close Changed")[0]);
  fireEvent.click(await screen.findByRole("button", { name: "Discard changes" }));
  expect(screen.getByText("Beta/idle/false")).toBeInTheDocument();
  fireEvent.click(screen.getByLabelText("Reopen last closed process"));
  expect(screen.getByText("Gamma/idle/false")).toBeInTheDocument();
});

it("saves the current revision before closing and retains its local copy", async () => {
  const save = vi.spyOn(persistence, "downloadDocumentAs").mockImplementation(() => {});
  try {
    mount();
    fireEvent.click(screen.getByText("Rename"));
    fireEvent.click(screen.getAllByLabelText("Close Changed")[0]);
    fireEvent.click(await screen.findByRole("button", { name: i18n.t("file.save") }));
    expect(save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ name: "Changed" }));
    expect(screen.queryByRole("tab", { name: "Changed" })).not.toBeInTheDocument();
    await waitFor(() => {
      const recent = recentDocuments().find(item => item.name === "Changed");
      expect(recent?.date).toEqual(expect.any(Number));
      expect(recent && recentCopy(recent.id)?.name).toBe("Changed");
    });
  } finally { save.mockRestore(); }
});

it("keeps shared views read-only and out of browser storage", async () => {
  const { encodeShare } = await import("./share");
  location.hash = "#share=" + await encodeShare(emptyFlowsheet("View")) + "&mode=view";
  mount();
  expect(await screen.findByText("View/idle/true")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Rename"));
  expect(screen.getByText("View/idle/true")).toBeInTheDocument();
  fireEvent(window, new Event("pagehide"));
  expect(JSON.parse(localStorage.getItem(BOOK_KEY)!).docs.map((d: { name: string }) => d.name)).toEqual(["Alpha"]);
});

it("opens valid files beside the current draft and reports invalid files", async () => {
  mount();
  const file = (text: string) => ({ name: "sample.json", text: async () => text });
  const input = document.querySelector(".documents input[type=file]")!;
  fireEvent.change(input, { target: { files: [file("{"), file(JSON.stringify(emptyFlowsheet("Imported")))] } });
  expect(await screen.findByText("Imported/idle/false")).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("sample.json");
  expect(screen.getByRole("tab", { name: "Alpha" })).toBeInTheDocument();
});

it("puts an opened process in the place of a blank tab and closes a blank tab without asking", () => {
  localStorage.setItem("opd.draft", JSON.stringify(blank("Untitled")));
  mount();
  const confirm = vi.spyOn(window, "confirm");
  fireEvent.click(screen.getByText("Batch"));
  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["Beta", "Gamma"]);
  fireEvent.click(screen.getByLabelText("New process tab"));
  expect(screen.getAllByRole("tab")).toHaveLength(3);
  fireEvent.click(screen.getAllByLabelText(/^Close Untitled/)[0]);
  expect(screen.getAllByRole("tab")).toHaveLength(2);
  expect(confirm).not.toHaveBeenCalled();
  confirm.mockRestore();
});
