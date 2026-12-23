import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { conversion, kindOf } from "@/units/units";
import { buildDatasheet, datasheetHtml, datasheetUnits } from "./datasheet";
import type { Units } from "./model";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = {
  ...emptyFlowsheet("Flash drum"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "toluene", name: "toluene", cas: "108-88-3" }],
  units: [{ id: "FEED", type: "feed" }, { id: "F-1", type: "flash", label: "Drum <1>", specs: { pressure: q(101325, "Pa"), temperature: q(368.15, "K") },
    options: { geometry: { length: 3, diameter: 1 } } }, { id: "V", type: "product" }, { id: "L", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "F-1", port: "in" } },
    { id: "S2", from: { unit: "F-1", port: "vapor" }, to: { unit: "V", port: "in" } },
    { id: "S3", from: { unit: "F-1", port: "liquid" }, to: { unit: "L", port: "in" } },
  ],
};
// Numbers below only exercise the layout; real numbers come from the engine.
const results: RunResults = {
  engine: "reference", engine_version: "opd-reference 0.1", converged: true,
  streams: {
    S1: { temperature: q(350, "K"), pressure: q(101325, "Pa"), molar_flow: q(100, "mol/s"), mass_flow: q(8.5, "kg/s"), vapor_fraction: q(0, "1"), mole_fractions: { benzene: 0.5, toluene: 0.5 } },
    S2: { temperature: q(368.15, "K"), pressure: q(101325, "Pa"), molar_flow: q(43.76, "mol/s"), vapor_fraction: q(1, "1"), mole_fractions: { benzene: 0.6211, toluene: 0.3789 } },
    S3: { temperature: q(368.15, "K"), pressure: q(101325, "Pa"), molar_flow: q(56.24, "mol/s"), vapor_fraction: q(0, "1"), mole_fractions: { benzene: 0.4, toluene: 0.6 } },
  },
  units: { "F-1": { duty: q(1653369, "W") } },
};
const metric: Units = {
  unit: (n) => conversion(kindOf(n), "METRIC").unit,
  digits: (n) => conversion(kindOf(n), "METRIC").digits,
  toDisplay: (n, v) => conversion(kindOf(n), "METRIC").toDisplay(v),
};
const issue = { severity: "warning" as const, code: "flash_single_phase", message_key: "issues.flash_single_phase",
  target: { kind: "unit" as const, id: "F-1" }, params: {} };

describe("equipment datasheets (T219)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("lists the unit's streams, specifications, results, options, assumptions and an empty revision block", () => {
    const sheet = buildDatasheet(doc, results, [issue], "F-1", i18n.t, metric, "en", new Date(2026, 11, 23));
    expect(sheet.title).toBe("Equipment datasheet F-1");
    expect(sheet.meta).toContainEqual(["Service", "Drum <1>"]);
    const [conditions, specs, values, options] = sheet.sections;
    expect(conditions.table.head).toEqual(["Stream", "Unit", "S1", "S2", "S3"]);
    expect(conditions.table.rows[0][2]).toMatch(/^In/);
    expect(conditions.table.rows[0][3]).toMatch(/^Out/);
    // Temperatures in °C with the metric unit set; the mass flow row appears because one stream has it.
    const temperature = conditions.table.rows.find((r) => r[1] === "°C")!;
    expect(temperature.slice(2)).toEqual(["76.85", "95.00", "95.00"]);
    expect(conditions.table.rows.some((r) => r[1] === "kg/h" && r[2] === "30,600.00")).toBe(true);
    expect(specs.table.rows).toContainEqual([expect.stringMatching(/Pressure/), "1.0133", "bar"]);
    expect(values.table.rows).toContainEqual([expect.stringMatching(/Duty|Heat/), "1,653.37", "kW"]);
    expect(options.table.rows).toEqual([["geometry.length", "3"], ["geometry.diameter", "1"]]);
    expect(sheet.assumptions.join(" ")).toMatch(/opd-reference 0.1.*no design margin.*SI units/s);
    expect(sheet.assumptions.length).toBe(5);
    expect(sheet.revision.rows[0][0]).toBe("0");
  });

  it("prints one escaped page per unit and skips feeds and products", () => {
    expect(datasheetUnits(doc, results)).toEqual(["F-1"]);
    const sheets = datasheetUnits(doc, results).map((id) => buildDatasheet(doc, results, [], id, i18n.t, metric, "en"));
    const html = datasheetHtml([...sheets, ...sheets], "Flash drum", "Check before use.", "en");
    expect(html.match(/<section class="sheet">/g)).toHaveLength(2);
    expect(html).toContain("Drum &lt;1&gt;");
    expect(html).not.toContain("Drum <1>");
    expect(html).toContain("Basis and assumptions");
  });

  it("is translated", async () => {
    await i18n.changeLanguage("tr");
    const sheet = buildDatasheet(doc, results, [], "F-1", i18n.t, metric, "tr");
    expect(sheet.title).toBe("Ekipman föyü F-1");
    expect(sheet.labels.revision).toBe("Revizyonlar");
  });
});
