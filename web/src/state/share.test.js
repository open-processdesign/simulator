import { jsx as _jsx } from "react/jsx-runtime";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { App } from "@/App";
import { emptyFlowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { decodeShare, encodeShare, readShareHash, shareUrl } from "./share";
const doc = {
    ...emptyFlowsheet("Benzene–toluene flash"),
    components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "toluene", name: "toluene", cas: "108-88-3" }],
    units: [{ id: "F-1", type: "flash", label: "Drum ğüşıöç" }],
    layout: { "F-1": { x: 10, y: 20 } },
};
describe("share link encoding", () => {
    it("round-trips a document without its results, URL-safe", async () => {
        const payload = await encodeShare({ ...doc, results: { converged: true } });
        expect(payload).toMatch(/^1\.[A-Za-z0-9_-]+$/);
        expect(await decodeShare(payload)).toEqual(doc);
    });
    it("rejects damaged payloads and unknown versions", async () => {
        const payload = await encodeShare(doc);
        expect(await decodeShare(payload.slice(0, 20))).toBeNull();
        expect(await decodeShare(`2.${payload.slice(2)}`)).toBeNull();
        expect(await decodeShare("1.!!!")).toBeNull();
    });
    it("reads the payload and mode from the fragment", async () => {
        const url = await shareUrl(doc, "copy", "https://example.org/sim/#/results");
        expect(url.startsWith("https://example.org/sim/#share=1.")).toBe(true);
        const hash = url.slice(url.indexOf("#"));
        expect(readShareHash(hash)?.mode).toBe("copy");
        expect(readShareHash("#share=1.abc")?.mode).toBe("view");
        expect(readShareHash("#/flowsheet")).toBeNull();
    });
});
describe("opening a share link", () => {
    beforeEach(async () => {
        await i18n.changeLanguage("en");
        window.localStorage.clear();
    });
    it("opens read-only without touching the draft, then makes an editable copy", async () => {
        const user = userEvent.setup();
        const mine = { ...emptyFlowsheet("My homework"), components: [{ id: "water", name: "water", cas: "7732-18-5" }] };
        window.localStorage.setItem("opd.draft", JSON.stringify(mine));
        window.location.hash = `#share=${await encodeShare(doc)}&mode=view`;
        renderWithApp(_jsx(App, {}), undefined, undefined, { persist: true });
        expect(await screen.findByText(/You are viewing a shared process/)).toBeInTheDocument();
        expect(window.location.hash).toBe("#/flowsheet");
        expect(screen.getByRole("textbox", { name: "Process name" })).toHaveValue("Benzene–toluene flash");
        expect(screen.getByRole("textbox", { name: "Process name" })).toHaveAttribute("readonly");
        expect(screen.queryByRole("button", { name: /Flash/ })).not.toBeInTheDocument(); // no palette
        await new Promise((r) => setTimeout(r, 500));
        expect(JSON.parse(window.localStorage.getItem("opd.draft")).name).toBe("My homework");
        const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
        await user.click(screen.getByRole("button", { name: "Make an editable copy" }));
        expect(confirm).toHaveBeenCalled();
        confirm.mockRestore();
        expect(screen.queryByText(/You are viewing a shared process/)).not.toBeInTheDocument();
        await waitFor(() => expect(JSON.parse(window.localStorage.getItem("opd.draft")).name).toBe("Benzene–toluene flash"));
    });
    it("opens an editable copy directly when the draft is empty", async () => {
        window.location.hash = `#share=${await encodeShare(doc)}&mode=copy`;
        renderWithApp(_jsx(App, {}), undefined, undefined, { persist: true });
        await waitFor(() => expect(screen.getByRole("textbox", { name: "Process name" })).toHaveValue("Benzene–toluene flash"));
        expect(screen.queryByText(/You are viewing a shared process/)).not.toBeInTheDocument();
        expect(screen.getByRole("textbox", { name: "Process name" })).not.toHaveAttribute("readonly");
    });
    it("says so when the link is damaged", async () => {
        window.location.hash = "#share=1.AAAA&mode=view";
        renderWithApp(_jsx(App, {}), undefined, undefined, { persist: true });
        expect(await screen.findByRole("alert")).toHaveTextContent(/damaged or incomplete/);
    });
    it("disables editing while read-only", async () => {
        renderWithApp(_jsx(App, {}), doc, undefined, { readOnly: true });
        await act(async () => { window.location.hash = "#/components"; window.dispatchEvent(new HashChangeEvent("hashchange")); });
        expect(screen.getByRole("searchbox")).toBeDisabled();
        expect(screen.getByRole("button", { name: "Remove benzene" })).toBeDisabled();
        expect(screen.getByRole("cell", { name: "benzene" })).toBeInTheDocument();
    });
});
describe("share panel", () => {
    beforeEach(async () => {
        await i18n.changeLanguage("en");
        window.location.hash = "#/flowsheet";
    });
    it("builds a read-only or copy link for the current process", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}), doc);
        await user.click(screen.getByRole("button", { name: "File" }));
        await user.click(screen.getByRole("menuitem", { name: "Share by link…" }));
        const link = screen.getByRole("textbox", { name: "Share link" });
        await waitFor(() => expect(link.value).toMatch(/#share=1\.[A-Za-z0-9_-]+&mode=view$/));
        await user.click(screen.getByRole("radio", { name: /Editable copy/ }));
        await waitFor(() => expect(link.value).toMatch(/&mode=copy$/));
        const url = link.value;
        expect(await decodeShare(readShareHash(url.slice(url.indexOf("#"))).payload)).toEqual(doc);
        expect(screen.getByText(/nothing is uploaded and no account is needed/)).toBeInTheDocument();
    });
});
