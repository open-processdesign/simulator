import { existsSync, readFileSync } from "node:fs";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { App } from "@/App";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { UNITS } from "./catalog";
import { subtypesOf } from "./icons";
import { PICTURES, pictureFiles, pictureOf } from "./pictures";

describe("equipment pictures (T168)", () => {
  it("has a picture for every equipment subtype, and no unused picture", () => {
    for (const { type } of UNITS) {
      expect(Object.keys(PICTURES[type] ?? {}).sort(), type).toEqual([...subtypesOf(type)].sort());
      for (const s of subtypesOf(type)) expect(pictureOf(type, s), `${type}.${s}`).toBeTruthy();
    }
    expect([...new Set(Object.values(PICTURES).flatMap((p) => Object.values(p)))].sort()).toEqual(pictureFiles().sort());
  });

  it("keeps a model for every picture", () => {
    const file = "../tools/equipment-pictures/models.js";
    expect(existsSync(file)).toBe(true);
    const models = [...readFileSync(file, "utf8").matchAll(/^ {2}([a-z_]+): \(\) =>/gm)].map((m) => m[1]);
    expect(models.sort()).toEqual(pictureFiles().sort());
  });

  it("shows the picture of the chosen equipment, and of the one pointed at", async () => {
    window.location.hash = "";
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    const doc: Flowsheet = { ...emptyFlowsheet("Pictures"), units: [{ id: "F-1", type: "flash" }], streams: [] };
    renderWithApp(<App />, doc);
    await waitFor(() => expect(document.querySelector('.react-flow__node[data-id="F-1"]')).not.toBeNull());
    fireEvent.doubleClick(document.querySelector('.react-flow__node[data-id="F-1"]')!);
    const dialog = within(await screen.findByRole("dialog"));
    await user.click(dialog.getByRole("button", { name: "Equipment drawing" }));
    dialog.getByRole("img", { name: "Vertical drum: example picture" });
    await user.hover(dialog.getByRole("radio", { name: "Cyclone" }));
    dialog.getByRole("img", { name: "Cyclone: example picture" });
    await user.unhover(dialog.getByRole("radio", { name: "Cyclone" }));
    dialog.getByRole("img", { name: "Vertical drum: example picture" });
  });
});
