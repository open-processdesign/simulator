import { act, fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { EngineIssue } from "@/engine/bootstrap";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useSelection } from "@/state/SelectionProvider";
import { renderWithApp } from "@/test/render";
import { UNITS } from "../catalog";
import { SettingsWindow } from "../SettingsWindow";
import required from "./required.json";
import { findField, unitTodo } from "./status";

type Asked = { code: string; params: Record<string, unknown> };
/** What the engine asks of each empty unit; `engine/tests/test_window_inputs.py` keeps the file true. */
const TYPES = required.types as unknown as Record<string, { inlets: string[]; outlets: string[]; asks: Asked[] }>;

const doc = (type: string): Flowsheet => {
  const { inlets, outlets } = TYPES[type];
  return { ...emptyFlowsheet("Every type"), components: [{ id: "ethanol", name: "ethanol" }, { id: "water", name: "water" }],
    units: [{ id: "U", type }, ...inlets.map((p) => ({ id: `F-${p}`, type: "feed" })), ...outlets.map((p) => ({ id: `P-${p}`, type: "product" }))],
    streams: [...inlets.map((p) => ({ id: `I-${p}`, from: { unit: `F-${p}`, port: "out" }, to: { unit: "U", port: p } })),
      ...outlets.map((p) => ({ id: `O-${p}`, from: { unit: "U", port: p }, to: { unit: `P-${p}`, port: "in" } }))] };
};
const issue = ({ code, params }: Asked): EngineIssue => ({ code, severity: "error", message_key: `issues.${code}`, target: { kind: "unit", id: "U" }, params });
function Host({ issues }: { issues: EngineIssue[] }) {
  const { settings, setSettings } = useSelection();
  return <SettingsWindow target={settings ?? { kind: "unit", id: "U" }} issues={issues} onClose={() => {}} onTab={(tab) => setSettings({ kind: "unit", id: "U", tab })} />;
}
const status = () => document.querySelector("footer [role=status]") as HTMLElement;

beforeEach(async () => { await i18n.changeLanguage("en"); });

describe("the window of every type (T1459)", () => {
  it("knows the ports of the whole catalogue", () => {
    expect(Object.fromEntries(Object.entries(TYPES).map(([type, { inlets, outlets }]) => [type, { inlets, outlets }])))
      .toEqual(Object.fromEntries(UNITS.map(({ type, inlets, outlets }) => [type, { inlets, outlets }])));
  });

  it.each(UNITS.map((u) => u.type))("%s has what the engine asks for in its first section and names it at the bottom", async (type) => {
    const flowsheet = doc(type);
    const issues = TYPES[type].asks.map(issue);
    await act(async () => { renderWithApp(<Host issues={issues} />, flowsheet); });
    expect(within(screen.getByRole("dialog")).getAllByRole("tab")).toHaveLength(3);
    const first = document.querySelector('[data-section="inputs"]')!;
    const todo = unitTodo(i18n.t, flowsheet.units[0], flowsheet, issues);
    expect(todo).toHaveLength(issues.length);
    for (const item of todo) {
      // Three types need another property method first; the line leads to that page instead.
      if (!item.method) expect(findField(first, item), `${type}: ${item.text}`).toBeVisible();
      expect(item.text, type).not.toMatch(/[a-z]{2}_[a-z]|\{\{|undefined/);
    }
    expect(status()).toHaveTextContent(todo[0]?.text ?? "Ready");
    if (!todo.length) return;
    window.location.hash = "";
    fireEvent.click(within(status()).getByRole("button"));
    if (todo[0].method) return expect(window.location.hash).toBe("#/thermo");
    expect(first).toContainElement(document.activeElement as HTMLElement);
    expect(document.activeElement).not.toBe(screen.getByRole("dialog"));
  });

  it("fills a phone and stays on the inputs", async () => {
    vi.stubGlobal("innerWidth", 390);
    await act(async () => { renderWithApp(<Host issues={[]} />, doc("heat_exchanger")); });
    expect(screen.getByRole("dialog").style.inset).toMatch(/^0/);
    expect(screen.getByRole("dialog").style.width).toBe("");
    vi.unstubAllGlobals();
  });
});
