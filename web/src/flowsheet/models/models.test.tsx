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
        ...m.settings.flatMap((s) => ("spec" in s ? [`flowsheet.specs.${s.spec}`] : "option" in s ? [`unit_models.${s.option}`, ...s.values.map((v) => `unit_models.${s.option}_${v}`)] : [`unit_models.${s.component}`]))];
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
    const contract = UNIT_MODELS.map((m) => ({ type: m.type, inlets: [...m.inlets].sort(), outlets: [...m.outlets].sort(),
      specs: Object.fromEntries([...new Set([...m.groups.flatMap((g) => g.options), ...m.settings.flatMap((s) => ("spec" in s ? [s.spec] : []))])].sort().map((s) => [s, specUnit(s)])),
      options: Object.fromEntries(m.settings.flatMap((s) => ("option" in s ? [[s.option, s.values]] : []))), components: m.settings.flatMap((s) => ("component" in s ? [s.component] : [])) }));
    await expect(`${JSON.stringify(contract, null, 1)}\n`).toMatchFileSnapshot("../../../../engine/tests/data/unit_models.json");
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
