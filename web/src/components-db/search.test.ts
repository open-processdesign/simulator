import { describe, expect, it } from "vitest";
import { COMPONENTS, SALT_CAS, SALT_SOLUTION, searchComponents } from "./search";

describe("component search", () => {
  it("has the engine-ready component index", () => {
    expect(COMPONENTS.length).toBeGreaterThan(1000);
  });

  it("finds by name, with exact matches first", () => {
    expect(searchComponents("benzene")[0]).toMatchObject({ name: "benzene", cas: "71-43-2" });
    expect(searchComponents("BENZ").length).toBeGreaterThan(3);
  });

  it("finds by CAS number, formula and synonym", () => {
    expect(searchComponents("108-88-3")[0].name).toBe("toluene");
    expect(searchComponents("C7H8").map((c) => c.name)).toContain("toluene");
    expect(searchComponents("propylene").map((c) => c.name)).toContain("propene");
  });

  it("finds the salts, acids and bases of the salt solution method", () => {
    expect(searchComponents("Na2SO4")[0].cas).toBe("7757-82-6");
    expect(searchComponents("caustic soda")[0].formula).toBe("NaOH");
    expect(searchComponents("glauber")[0].formula).toBe("Na2SO4:10H2O");
    for (const name of ["glaserite", "bloedite", "schoenite", "leonite", "carnallite", "kainite", "syngenite", "glauberite", "trona"]) expect(SALT_CAS.has(searchComponents(name)[0].cas), name).toBe(true);
    expect(new Set(COMPONENTS.map((c) => c.cas)).size).toBe(COMPONENTS.length); // no component is in both lists
    expect([...SALT_CAS].every((cas) => SALT_SOLUTION.has(cas)) && SALT_SOLUTION.has("7732-18-5") && !SALT_CAS.has("124-38-9")).toBe(true);
  });

  it("returns nothing for an empty query and respects the limit", () => {
    expect(searchComponents("  ")).toEqual([]);
    expect(searchComponents("a", 5)).toHaveLength(5);
  });
});
