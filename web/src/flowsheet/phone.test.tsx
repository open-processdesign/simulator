import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { loadContextMenu, loadMoreSheet, loadSettingsWindow } from "@/views";
import { fireEvent, screen, within } from "@testing-library/react";
import { App } from "@/App";
import { EXAMPLES } from "@/examples";
import i18n from "@/i18n";
import { en } from "@/i18n/locales";
import { renderWithApp } from "@/test/render";

const flash = () => structuredClone(EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc);

describe("phone layout (T172)", () => {
  beforeAll(async () => { await Promise.all([loadContextMenu(), loadMoreSheet(), loadSettingsWindow()]); });
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    window.localStorage.clear();
    window.localStorage.setItem("opd.tour", "done");
    window.innerWidth = 390;
  });
  afterEach(() => { window.innerWidth = 1440; vi.unstubAllGlobals(); });

  it("has the views at the foot and no ribbon", () => {
    renderWithApp(<App />, flash());
    const views = screen.getByRole("navigation", { name: "Main views" });
    expect(within(views).getAllByRole("link")).toHaveLength(5);
    expect(screen.queryByRole("toolbar")).not.toBeInTheDocument();
    expect(screen.getByTestId("run-state")).toBeInTheDocument();
  });

  it("offers the tools of a unit after a tap on it", async () => {
    renderWithApp(<App />, flash());
    fireEvent.click((await screen.findAllByTestId("unit-label"))[0]);
    const id = flash().units[0].id;
    const tools = screen.getByRole("group", { name: id });
    fireEvent.click(within(tools).getByRole("button", { name: "Settings" }));
    expect(screen.getByRole("dialog")).toHaveTextContent(id);
    fireEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);
    fireEvent.click(within(tools).getByRole("button", { name: "More" }));
    expect(screen.getByRole("menuitem", { name: /Duplicate/ })).toBeInTheDocument();
    fireEvent.click(within(tools).getByRole("button", { name: "Delete" }));
    expect(screen.queryByRole("group", { name: id })).not.toBeInTheDocument();
    expect(screen.getAllByTestId("unit-label")).toHaveLength(flash().units.length - 1);
  });

  it("adds a unit from the palette and reaches the rest from More", () => {
    renderWithApp(<App />, flash());
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    fireEvent.click(screen.getByTitle("Pump"));
    expect(screen.getAllByTestId("unit-label")).toHaveLength(flash().units.length + 1);
    fireEvent.click(within(screen.getByRole("banner")).getByRole("button", { name: "More" }));
    const more = screen.getByRole("dialog", { name: "More" });
    expect(within(more).getByRole("button", { name: "PDF" })).toBeDisabled();
    fireEvent.change(within(more).getByLabelText("Language"), { target: { value: "tr" } });
    expect(screen.getByRole("dialog", { name: "Diğer" })).toBeInTheDocument();
  });

  it("chooses an analysis tool from a list", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ analysis: en.analysis })));
    window.location.hash = "#/analysis";
    renderWithApp(<App />, flash());
    fireEvent.change(await screen.findByRole("combobox", { name: i18n.t("analysis.tools_label") }), { target: { value: "tank" } });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(i18n.t("analysis.tank.title"));
  });
});
