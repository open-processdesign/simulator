import { beforeEach, describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import en from "../../locales/en.json";
import tr from "../../locales/tr.json";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { UNITS } from "./catalog";
import { HINT_SOURCES } from "./hints";
import { SidePanel } from "./SidePanel";

type Hint = { define: string; ranges: string[]; mistakes: string[] };
const units = (l: typeof en) => (l as unknown as { hints: { units: Record<string, Hint>; refs: Record<string, string> } }).hints;

describe("unit input hints (T100)", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("has a hint in English and Turkish for every unit type, with the same shape", () => {
    for (const u of UNITS) {
      const a = units(en).units[u.type];
      const b = units(tr).units[u.type];
      expect(a?.define, u.type).toBeTruthy();
      expect(b?.define, u.type).toBeTruthy();
      expect(b.ranges.length, u.type).toBe(a.ranges.length);
      expect(b.mistakes.length, u.type).toBe(a.mistakes.length);
      expect(HINT_SOURCES[u.type], u.type).toBeDefined();
      for (const s of HINT_SOURCES[u.type]) expect(units(en).refs[s], s).toBeTruthy();
    }
  });

  it("shows what defines the selected unit, with typical values and sources folded out", async () => {
    const doc: Flowsheet = { ...emptyFlowsheet("t"), units: [{ id: "P-1", type: "pump" }] };
    renderWithApp(<SidePanel selection={{ kind: "unit", id: "P-1" }} issues={null} onDeleted={() => {}} />, doc);
    const hint = screen.getByRole("region", { name: "How to specify it" });
    expect(within(hint).getByText(/outlet pressure or the pressure increase/)).toBeVisible();
    await userEvent.setup().click(within(hint).getByText("Typical values and common mistakes"));
    expect(within(hint).getByText(/Centrifugal pump efficiency/)).toBeVisible();
    expect(within(hint).getByText(/Turton et al\./)).toBeVisible();
  });

  it("follows the language", async () => {
    await i18n.changeLanguage("tr");
    const doc: Flowsheet = { ...emptyFlowsheet("t"), units: [{ id: "F-1", type: "flash" }] };
    renderWithApp(<SidePanel selection={{ kind: "unit", id: "F-1" }} issues={null} onDeleted={() => {}} />, doc);
    expect(screen.getByRole("region", { name: "Nasıl tanımlanır" })).toHaveTextContent("adyabatik flaş");
  });
});
