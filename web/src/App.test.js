import { jsx as _jsx } from "react/jsx-runtime";
import { describe, expect, it, beforeEach } from "vitest";
import { screen } from "@testing-library/react";
import { renderWithApp } from "@/test/render";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import en from "@locales/en.json";
import tr from "@locales/tr.json";
import { App } from "@/App";
import { STEPS, stepFromHash } from "@/steps";
function keys(obj, prefix = "") {
    return Object.entries(obj).flatMap(([k, v]) => v && typeof v === "object" ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`]);
}
describe("app shell", () => {
    beforeEach(async () => {
        await i18n.changeLanguage("en");
    });
    it("opens on the flowsheet canvas with the views in the left pane", () => {
        window.location.hash = "";
        renderWithApp(_jsx(App, {}));
        const nav = screen.getByRole("navigation", { name: "Main views" });
        const links = nav.querySelectorAll("a");
        expect([...links].map((a) => a.textContent)).toEqual([
            "Flowsheet",
            "Components0",
            "ThermodynamicsPR",
            "Results",
            "Analysis",
        ]);
        expect(screen.getByRole("link", { current: "page" })).toHaveTextContent("Flowsheet");
        expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Flowsheet");
        expect(screen.getByRole("link", { name: /Start by adding the components/ })).toHaveAttribute("href", "#/components");
    });
    it("switches views", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}));
        await user.click(screen.getByRole("link", { name: /Components/ }));
        expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Components");
        expect(screen.getByRole("link", { current: "page" })).toHaveTextContent("Components");
    });
    it("switches the interface to Turkish", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(App, {}));
        await user.selectOptions(screen.getByRole("combobox", { name: "Language" }), "tr");
        expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Akış şeması");
        expect(screen.getByRole("navigation", { name: "Ana görünümler" })).toBeInTheDocument();
        expect(document.documentElement.lang).toBe("tr");
    });
});
describe("views", () => {
    it("reads the view from the URL hash and falls back to the canvas", () => {
        expect(STEPS[0]).toBe("flowsheet");
        expect(stepFromHash("#results")).toBe("results");
        expect(stepFromHash("#/components")).toBe("components");
        expect(stepFromHash("#/run")).toBe("flowsheet"); // old links to the removed Run page
        expect(stepFromHash("#/nope")).toBe("flowsheet");
        expect(stepFromHash("")).toBe("flowsheet");
    });
});
describe("locales", () => {
    it("English and Turkish have the same keys", () => {
        expect(keys(tr).sort()).toEqual(keys(en).sort());
    });
});
