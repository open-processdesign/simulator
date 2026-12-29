import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { App } from "@/App";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { DEFAULT_WORKSPACE, setWorkspace } from "@/state/workspace";
import { fakeEngine, renderWithApp } from "@/test/render";
import { loadPidPanel, loadSettingsWindow } from "@/views";

const doc = {
  ...emptyFlowsheet("Two feeds"),
  components: [{ id: "benzene", name: "Benzene" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "FEED-2", type: "feed" }],
};
const toolbar = () => within(screen.getByRole("toolbar", { name: "Commands" }));
const tabs = () => within(screen.getByRole("tablist", { name: "Commands" }));
const active = () => tabs().getByRole("tab", { selected: true });

function setup(readOnly = false) {
  let state!: ReturnType<typeof useFlowsheet>;
  function Probe() { state = useFlowsheet(); return null; }
  const { container } = renderWithApp(<><App /><Probe /></>, doc, () => fakeEngine(() => [{
    severity: "error", code: "missing_spec", message_key: "issues.missing_spec",
    target: { kind: "unit", id: "FEED-2" }, params: { spec: "temperature" },
  }]), { readOnly });
  return {
    feed: () => container.querySelector('.react-flow__node[data-id="FEED-2"]')!,
    remove: () => act(() => state.dispatch({ type: "remove_unit", id: "FEED-2" })),
    get doc() { return state.doc; },
  };
}

describe("ribbon tabs and contextual tools (T1561)", () => {
  beforeAll(async () => { await Promise.all([loadSettingsWindow(), loadPidPanel()]); });
  beforeEach(async () => {
    window.innerWidth = 1440;
    window.location.hash = "";
    setWorkspace(DEFAULT_WORKSPACE);
    await i18n.changeLanguage("en");
    window.localStorage.setItem("opd.tour", "done");
  });

  it("keeps the normal tab active in P&ID and routes Next Input to the feed editor", async () => {
    const user = userEvent.setup();
    const app = setup();
    expect(tabs().queryByRole("tab", { name: "Unit FEED-2" })).toBeNull();
    expect(toolbar().getByRole("button", { name: "Run selected" })).toHaveAttribute("aria-disabled", "true");
    expect(toolbar().getByRole("button", { name: "Report" })).toHaveAccessibleDescription(i18n.t("command_status.results"));
    await user.click(tabs().getByRole("tab", { name: "Flowsheet" }));
    await user.click(toolbar().getByRole("button", { name: "Piping and instrumentation diagram" }));
    fireEvent.click(app.feed());
    expect(active()).toHaveTextContent("Flowsheet");
    await user.click(tabs().getByRole("tab", { name: "Unit FEED-2" }));
    expect(toolbar().getByRole("button", { name: "Results" })).toHaveAccessibleDescription(i18n.t("command_status.results"));
    await user.click(toolbar().getByRole("button", { name: /Settings/ }));
    const editor = screen.getByRole("dialog", { name: "Settings of FEED-2" });
    expect(within(editor).getByRole("textbox", { name: "Temperature" })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    const next = toolbar().getByRole("button", { name: "Next input" });
    await waitFor(() => expect(next).not.toHaveAttribute("aria-disabled", "true"));
    await user.click(next);
    await waitFor(() => expect(within(screen.getByRole("dialog", { name: "Settings of FEED-2" })).getByRole("textbox", { name: "Temperature" })).toHaveFocus());
  });

  it("recovers the last normal tab and focus when the selection is removed", async () => {
    const user = userEvent.setup();
    const app = setup();
    await user.click(tabs().getByRole("tab", { name: "View" }));
    fireEvent.click(app.feed());
    await user.click(tabs().getByRole("tab", { name: "Unit FEED-2" }));
    expect(active()).toHaveFocus();
    app.remove();
    expect(tabs().queryByRole("tab", { name: "Unit FEED-2" })).toBeNull();
    expect(active()).toHaveTextContent("View");
    expect(active()).toHaveFocus();
  });

  it("uses arrow keys for tabs and folded menus and returns focus on Escape", async () => {
    window.innerWidth = 1024;
    const user = userEvent.setup();
    setup();
    active().focus();
    await user.keyboard("{ArrowRight}{ArrowRight}");
    expect(active()).toHaveTextContent("Flowsheet");
    expect(active()).toHaveFocus();
    expect(toolbar().getByRole("button", { name: "Run" })).toBeInTheDocument();
    expect(toolbar().getByRole("button", { name: "Next input" })).toBeInTheDocument();
    const drawing = toolbar().getByRole("button", { name: "Drawing" });
    drawing.focus();
    await user.keyboard("{ArrowDown}");
    const menu = within(screen.getByRole("menu", { name: "Drawing" }));
    expect(menu.getByRole("menuitemcheckbox", { name: "Process flow diagram" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(menu.getByRole("menuitemcheckbox", { name: "Piping and instrumentation diagram" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu", { name: "Drawing" })).toBeNull();
    expect(drawing).toHaveFocus();
  });

  it("offers read-only inspection while preventing contextual edits", async () => {
    const user = userEvent.setup();
    const app = setup(true);
    fireEvent.click(app.feed());
    await user.click(tabs().getByRole("tab", { name: "Unit FEED-2" }));
    const remove = toolbar().getByRole("button", { name: "Delete" });
    expect(remove).toHaveAccessibleDescription(i18n.t("command_status.read_only"));
    await user.click(remove);
    expect(app.doc.units).toHaveLength(2);
    await user.click(toolbar().getByRole("button", { name: /Settings/ }));
    expect(within(screen.getByRole("dialog", { name: "Settings of FEED-2" })).getByRole("textbox", { name: "Temperature" })).toBeDisabled();
  });
});
