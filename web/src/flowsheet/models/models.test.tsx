import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { KIND_NAMES, kindOf } from "@/units/units";
import { specUnit } from "../catalog";
import { SidePanel } from "../SidePanel";
import { UNIT_MODELS } from ".";

describe("units described as data (D502)", () => {
  it("has a text in both languages for every name it shows", () => {
    for (const lang of ["en", "tr"]) for (const m of UNIT_MODELS) {
      const keys = [`units.${m.type}`, `hints.units.${m.type}.define`, ...m.groups.flatMap((g) => [`flowsheet.groups.${g.key}`, ...g.options.map((o) => `flowsheet.specs.${o}`)]),
        ...[...m.inlets, ...m.outlets].map((p) => `flowsheet.ports.${p}`), ...[...Object.keys(m.specs), ...Object.keys(m.results)].map((k) => `flowsheet.specs.${k}`),
        ...Object.keys(m.drawings).map((d) => `symbols.${m.type}.${d}`),
        ...m.settings.flatMap((s) => ("spec" in s ? [`flowsheet.specs.${s.spec}`] : "option" in s ? [`unit_models.${s.option}`, ...s.values.map((v) => `unit_models.${s.option}_${v}`)] : "table" in s ? [`unit_models.${s.table}`, ...s.columns.map((c) => `unit_models.columns.${c.key}`)] : "perComponent" in s ? [`unit_models.${s.perComponent}`, ...s.columns.map((c) => `unit_models.columns.${c.key}`)] : [`unit_models.${s.component}`]))];
      expect(keys.filter((k) => !i18n.exists(k, { lng: lang, fallbackLng: [] })), `${lang} ${m.type}`).toEqual([]);
    }
  });

  it("knows the unit and the kind of every number", () => {
    for (const m of UNIT_MODELS) {
      for (const s of m.settings) if ("spec" in s) expect(specUnit(s.spec), s.spec).not.toBe("");
      for (const name of [...Object.keys(m.specs), ...Object.keys(m.results)]) expect(KIND_NAMES, name).toContain(kindOf(name));
      for (const [name, kind] of [...Object.entries(m.specs).map(([n, [, k]]) => [n, k]), ...Object.entries(m.results)]) expect(kindOf(name), name).toBe(kind);
    }
  });

  it("writes what the engine tests compare with their own description", async () => {
    const contract = UNIT_MODELS.filter((m) => !m.method).map((m) => ({ type: m.type, inlets: [...m.inlets].sort(), outlets: [...m.outlets].sort(),
      specs: Object.fromEntries([...new Set([...m.groups.flatMap((g) => g.options), ...m.settings.flatMap((s) => ("spec" in s ? [s.spec] : []))])].sort().map((s) => [s, specUnit(s)])),
      options: Object.fromEntries(m.settings.flatMap((s) => ("option" in s ? [[s.option, s.values]] : []))), components: m.settings.flatMap((s) => ("component" in s ? [s.component] : [])), by_component: m.settings.flatMap((s) => ("perComponent" in s ? s.columns.map((c) => c.key) : [])), tables: m.settings.flatMap((s) => ("table" in s ? [s.table] : [])) }));
    await expect(`${JSON.stringify(contract, null, 1)}\n`).toMatchFileSnapshot("../../../../engine/tests/data/unit_models.json");
  });

  it("takes the rows of a curve from an example, by hand and pasted", async () => {
    await i18n.changeLanguage("en");
    const doc: Flowsheet = { ...emptyFlowsheet("Curves"), units: [{ id: "P-1", type: "rated_pump" }] };
    const user = userEvent.setup();
    const { container } = renderWithApp(<SidePanel selection={{ kind: "unit", id: "P-1" }} issues={null} onDeleted={() => {}} />, doc);
    await user.click(screen.getByRole("button", { name: "Fill in an example" }));
    expect(screen.getAllByRole("row")).toHaveLength(6);
    const head = screen.getByLabelText("Head [m] 2");
    await user.clear(head);
    await user.type(head, "44{Enter}");
    expect(screen.getByLabelText("Head [m] 2")).toHaveValue("44");
    await user.click(screen.getByLabelText("Flow [m³/s] 1"));
    await user.paste("0.01\t50\t60\n0.02\t45\t70\n0.03\t30\t65");
    expect(container.querySelectorAll("tbody tr")).toHaveLength(3);
    expect(screen.getByLabelText("Head [m] 3")).toHaveValue("30");
  });

  it("sets options, components and specifications in the panel, and hides what belongs to a stream that is not connected", async () => {
    await i18n.changeLanguage("en");
    const doc: Flowsheet = { ...emptyFlowsheet("Models"), components: [{ id: "w", name: "Water" }], units: [{ id: "EV-1", type: "multi_effect_evaporator" }, { id: "MX-1", type: "multistream_exchanger" }, { id: "FEED-1", type: "feed" }],
      streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "MX-1", port: "hot_1" } }] };
    const user = userEvent.setup();
    const { unmount } = renderWithApp(<SidePanel selection={{ kind: "unit", id: "EV-1" }} issues={null} onDeleted={() => {}} />, doc);
    await user.selectOptions(screen.getByLabelText("Water of the solution"), "w");
    expect(screen.getByLabelText("Water of the solution")).toHaveValue("w");
    await user.selectOptions(screen.getByLabelText("Feed"), "backward");
    expect(screen.getByLabelText("Feed")).toHaveValue("backward");
    unmount();
    renderWithApp(<SidePanel selection={{ kind: "unit", id: "MX-1" }} issues={null} onDeleted={() => {}} />, doc);
    expect(screen.getByLabelText(/Hot 1: outlet temperature/)).toBeVisible();
    expect(screen.queryByLabelText(/Hot 2: outlet temperature/)).toBeNull();
  });
});
