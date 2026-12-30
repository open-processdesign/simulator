import { act, fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "@/App";
import { drawingOf, setLayer } from "@/drawing/model";
import i18n from "@/i18n";
import { commands } from "@/lib/commands";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { renderWithApp } from "@/test/render";
import { loadContextMenu } from "@/views";
import { en, tr } from "@/i18n/locales";
import type { Flowsheet } from "@/opd/types";

const doc = {
  ...emptyFlowsheet("Command test"),
  units: [{ id: "FEED-1", type: "feed" }, { id: "F-1", type: "flash" }],
};

function setup(readOnly = false, initial: Flowsheet = doc) {
  let current!: ReturnType<typeof useFlowsheet>;
  function Probe() { current = useFlowsheet(); return <input aria-label="Native editing" />; }
  const { container } = renderWithApp(<><App /><Probe /></>, initial, undefined, { readOnly });
  return {
    node: (id = "F-1") => container.querySelector(`.react-flow__node[data-id="${id}"]`)!,
    get state() { return current; },
  };
}

const deleteMenuItem = () => within(screen.getByRole("menu")).getByRole("menuitem", { name: /^Delete/ });
const status = () => screen.getByTestId("command-status");

describe("workspace commands", () => {
  beforeAll(async () => { await loadContextMenu(); });
  beforeEach(async () => {
    window.innerWidth = 1440;
    window.location.hash = "";
    setWorkspace(DEFAULT_WORKSPACE);
    await i18n.changeLanguage("en");
  });

  afterEach(() => {
    window.innerWidth = 1440;
    vi.restoreAllMocks();
  });

  it.each(["ribbon", "context menu", "phone", "keyboard"])("deletes the selected object once from the %s", (surface) => {
    if (surface === "phone") window.innerWidth = 390;
    const remove = vi.spyOn(commands.remove, "run");
    const app = setup();
    const object = app.node();
    if (surface === "context menu") {
      fireEvent.contextMenu(object);
      fireEvent.click(deleteMenuItem());
    } else {
      fireEvent.click(object);
      if (surface === "keyboard") fireEvent.keyDown(object, { key: "Delete" });
      else {
        const bar = surface === "phone" ? screen.getByRole("group", { name: "F-1" }) : screen.getByRole("toolbar");
        fireEvent.click(within(bar).getByRole("button", { name: "Delete" }));
      }
    }
    expect(remove).toHaveBeenCalledTimes(1);
    expect(app.state.doc.units.map((unit) => unit.id)).toEqual(["FEED-1"]);
  });

  it("refuses a target removed while the menu was open and announces the reason", () => {
    const remove = vi.spyOn(commands.remove, "run");
    const app = setup();
    fireEvent.contextMenu(app.node());
    const item = deleteMenuItem();
    act(() => app.state.dispatch({ type: "remove_unit", id: "F-1" }));
    fireEvent.click(item);
    expect(remove).not.toHaveBeenCalled();
    expect(status()).toHaveTextContent("The selected object is no longer in this document.");
    expect(app.state.doc.units).toEqual([doc.units[0]]);
  });

  it("checks for a layer lock again when an open menu is used", () => {
    const remove = vi.spyOn(commands.remove, "run");
    const app = setup();
    fireEvent.contextMenu(app.node());
    const item = deleteMenuItem();
    act(() => app.state.dispatch({ type: "set_drawing", drawing: setLayer(drawingOf(doc), "equipment", { locked: true }) }));
    fireEvent.click(item);
    expect(remove).not.toHaveBeenCalled();
    expect(status()).toHaveTextContent("Locked");
    expect(app.state.doc.units).toEqual(doc.units);
  });

  it("announces a keyboard refusal in a read-only document", () => {
    const remove = vi.spyOn(commands.remove, "run");
    const app = setup(true);
    fireEvent.click(app.node());
    fireEvent.keyDown(app.node(), { key: "Backspace" });
    expect(remove).not.toHaveBeenCalled();
    expect(status()).toHaveTextContent("This document is read-only.");
    expect(app.state.doc.units).toEqual(doc.units);
  });

  it("keeps editing keys native while a canvas object is selected", async () => {
    const user = userEvent.setup();
    const app = setup();
    fireEvent.click(app.node());
    const input = screen.getByRole("textbox", { name: "Native editing" });
    await user.type(input, "xy{Backspace}");
    expect(input).toHaveValue("x");
    for (const [key, ctrlKey] of [["Delete", false], ["c", true], ["v", true], ["d", true], ["z", true], ["y", true]] as const) {
      expect(fireEvent.keyDown(input, { key, ctrlKey })).toBe(true);
    }
    expect(app.state.doc.units).toEqual(doc.units);
    // The search works from an input as well.
    expect(fireEvent.keyDown(input, { key: "k", ctrlKey: true })).toBe(false);
    expect(status()).toBeEmptyDOMElement();
    expect(status()).toHaveAttribute("aria-live", "polite");
  });

  it.each([false, true])("shares reconnect eligibility between search, ribbon and context menu (locked: %s)", async locked => {
    i18n.addResourceBundle("tr", "translation", tr, true, true);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ analysis: en.analysis })));
    const stream = { id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "F-1", port: "in" } };
    const app = setup(false, { ...doc, streams: [stream], drawing: setLayer(drawingOf(doc), "pipes", { locked }) });
    // React Flow gives edges no geometry in jsdom. Use the stream label's real canvas event path.
    const label = document.createElement("span");
    label.dataset.stream = stream.id;
    app.node().closest(".react-flow")!.parentElement!.append(label);
    fireEvent.contextMenu(label);
    const menu = screen.getByRole("menu");
    const menuAction = menu.querySelector('[data-command="reconnect"]')!;
    expect(menuAction).toBeInTheDocument();
    if (locked) expect(menuAction).toBeDisabled();
    else expect(menuAction).toBeEnabled();
    fireEvent.keyDown(menu, { key: "Escape" });
    fireEvent.click(screen.getByRole("tab", { name: /^Flowsheet$/ }));
    const ribbonAction = screen.getByRole("toolbar").querySelector('[data-command="reconnect"]')!;
    expect(ribbonAction).toBeInTheDocument();
    expect(ribbonAction.hasAttribute("aria-disabled")).toBe(locked);
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const palette = await screen.findByRole("dialog", { name: "Search commands and objects" });
    fireEvent.change(within(palette).getByRole("searchbox"), { target: { value: "Akimi yeniden bagla" } });
    const hit = await within(palette).findByRole("button", { name: /^Reconnect stream/ });
    expect(hit.hasAttribute("aria-disabled")).toBe(locked);
    if (locked) expect(hit).toHaveTextContent(i18n.t("drawing.locked"));
    vi.unstubAllGlobals();
  });
});
