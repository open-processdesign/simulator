import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { UNITS } from "./catalog";
import { SYMBOLS, SYMBOL_SIZE, UnitSymbol, handleOffset } from "./icons";

describe("equipment symbols (T103)", () => {
  it("has a symbol for every unit type in the catalogue", () => {
    for (const u of UNITS) expect(SYMBOLS[u.type], u.type).toBeDefined();
  });

  it("places every catalogue port on the edge it names, inside the box", () => {
    for (const u of UNITS) {
      const ports = SYMBOLS[u.type].ports;
      expect(Object.keys(ports).sort(), u.type).toEqual([...u.inlets, ...u.outlets].sort());
      for (const [side, x, y] of Object.values(ports)) {
        expect(x).toBeGreaterThanOrEqual(0);
        expect(x).toBeLessThanOrEqual(SYMBOL_SIZE);
        expect(y).toBeGreaterThanOrEqual(0);
        expect(y).toBeLessThanOrEqual(SYMBOL_SIZE);
        if (side === "left") expect(x).toBeLessThan(SYMBOL_SIZE / 2);
        if (side === "right") expect(x).toBeGreaterThan(SYMBOL_SIZE / 2);
        if (side === "top") expect(y).toBeLessThan(SYMBOL_SIZE / 2);
        if (side === "bottom") expect(y).toBeGreaterThan(SYMBOL_SIZE / 2);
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
});
