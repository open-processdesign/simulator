import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { beforeEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Documents, BOOK_KEY, DocumentTabs, useDocuments } from "./Documents";
import { useFlowsheet } from "./FlowsheetProvider";
import { useRun } from "./RunProvider";
import { EngineProvider } from "@/engine/EngineProvider";
import { fakeEngine } from "@/test/render";
import { emptyFlowsheet as blank } from "@/opd/types";
import i18n from "@/i18n";
// A process with content; blank ones close without a question and make way for others.
const emptyFlowsheet = (name) => ({ ...blank(name), components: [{ id: "water", name: "water", cas: "7732-18-5" }] });
function Fixture() {
    const { doc, dispatch, undo, readOnly } = useFlowsheet();
    const desk = useDocuments();
    const { run, start } = useRun();
    return _jsxs(_Fragment, { children: [_jsx(DocumentTabs, {}), _jsx("output", { children: doc.name + "/" + run.state + "/" + readOnly }), _jsx("button", { onClick: () => dispatch({ type: "set_name", name: "Changed" }), children: "Rename" }), _jsx("button", { onClick: undo, children: "Undo change" }), _jsx("button", { onClick: () => void start(), children: "Start run" }), _jsx("button", { onClick: () => desk.open([emptyFlowsheet("Beta"), emptyFlowsheet("Gamma")]), children: "Batch" })] });
}
const mount = () => render(_jsx(EngineProvider, { create: () => ({
        ...fakeEngine(), simulate: async () => ({ result: { converged: true, engine: "test", engine_version: "test", issues: [], document: {} }, ms: 1 }),
    }), children: _jsx(Documents, { children: _jsx(Fixture, {}) }) }));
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
    await waitFor(() => expect(JSON.parse(localStorage.getItem(BOOK_KEY)).docs.map((d) => d.name)).toEqual(["Alpha", "Beta", "Gamma"]));
    app.unmount();
    mount();
    expect(screen.getByText("Alpha/idle/false")).toBeInTheDocument();
    expect(screen.getAllByRole("tab")).toHaveLength(3);
});
it("respects close cancellation and restores the last closed draft", () => {
    mount();
    fireEvent.click(screen.getByText("Batch"));
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    const close = screen.getByLabelText("Close Gamma");
    fireEvent.click(close);
    expect(screen.getAllByRole("tab")).toHaveLength(3);
    fireEvent.click(close);
    expect(screen.getByText("Beta/idle/false")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Reopen last closed process"));
    expect(screen.getByText("Gamma/idle/false")).toBeInTheDocument();
    confirm.mockRestore();
});
it("keeps shared views read-only and out of browser storage", async () => {
    const { encodeShare } = await import("./share");
    location.hash = "#share=" + await encodeShare(emptyFlowsheet("View")) + "&mode=view";
    mount();
    expect(await screen.findByText("View/idle/true")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Rename"));
    expect(screen.getByText("View/idle/true")).toBeInTheDocument();
    fireEvent(window, new Event("pagehide"));
    expect(JSON.parse(localStorage.getItem(BOOK_KEY)).docs.map((d) => d.name)).toEqual(["Alpha"]);
});
it("opens valid files beside the current draft and reports invalid files", async () => {
    mount();
    const file = (text) => ({ name: "sample.json", text: async () => text });
    const input = document.querySelector(".documents input[type=file]");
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
    fireEvent.click(screen.getByLabelText(/^Close Untitled/));
    expect(screen.getAllByRole("tab")).toHaveLength(2);
    expect(confirm).not.toHaveBeenCalled();
    confirm.mockRestore();
});
