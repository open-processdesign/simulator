import { jsx as _jsx } from "react/jsx-runtime";
import { beforeEach, describe, expect, it } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "@/App";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { flowsheetReducer } from "@/state/flowsheet";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { renderWithApp } from "@/test/render";
const doc = {
    ...emptyFlowsheet("Menu case"),
    components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
    units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash", label: "Drum" }, { id: "M-1", type: "mixer" }],
    streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" }, state: { temperature: { value: 350, unit: "K" } } }],
};
describe("adding a unit next to another or into a stream (T169)", () => {
    it("connects the new unit to a free outlet", () => {
        const next = flowsheetReducer(doc, { type: "add_unit", unitType: "pump", x: 0, y: 0, after: { unit: "F-1", port: "liquid" } });
        const added = next.units.at(-1);
        expect(added.type).toBe("pump");
        expect(next.streams.at(-1)).toMatchObject({ from: { unit: "F-1", port: "liquid" }, to: { unit: added.id } });
    });
    it("keeps the feed conditions on the first half of a cut stream", () => {
        const next = flowsheetReducer(doc, { type: "add_unit", unitType: "heater", x: 0, y: 0, into: "S1" });
        const added = next.units.at(-1);
        expect(next.streams).toHaveLength(2);
        expect(next.streams[0]).toEqual({ ...doc.streams[0], to: { unit: added.id, port: "in" } });
        expect(next.streams[1]).toMatchObject({ from: { unit: added.id, port: "out" }, to: { unit: "F-1", port: "in" } });
    });
    it("does not cut a stream for a unit without an outlet", () => {
        const next = flowsheetReducer(doc, { type: "add_unit", unitType: "product", x: 0, y: 0, into: "S1" });
        expect(next.streams).toEqual(doc.streams);
    });
});
describe("right-click menu and settings window (T169)", () => {
    beforeEach(async () => {
        setWorkspace(DEFAULT_WORKSPACE);
        window.location.hash = "";
        await i18n.changeLanguage("en");
    });
    const node = async (id) => {
        await waitFor(() => expect(document.querySelector(`.react-flow__node[data-id="${id}"]`)).not.toBeNull());
        return document.querySelector(`.react-flow__node[data-id="${id}"]`);
    };
    it("deletes a unit from its menu, and undo brings it back", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}), doc);
        fireEvent.contextMenu(await node("M-1"), { clientX: 50, clientY: 50 });
        const menu = screen.getByRole("menu", { name: "M-1 · Mixer" });
        await user.click(within(menu).getByRole("menuitem", { name: /^Delete/ }));
        expect(screen.queryByRole("menu")).toBeNull();
        await waitFor(() => expect(document.querySelector('.react-flow__node[data-id="M-1"]')).toBeNull());
        fireEvent.keyDown(document.body, { key: "z", ctrlKey: true });
        await node("M-1");
    });
    it("adds a connected unit from the menu", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}), doc);
        fireEvent.contextMenu(await node("F-1"), { clientX: 50, clientY: 50 });
        await user.click(screen.getByRole("menuitem", { name: /^Add unit at: liquid/i }));
        const menu = screen.getByRole("menu");
        expect(within(menu).queryByRole("button", { name: /^Feed$/ })).toBeNull(); // a feed has no inlet
        await user.click(within(menu).getByRole("button", { name: /^Pump$/ }));
        await waitFor(() => expect(document.querySelectorAll(".react-flow__node")).toHaveLength(4));
    });
    it("opens the special settings with a double click and closes with Escape", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}), doc);
        fireEvent.doubleClick(await node("F-1"));
        const window_ = screen.getByRole("dialog", { name: "Settings of F-1" });
        expect(within(window_).getByRole("tab", { name: "Special settings" })).toHaveAttribute("aria-selected", "true");
        await user.click(within(window_).getByRole("tab", { name: "Inputs" }));
        expect(within(window_).getByDisplayValue("Drum")).toBeInTheDocument();
        expect(screen.getByText("The settings are open in the window.")).toBeInTheDocument();
        await user.keyboard("{Escape}");
        expect(screen.queryByRole("dialog", { name: "Settings of F-1" })).toBeNull();
    });
    it("opens on the inputs when the unit has nothing special", async () => {
        renderWithApp(_jsx(App, {}), doc);
        fireEvent.doubleClick(await node("M-1"));
        const window_ = screen.getByRole("dialog", { name: "Settings of M-1" });
        expect(within(window_).queryByRole("tab", { name: "Special settings" })).toBeNull();
        expect(within(window_).getByRole("tab", { name: "Inputs" })).toHaveAttribute("aria-selected", "true");
    });
});
