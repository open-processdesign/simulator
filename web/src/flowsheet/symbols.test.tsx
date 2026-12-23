import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { UNITS } from "./catalog";
import { SYMBOLS, SYMBOL_SIZE, UnitSymbol, VARIANTS, handleOffset, symbolKey } from "./icons";

describe("equipment symbols (T103)", () => {
  it("has a symbol for every unit type in the catalogue", () => {
    for (const u of UNITS) expect(SYMBOLS[u.type], u.type).toBeDefined();
  });

  it("places every catalogue port on the edge it names, inside the box", () => {
    for (const u of UNITS) {
      const { ports, height = SYMBOL_SIZE } = SYMBOLS[u.type];
      expect(Object.keys(ports).sort(), u.type).toEqual([...u.inlets, ...u.outlets].sort());
      for (const [side, x, y] of Object.values(ports)) {
        expect(x).toBeGreaterThanOrEqual(0);
        expect(x).toBeLessThanOrEqual(SYMBOL_SIZE);
        expect(y).toBeGreaterThanOrEqual(0);
        expect(y).toBeLessThanOrEqual(height);
        if (side === "left") expect(x).toBeLessThan(SYMBOL_SIZE / 2);
        if (side === "right") expect(x).toBeGreaterThan(SYMBOL_SIZE / 2);
        if (side === "top") expect(y).toBeLessThan(height / 2);
        if (side === "bottom") expect(y).toBeGreaterThan(height / 2);
      }
    }
  });

  it("puts the flash drum's vapour on top and liquid at the bottom", () => {
    expect(SYMBOLS.flash.ports.vapor[0]).toBe("top");
    expect(SYMBOLS.flash.ports.liquid[0]).toBe("bottom");
    expect(handleOffset(SYMBOLS.flash.ports.vapor)).toEqual({ left: "50%" });
    expect(handleOffset(SYMBOLS.mixer.ports.in1)).toEqual({ top: "25%" });
  });

  it("draws with design tokens only, never raw colours", () => {
    const { container } = render(<UnitSymbol type="heat_exchanger" stubs />);
    const svg = container.querySelector("svg")!;
    expect(svg.getAttribute("stroke")).toBe("currentColor");
    expect(svg.getAttribute("fill")).toBe("var(--opd-surface)");
    expect(container.innerHTML).not.toMatch(/#[0-9a-f]{3,6}\b/i);
  });

  it("renders nothing for an unknown type", () => {
    const { container } = render(<UnitSymbol type="nope" />);
    expect(container.innerHTML).toBe("");
  });

  it("has variants with the same ports as their base type (T103b)", () => {
    for (const [key, def] of Object.entries(VARIANTS)) {
      const base = SYMBOLS[key.split(".")[0]];
      expect(base, key).toBeDefined();
      expect(def.ports, key).toEqual(base.ports);
    }
  });

  it("draws a heater that removes heat as a cooler", () => {
    const q = (value: number) => ({ value, unit: "W" });
    expect(symbolKey({ type: "heater", specs: { duty: q(-5e4) } })).toBe("heater.cooler");
    expect(symbolKey({ type: "heater", specs: { temperature: { value: 300, unit: "K" } } }, { duty: q(-1) })).toBe("heater.cooler");
    expect(symbolKey({ type: "heater", specs: { duty: q(5e4) } })).toBe("heater");
    expect(symbolKey({ type: "heater" })).toBe("heater");
    expect(symbolKey({ type: "flash" }, { duty: q(-1) })).toBe("flash");
    const { container } = render(<UnitSymbol type="heater.cooler" stubs />);
    expect(container.querySelector("svg")?.getAttribute("data-symbol")).toBe("heater.cooler");
  });

  it("draws columns with condenser, reflux drum and reboiler; distillate above bottoms", () => {
    for (const type of ["shortcut_column", "distillation_column"]) {
      const { ports } = SYMBOLS[type];
      expect(ports.distillate[2]).toBeLessThan(ports.bottoms[2]);
      const { container } = render(<UnitSymbol type={type} />);
      expect(container.querySelectorAll("circle")).toHaveLength(2); // condenser and reboiler
    }
  });

  it("combines the partial-condenser and thermosiphon symbols without moving ports", () => {
    const type = "distillation_column";
    expect(symbolKey({ type, options: { condenser_type: "partial" } })).toBe(`${type}.partial`);
    expect(symbolKey({ type, options: { reboiler_type: "thermosiphon" } })).toBe(`${type}.thermosiphon`);
    const variant = symbolKey({ type, options: { condenser_type: "partial", reboiler_type: "thermosiphon" } });
    expect(variant).toBe(`${type}.partial_thermosiphon`);
    const { container } = render(<UnitSymbol type={variant} stubs />);
    expect(container.querySelector('[data-part="vapour-outlet"]')).toBeTruthy();
    expect(container.querySelector('[data-part="thermosiphon"]')).toBeTruthy();
    expect(VARIANTS[variant].ports).toEqual(SYMBOLS[type].ports);
  });
});
