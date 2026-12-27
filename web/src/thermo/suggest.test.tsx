import { beforeEach, describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { EXAMPLES } from "@/examples";
import { emptyFlowsheet, type Component, type Flowsheet } from "@/opd/types";
import { renderWithApp } from "@/test/render";
import { ThermoPage } from "@/pages/ThermoPage";
import en from "@locales/en.json";
import { MODELS } from "@/analysis/ModelComparison";
import { METHODS } from "./methods";
import { classify, elements, maxPressure, suggestPackage } from "./suggest";

const c = (name: string, cas: string, formula?: string): Component => ({ id: name, name, cas, formula });
const methanol = c("methanol", "67-56-1", "CH4O");
const water = c("water", "7732-18-5", "H2O");
const benzene = c("benzene", "71-43-2", "C6H6");
const toluene = c("toluene", "108-88-3", "C7H8");
const hydrogen = c("hydrogen", "1333-74-0", "H2");

describe("property-method suggestion rules (T101)", () => {
  it("parses formulas and classifies component families", () => {
    expect(elements("C2H6O")).toEqual({ C: 2, H: 6, O: 1 });
    expect(classify(benzene)).toBe("hydrocarbon");
    expect(classify(methanol)).toBe("polar");
    expect(classify(water)).toBe("water");
    expect(classify(hydrogen)).toBe("light_gas");
    expect(classify(c("sodium chloride", "7647-14-5", "ClNa"))).toBe("electrolyte");
    // Formula looked up in the component index by CAS when the document has none.
    expect(classify(c("toluene", "108-88-3"))).toBe("hydrocarbon");
  });

  it("suggests an equation of state for hydrocarbons and an activity model for polar liquids", () => {
    expect(suggestPackage([benzene, toluene])).toMatchObject({ package: "PR", reason: "nonpolar", warnings: [] });
    expect(suggestPackage([methanol, water], 101325)).toMatchObject({ package: "NRTL", reason: "polar_liquid", warnings: [] });
    expect(suggestPackage([methanol, water], 15e5)?.warnings).toContain("high_pressure_activity");
    expect(suggestPackage([water, hydrogen, c("carbon dioxide", "124-38-9", "CO2")])).toMatchObject({ package: "NRTL", reason: "henry_gases", henry: ["hydrogen", "carbon dioxide"] });
    expect(suggestPackage([water, hydrogen], 15e5)).toMatchObject({ package: "PR", reason: "polar_gases" });
    expect(suggestPackage([methanol, hydrogen])).toMatchObject({ package: "PR", reason: "polar_gases" }); // no constants outside water
    expect(suggestPackage([water, toluene])?.warnings).toContain("water_hydrocarbon");
    expect(suggestPackage([water, c("sodium chloride", "7647-14-5", "ClNa")])).toMatchObject({ package: "PITZER", reason: "salts", warnings: [] });
    // Acids, bases, dissolved gases and crystals with water belong to the same method; anything else beside a salt does not.
    const salts = [c("sodium sulfate", "7757-82-6"), c("sulfuric acid", "7664-93-9"), c("sodium hydroxide", "1310-73-2"), c("ammonia", "7664-41-7"), c("Sodium sulfate decahydrate", "7727-73-3")];
    expect(suggestPackage([water, ...salts])).toMatchObject({ package: "PITZER", reason: "salts", warnings: [] });
    expect(suggestPackage([water, methanol, salts[0]])?.warnings).toContain("electrolyte");
    expect(suggestPackage([water, c("ammonia", "7664-41-7", "H3N")])?.package).not.toBe("PITZER"); // no salt: it boils
    expect(suggestPackage([])).toBeNull();
  });

  it("agrees with the activity-model / equation-of-state family of the validated examples", () => {
    const family = (p: string) => (p === "PITZER" ? "salts" : ["NRTL", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND"].includes(p) ? "activity" : "eos");
    for (const { file, doc } of EXAMPLES) {
      if (doc.thermo.package === "IDEAL") continue; // utility-side water; any method is acceptable there
      const s = suggestPackage(doc.components, maxPressure(doc))!;
      expect(family(s.package), file).toBe(family(doc.thermo.package));
    }
  });
});

describe("one file on the property methods (T1412)", () => {
  it("names every method of the page and keeps the list of the comparison (T199)", () => {
    expect(METHODS.map((m) => m.id).sort()).toEqual(Object.keys(en.thermo.packages).sort());
    expect(MODELS).toEqual(["IDEAL", "PR", "PRSV", "TCPR", "SRK", "NRTL", "WILSON", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND", "MARGULES", "VANLAAR", "REGULAR", "FLORY"]);
  });

  it("gives every example the suggestion it had before", () => {
    const now = Object.fromEntries(EXAMPLES.map(({ file, doc }) => { const s = suggestPackage(doc.components, maxPressure(doc))!; return [file, [s.package, s.reason, ...s.warnings].join(" ")]; }));
    expect(now).toMatchInlineSnapshot(`
      {
        "acetone-absorber-stripper.opd.json": "NRTL henry_gases",
        "baking-soda-carbonation.opd.json": "PITZER salts",
        "benzene-toluene-column.opd.json": "PR nonpolar",
        "benzene-toluene-rigorous-column.opd.json": "PR nonpolar",
        "butanol-water-decanter.opd.json": "NRTL polar_liquid",
        "cumene-unit-800-validation.opd.json": "PR nonpolar",
        "dme-unit-200-validation.opd.json": "NRTL polar_liquid high_pressure_activity",
        "ethane-cracking-pfr.opd.json": "PR nonpolar",
        "ethanol-extractive-distillation.opd.json": "NRTL polar_liquid",
        "flash-drum.opd.json": "PR nonpolar",
        "glauber-salt-neutralisation.opd.json": "PITZER salts",
        "hda-benzene-plant-template.opd.json": "PR nonpolar",
        "hda-chemcad-validation.opd.json": "PR nonpolar",
        "hda-recycle-loop.opd.json": "PR nonpolar",
        "methanol-water-column-nrtl.opd.json": "NRTL polar_liquid",
        "mtbe-liquid-equilibrium.opd.json": "NRTL polar_liquid high_pressure_activity",
        "salt-works-recycle.opd.json": "PITZER salts",
        "steam-vaporizer-zones.opd.json": "PR nonpolar water_hydrocarbon",
        "toluene-cooler-shell-and-tube.opd.json": "PR nonpolar water_hydrocarbon",
        "two-stage-co2-membranes.opd.json": "PR nonpolar",
        "water-gas-shift-equilibrium.opd.json": "PR polar_gases polar_eos",
      }
    `);
  });
});

describe("suggestion on the Thermodynamics page", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
  });

  it("shows the suggestion with its reason and applies it only when asked", async () => {
    const user = userEvent.setup();
    const doc: Flowsheet = { ...emptyFlowsheet("t"), components: [methanol, water] };
    renderWithApp(<ThermoPage />, doc);
    const card = screen.getByRole("region", { name: "Suggested" });
    expect(card).toHaveTextContent("Suggested: NRTL");
    expect(card).toHaveTextContent("Polar components (methanol, water)");
    expect(screen.getByRole("radio", { name: /^Peng–Robinson/ })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Use NRTL" }));
    expect(screen.getByRole("radio", { name: /^NRTL/ })).toBeChecked();
    expect(card).toHaveTextContent("In use");
  });
});
