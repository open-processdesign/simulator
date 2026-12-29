import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { feedState } from "@/state/feedState";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { SettingsWindow } from "./SettingsWindow";

const draft: Flowsheet = { ...emptyFlowsheet("Feed test"), units: [{ id: "FEED-1", type: "feed" }] };

function Probe() {
  const { doc } = useFlowsheet();
  const { run } = useRun();
  return <pre data-testid="probe">{JSON.stringify({ doc, run })}</pre>;
}

const observed = () => JSON.parse(screen.getByTestId("probe").textContent!);
const dialog = () => within(screen.getByRole("dialog"));
const field = (name: string) => dialog().getByRole("textbox", { name: new RegExp(`^${name}$`, "i") });
function enter(name: string, value: string) {
  const input = field(name);
  input.focus();
  fireEvent.change(input, { target: { value } });
  fireEvent.keyDown(input, { key: "Enter" });
}

function open(doc = draft, engine = fakeEngine) {
  renderWithApp(<>
    <SettingsWindow target={{ kind: "unit", id: "FEED-1" }} issues={null} onClose={() => {}} onTab={() => {}} />
    <Probe />
  </>, doc, engine);
}

describe("feed input window", () => {
  it("adds components before connection, keeps bad sums, normalises explicitly and switches the thermal input", async () => {
    open();
    const search = dialog().getByRole("searchbox", { name: "Add component" });
    fireEvent.change(search, { target: { value: "ethanol" } });
    fireEvent.click(await dialog().findByRole("button", { name: /^ethanol\b/i }));
    fireEvent.change(search, { target: { value: "water" } });
    fireEvent.keyDown(search, { key: "Enter" });
    enter("Feed name", "Fresh feed");
    enter("Temperature", "25");
    enter("Pressure", "1");
    enter("Total flow", "1000");
    enter("ethanol", "0.1");
    enter("water", "0.8");
    const state = () => {
      const { doc } = observed();
      return feedState(doc, doc.units[0]);
    };
    expect(observed().doc.units[0].label).toBe("Fresh feed");
    expect(observed().doc.streams).toEqual([]);
    expect(state()).toMatchObject({
      temperature: { value: 298.15, unit: "K" }, pressure: { value: 101325, unit: "Pa" },
      molar_flow: { value: 1000 / 3.6, unit: "mol/s" }, mole_fractions: { ethanol: 0.1, water: 0.8 },
    });
    expect(dialog().getByText(/Still needed: component fractions/)).toBeVisible();
    fireEvent.click(dialog().getByRole("button", { name: /normali[sz]e/i }));
    expect(state()?.mole_fractions?.water).toBeCloseTo(8 / 9);
    enter("Vapour fraction", "0");
    expect(state()?.temperature).toBeUndefined();
    expect(state()?.vapor_fraction?.value).toBe(0);
    enter("Temperature", "25");
    expect(state()?.vapor_fraction).toBeUndefined();
    field("Temperature").focus();
    fireEvent.keyDown(field("Temperature"), { key: "Enter" });
    expect(field("Pressure")).toHaveFocus();
  });

  it("finds Turkish names and preserves a component used by another feed", async () => {
    await act(async () => { await i18n.changeLanguage("tr"); });
    try {
      open({ ...draft, units: [...draft.units, { id: "FEED-2", type: "feed", options: { feed_state: { mole_fractions: { water: 1 } } } }],
        components: [{ id: "water", name: "water", cas: "7732-18-5" }] });
      const search = dialog().getByRole("searchbox", { name: "Bileşen ekle" });
      fireEvent.change(search, { target: { value: "etanol" } });
      fireEvent.click(await dialog().findByRole("button", { name: /^etanol\b/i }));
      fireEvent.change(search, { target: { value: "su" } });
      fireEvent.click(await dialog().findByRole("button", { name: /^su\b/i }));
      fireEvent.click(dialog().getByRole("button", { name: /^su .*(kaldır|çıkar|sil)/i }));
      expect(dialog().getByText(/Prosesin başka bir yerinde kullanılıyor/)).toBeVisible();
      expect(observed().doc.components.map((c: { id: string }) => c.id)).toEqual(["water", "ethanol"]);
      expect(observed().doc.units[1].options.feed_state.mole_fractions).toEqual({ water: 1 });
    } finally {
      await act(async () => { await i18n.changeLanguage("en"); });
    }
  });

  it("shows the feed flash result without running or editing the plant", async () => {
    const state = {
      temperature: { value: 298.15, unit: "K" }, pressure: { value: 101325, unit: "Pa" },
      molar_flow: { value: 1000 / 3.6, unit: "mol/s" }, mole_fractions: { water: 1 },
    };
    const doc: Flowsheet = { ...draft, components: [{ id: "water", name: "water", cas: "7732-18-5" }],
      units: [{ ...draft.units[0], options: { feed_state: state } }, { id: "Pump", type: "pump" }] };
    const simulate = vi.fn(async () => ({ ms: 1, result: { converged: true, engine: "fake", engine_version: "fake", issues: [],
      document: { results: { streams: { S1: { vapor_fraction: { value: 0, unit: "1" } } } } } } }));
    open(doc, () => ({ ...fakeEngine(), simulate }));
    const flash = dialog().getByRole("button", { name: /^Flash$/ });
    await waitFor(() => expect(flash).toBeEnabled());
    fireEvent.click(flash);
    expect(await dialog().findByText("0 · calculated")).toBeVisible();
    expect(simulate).toHaveBeenCalledOnce();
    expect(simulate).toHaveBeenCalledWith(expect.objectContaining({
      units: [{ id: "Feed", type: "feed" }, { id: "Product", type: "product" }],
      streams: [expect.objectContaining({ state })],
    }));
    expect(observed()).toEqual({ doc, run: { state: "idle" } });
    enter("Temperature", "30");
    expect(dialog().queryByText("0 · calculated")).toBeNull();
  });

  it("changes display basis without changing the saved state", () => {
    const state = { molar_flow: { value: 10, unit: "mol/s" }, mole_fractions: { ethanol: 0.1, water: 0.9 } };
    open({ ...draft, units: [{ ...draft.units[0], options: { feed_state: state } }],
      components: [{ id: "water", name: "water", cas: "7732-18-5" }, { id: "ethanol", name: "ethanol", cas: "64-17-5" }] });
    fireEvent.change(dialog().getByRole("combobox", { name: "Composition unit" }), { target: { value: "mass" } });
    const w = Number((field("ethanol") as HTMLInputElement).value);
    expect(w).toBeGreaterThan(0.1);
    fireEvent.change(dialog().getByRole("combobox", { name: "Flow unit" }), { target: { value: "4" } });
    const massFlow = Number((field("Total flow") as HTMLInputElement).value);
    expect(massFlow).toBeGreaterThan(0);
    expect(observed().doc.units[0].options.feed_state).toEqual(state);
    fireEvent.change(dialog().getByRole("combobox", { name: "Composition unit" }), { target: { value: "mole" } });
    expect(field("ethanol")).toHaveValue("0.1");
    expect(field("Total flow")).toHaveValue(String(massFlow));
  });
});
