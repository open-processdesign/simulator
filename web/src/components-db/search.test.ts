import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import data from "@/data/turkish_names.json";
import { COMPONENTS, SALT_CAS, SALT_SOLUTION, componentByCas, fold, searchComponents, type TurkishNames } from "./search";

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

describe("Turkish component names", () => {
  const names: TurkishNames = data.names;
  const first = (query: string) => searchComponents(query, 12, names)[0]?.name;

  it("puts the component first whose Turkish name was typed", () => {
    for (const [query, name] of [["su", "water"], ["etanol", "ethanol"], ["benzen", "benzene"], ["toluen", "toluene"], ["amonyak", "ammonia"],
      ["karbondioksit", "carbon dioxide"], ["karbon dioksit", "carbon dioxide"], ["metil alkol", "methanol"], ["asetik asit", "acetic acid"], ["sirke asidi", "acetic acid"],
      ["hekzan", "hexane"], ["heksan", "hexane"], ["n-hekzan", "hexane"]]) expect(first(query), query).toBe(name);
  });

  it("does not mind capitals, Turkish letters or the four letters I, İ, ı, i", () => {
    for (const query of ["Su", "SU", " su "]) expect(first(query), query).toBe("water");
    for (const query of ["sülfürik asit", "sulfurik asit", "SÜLFÜRİK ASİT", "SULFURIK ASIT", "Sülfürık Asıt", "SU\u0308LFU\u0308RI\u0307K ASI\u0307T"]) expect(first(query), query).toBe("Sulfuric acid");
    for (const query of ["izobütan", "İzobütan", "IZOBUTAN", "ızobutan", "İZOBÜTAN"]) expect(first(query), query).toBe("isobutane");
    for (const query of ["cıva", "civa", "CIVA", "CİVA"]) expect(first(query), query).toBe("mercury");
    for (const query of ["nişadır", "NİŞADIR", "nisadir"]) expect(first(query), query).toBe("Ammonium chloride");
  });

  it("finds a beginning, and a later word", () => {
    expect(searchComponents("sülf", 40, names).map((c) => c.name)).toContain("Sulfuric acid");
    expect(searchComponents("ksilen", 12, names).map((c) => c.name)).toEqual(expect.arrayContaining(["o-xylene", "m-xylene", "p-xylene"]));
  });

  // Every component, in four parts.
  it.each([0, 1, 2, 3])("finds each component by its English name as before, part %i", (part) => {
    const some = COMPONENTS.filter((_, i) => i % 4 === part).map((c) => c.name);
    expect(some.map((name) => first(name))).toEqual(some.map((name) => searchComponents(name, 1)[0]?.name));
  });

  it("keeps the search by CAS number, formula and synonym", () => {
    for (const query of ["7732-18-5", "C7H8", "propylene"]) expect(first(query), query).toBe(searchComponents(query)[0].name);
  });

  it("gives every name to one component of the index, which no other one has in English", () => {
    const owner = new Map<string, string>();
    const add = (name: string, cas: string) => { if (!owner.has(fold(name))) owner.set(fold(name), cas); };
    for (const c of COMPONENTS) { add(c.name, c.cas); add(c.formula, c.cas); }
    for (const c of COMPONENTS) for (const name of c.synonyms) add(name, c.cas); // a few synonyms are the name of another component
    const rows = Object.entries(names);
    expect(rows.length).toBeGreaterThanOrEqual(100);
    for (const [cas, own] of rows) {
      expect(componentByCas(cas), cas).toBeDefined();
      for (const name of own) {
        expect(owner.get(fold(name)) ?? cas, name).toBe(cas);
        owner.set(fold(name), cas);
        expect(searchComponents(name, 12, names)[0].cas, name).toBe(cas);
      }
    }
  });

  it("names a source for every row", () => {
    const table = new Map([...readFileSync("../docs/TURKISH_NAMES.md", "utf8").matchAll(/^\| (\d+-\d\d-\d) \| .*? \| (.*?) \| ([A-J](?: [A-J])*) \|$/gm)].map((m) => [m[1], m[2].split("; ")]));
    expect(Object.fromEntries(table)).toEqual(names);
  });
});
