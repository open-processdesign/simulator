import { jsx as _jsx } from "react/jsx-runtime";
import { beforeEach, describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import en from "../../locales/en.json";
import tr from "../../locales/tr.json";
import { emptyFlowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { FlowsheetPage } from "@/flowsheet/FlowsheetPage";
import { GOALS, goalDocument, goalFor, specValue } from "./goals";
const items = (l) => l.goals.items;
describe("design goals (T102)", () => {
    beforeEach(async () => {
        await i18n.changeLanguage("en");
    });
    it("points every goal at a bundled example whose key specifications exist", () => {
        for (const g of GOALS) {
            const doc = goalDocument(g);
            expect(goalFor(doc)?.id, g.id).toBe(g.id);
            for (const s of g.specs)
                expect(specValue(doc, s), `${g.id} ${JSON.stringify(s)}`).toBeTypeOf("number");
            expect(items(en)[g.id]?.title, g.id).toBeTruthy();
            expect(items(tr)[g.id]?.checks.length, g.id).toBe(items(en)[g.id].checks.length);
        }
        expect(goalFor(emptyFlowsheet("x"))).toBeUndefined();
    });
    it("opens a goal from the empty canvas and shows its specs and checks in the side panel", async () => {
        const user = userEvent.setup();
        renderWithApp(_jsx(FlowsheetPage, {}));
        const gallery = screen.getByRole("region", { name: "Or start from a design goal" });
        await user.click(within(gallery).getByRole("button", { name: "Open design goal: Separate a binary mixture by distillation" }));
        const card = await screen.findByRole("region", { name: "Design goal" });
        expect(card).toHaveTextContent("Separate a binary mixture by distillation");
        expect(card).toHaveTextContent("Light-key recovery to distillate");
        expect(card).toHaveTextContent("0.9800"); // read from the document, not from the goal definition
        expect(card).toHaveTextContent("Minimum stages and minimum reflux");
        expect(screen.queryByRole("region", { name: "Or start from a design goal" })).toBeNull();
    });
});
