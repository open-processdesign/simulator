import { expect, it } from "vitest";
import { adsorptionUnit, rateUnit } from "./rateUnit";

it("gives the rate constant the unit that makes the rate mol/(m³·s) or mol/(kg·s)", () => {
  expect(rateUnit({}, { a: 1 })).toBe("1/s");
  expect(rateUnit({}, {})).toBe("mol/(m³·s)");
  expect(rateUnit({}, { a: 1, b: 1 })).toBe("m³/(mol·s)");
  expect(rateUnit({ per: "catalyst_mass" }, { a: 1, b: 1 })).toBe("m⁶/(mol·kg·s)");
  expect(rateUnit({ basis: "partial_pressure" }, { a: 1 })).toBe("mol/(m³·s·Pa)");
  expect(rateUnit({ basis: "partial_pressure", per: "catalyst_mass" }, { a: 1.41, b: -1.176 })).toBe("mol/(kg·s·Pa^0.234)");
  expect(rateUnit({ basis: "partial_pressure", per: "catalyst_mass" }, { a: 1, b: 1, c: -2.5 })).toBe("mol·Pa^0.5/(kg·s)");
  expect(rateUnit({ basis: "partial_pressure", per: "catalyst_mass" }, { a: 0.5 }, "tr")).toBe("mol/(kg·s·Pa^0,5)");
});

it("makes an adsorption term free of units", () => {
  expect(adsorptionUnit({ basis: "partial_pressure" }, { a: 1 })).toBe("1/Pa");
  expect(adsorptionUnit({}, { a: 1 })).toBe("m³/mol");
  expect(adsorptionUnit({ basis: "partial_pressure" }, { a: 1, b: -1 })).toBe("–");
});
