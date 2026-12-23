import { jsx as _jsx } from "react/jsx-runtime";
import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { UNITS } from "./catalog";
import en from "../../locales/en.json";
import { EQUIPMENT } from "./equipment";
import { SYMBOL_SIZE, UnitSymbol, handleOffset, shadesOf, subtypesOf, symbolDef, symbolKey } from "./icons";
describe("equipment symbols (T103)", () => {
    it("has a symbol for every unit type in the catalogue", () => {
        for (const u of UNITS)
            expect(symbolDef(u.type), u.type).toBeDefined();
    });
    it("places every catalogue port on the edge it names, inside the box", () => {
        for (const u of UNITS)
            for (const [subtype, { ports, height = SYMBOL_SIZE }] of Object.entries(EQUIPMENT[u.type])) {
                const name = `${u.type}.${subtype}`;
                expect(Object.keys(ports).sort(), name).toEqual([...u.inlets, ...u.outlets].sort());
                for (const [side, x, y] of Object.values(ports)) {
                    expect(x, name).toBeGreaterThanOrEqual(0);
                    expect(x, name).toBeLessThanOrEqual(SYMBOL_SIZE);
                    expect(y, name).toBeGreaterThanOrEqual(0);
                    expect(y, name).toBeLessThanOrEqual(height);
                    if (side === "left")
                        expect(x, name).toBeLessThan(SYMBOL_SIZE / 2);
                    if (side === "right")
                        expect(x, name).toBeGreaterThan(SYMBOL_SIZE / 2);
                    if (side === "top")
                        expect(y, name).toBeLessThan(height / 2);
                    if (side === "bottom")
                        expect(y, name).toBeGreaterThan(height / 2);
                }
            }
    });
    it("puts the flash drum's vapour on top and liquid at the bottom", () => {
        expect(symbolDef("flash").ports.vapor[0]).toBe("top");
        expect(symbolDef("flash").ports.liquid[0]).toBe("bottom");
        expect(handleOffset(symbolDef("flash").ports.vapor)).toEqual({ left: "50%" });
        expect(handleOffset(symbolDef("mixer").ports.in1)).toEqual({ top: "25%" });
    });
    it("draws with design tokens only, never raw colours", () => {
        const { container } = render(_jsx(UnitSymbol, { type: "heat_exchanger", stubs: true }));
        const svg = container.querySelector("svg");
        expect(svg.getAttribute("stroke")).toBe("currentColor");
        expect(svg.getAttribute("fill")).toBe("var(--opd-surface)");
        expect(container.innerHTML).not.toMatch(/#[0-9a-f]{3,6}\b/i);
    });
    it("renders nothing for an unknown type", () => {
        const { container } = render(_jsx(UnitSymbol, { type: "nope" }));
        expect(container.innerHTML).toBe("");
    });
    it("draws every subtype differently, with a name, and without moving the pipes", () => {
        for (const u of UNITS) {
            const names = en.symbols[u.type];
            const subtypes = subtypesOf(u.type);
            expect(subtypes.length, u.type).toBeGreaterThan(1);
            expect(Object.keys(names).sort(), u.type).toEqual([...subtypes].sort());
            const drawings = subtypes.map((s) => render(_jsx(UnitSymbol, { type: `${u.type}.${s}` })).container.querySelector("svg > g").innerHTML.replace(/#sym\w+?-/g, "#"));
            expect(new Set(drawings).size, u.type).toBe(subtypes.length);
            const box = (d) => Object.fromEntries(Object.entries(d.ports).map(([p, [side, x, y]]) => [p, `${side} ${side === "left" || side === "right" ? y : x}`]));
            const [first, ...rest] = Object.values(EQUIPMENT[u.type]);
            for (const d of rest)
                expect(box(d), u.type).toEqual(box(first));
        }
    });
    it("uses the subtype the user chose, and the default for an unknown one", () => {
        expect(symbolKey({ type: "pump" }, undefined, "gear")).toBe("pump.gear");
        expect(symbolKey({ type: "pump" }, undefined, "nope")).toBe("pump.centrifugal");
        expect(symbolKey({ type: "pump" }, undefined, "toString")).toBe("pump.centrifugal");
    });
    it("colours the main body of one unit and ignores a value that is no colour", () => {
        const html = (color) => render(_jsx(UnitSymbol, { type: "cstr", look: "bands", color: color })).container.innerHTML;
        const [dark, body, light] = shadesOf("#8040c0");
        expect([dark, body, light]).toEqual(["#4a256f", "#8040c0", "#e8ddf4"]);
        const rgb = (hex) => `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")})`;
        expect(html("#8040c0")).toMatch(new RegExp(`${body}|${rgb(body).replace(/[()]/g, "\\$&")}`));
        expect(html("#8040c0")).toContain("--opd-eq-mixing-2"); // the motor keeps its colour
        expect(html("red;}")).toContain("--opd-eq-reactor-2");
    });
    it("draws a heater that removes heat as a cooler", () => {
        const q = (value) => ({ value, unit: "W" });
        expect(symbolKey({ type: "heater", specs: { duty: q(-5e4) } })).toBe("heater.round_cooling");
        expect(symbolKey({ type: "heater", specs: { temperature: { value: 300, unit: "K" } } }, { duty: q(-1) })).toBe("heater.round_cooling");
        expect(symbolKey({ type: "heater", specs: { duty: q(5e4) } })).toBe("heater.round");
        expect(symbolKey({ type: "heater" })).toBe("heater.round");
        expect(symbolKey({ type: "flash" }, { duty: q(-1) })).toBe("flash.vertical");
        const { container } = render(_jsx(UnitSymbol, { type: "heater.round_cooling", stubs: true }));
        expect(container.querySelector("svg")?.getAttribute("data-symbol")).toBe("heater.round_cooling");
    });
    it("draws columns with condenser, reflux drum and reboiler; distillate above bottoms", () => {
        for (const type of ["shortcut_column", "distillation_column"]) {
            const { ports } = symbolDef(type);
            expect(ports.distillate[2]).toBeLessThan(ports.bottoms[2]);
            const { container } = render(_jsx(UnitSymbol, { type: type }));
            expect(container.querySelectorAll("circle")).toHaveLength(2); // condenser and reboiler
        }
    });
    it("combines the partial-condenser and thermosiphon symbols without moving ports", () => {
        const type = "distillation_column";
        expect(symbolKey({ type, options: { condenser_type: "partial" } })).toBe(`${type}.trays_partial`);
        expect(symbolKey({ type, options: { reboiler_type: "thermosiphon" } })).toBe(`${type}.trays_thermosiphon`);
        const variant = symbolKey({ type, options: { condenser_type: "partial", reboiler_type: "thermosiphon" } });
        expect(variant).toBe(`${type}.trays_partial_thermosiphon`);
        const { container } = render(_jsx(UnitSymbol, { type: variant, stubs: true }));
        expect(container.querySelector('[data-part="vapour-outlet"]')).toBeTruthy();
        expect(container.querySelector('[data-part="thermosiphon"]')).toBeTruthy();
        expect(symbolDef(variant).ports).toEqual(symbolDef(type).ports);
    });
});
