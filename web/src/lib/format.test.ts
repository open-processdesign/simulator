import { describe, expect, it } from "vitest";
import { formatNumber, otherReading, otherReadings, parseNumber } from "./format";

describe("numbers", () => {
  it("formats with the locale's decimal separator", () => {
    expect(formatNumber(78.114, "en", 2)).toBe("78.11");
    expect(formatNumber(78.114, "tr", 2)).toBe("78,11");
  });

  it("shows a small negative number that rounds to zero without a sign", () => {
    expect(formatNumber(-0.004, "tr", 2)).toBe("0,00");
    expect(formatNumber(-0, "en", 1)).toBe("0.0");
    expect(formatNumber(-0.005, "en", 2)).toBe("-0.01");
    expect(formatNumber(-12, "en", 0)).toBe("-12");
  });

  it("parses decimal points and commas, rejects text", () => {
    expect(parseNumber("0.05")).toBe(0.05);
    expect(parseNumber("0,05")).toBe(0.05);
    expect(parseNumber("-1e-3")).toBe(-0.001);
    expect(parseNumber("abc")).toBeNull();
    expect(parseNumber("")).toBeNull();
  });

  it("knows the numbers that can be read two ways, by the language (T1432)", () => {
    expect(otherReading("1,234", "en")).toEqual({ read: 1.234, other: 1234 });
    expect(otherReading("-12.500", "tr")).toEqual({ read: -12.5, other: -12500 });
    for (const [text, lang] of [["1.234", "en"], ["1,234", "tr"], ["0,125", "en"], ["1,23", "en"], ["1,2345", "en"], ["1234,567", "en"], ["1234", "en"], ["1,234e3", "en"], ["1,234,567", "en"], ["", "en"], [",250", "en"]])
      expect(otherReading(text, lang), text).toBeNull();
    // The reading itself is the one of before.
    expect(parseNumber("1,234")).toBe(1.234);
    expect(parseNumber("1.234")).toBe(1.234);
  });

  it("finds them in rows of data, but not where a line can be split at its commas", () => {
    expect(otherReadings("T; P\n350; 1,250\n360; 1,250\n370; 2,500", "en")).toEqual(["1,250", "2,500"]);
    expect(otherReadings("1,250\n350,101", "en")).toEqual([]);
  });
});
