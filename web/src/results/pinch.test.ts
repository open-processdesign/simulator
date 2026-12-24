import { describe, expect, it } from "vitest";
import { emptyFlowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { pinchAnalysis, processHeatLoads, type HeatLoad } from "./pinch";

const load = (side: HeatLoad["side"], low: number, high: number, duty: number): HeatLoad =>
  ({ id: side, unitId: side, side, low, high, duty });

describe("pinch analysis", () => {
  it("matches a hand cascade and offsets the composite curves with the minimum cooling duty", () => {
    const loads = [load("hot", 300, 400, 100), load("cold", 280, 380, 150)];
    const first = pinchAnalysis(loads, 20);
    expect(first.minimumHeating).toBeCloseTo(50);
    expect(first.minimumCooling).toBeCloseTo(0);
    expect(first.pinchTemperatures).toEqual([{ hot: 300, cold: 280 }]);
    const second = pinchAnalysis(loads, 40);
    expect(second.minimumHeating).toBeCloseTo(70);
    expect(second.minimumCooling).toBeCloseTo(20);
    expect(second.cold[0].duty).toBeCloseTo(20);
    expect(second.cold.at(-1)?.duty).toBeCloseTo(170);
    expect(second.hot.at(-1)?.duty).toBeCloseTo(100);
  });

  it("accounts for isothermal heat transfer without an infinite heat capacity", () => {
    const loads = [load("hot", 340, 340, 100), load("cold", 320, 320, 80)];
    const matched = pinchAnalysis(loads, 20);
    expect(matched.minimumHeating).toBe(0);
    expect(matched.minimumCooling).toBe(20);
    expect(matched.hot).toEqual([{ duty: 0, temperature: 340 }, { duty: 100, temperature: 340 }]);
    expect(pinchAnalysis(loads, 21)).toMatchObject({ minimumHeating: 80, minimumCooling: 100 });
  });

  // Towler and Sinnott, figure 3.28 (processdesign.mccormick.northwestern.edu); NPTEL 103107094, module 4, lecture 4. kW and °C.
  const published = [
    { loads: [load("hot", 40, 180, 5600), load("hot", 60, 150, 2700), load("cold", 30, 180, 9000), load("cold", 80, 160, 1600)],
      heating: 2900, cooling: 600, hot: 100 },
    { loads: [load("hot", 60, 150, 225), load("hot", 60, 90, 240), load("cold", 20, 125, 315), load("cold", 25, 100, 225)],
      heating: 105, cooling: 30, hot: 90 },
  ];

  it("gives the published targets of two four-stream problems", () => {
    for (const { loads, heating, cooling, hot } of published) {
      const answer = pinchAnalysis(loads, 20);
      expect(answer.minimumHeating).toBeCloseTo(heating);
      expect(answer.minimumCooling).toBeCloseTo(cooling);
      expect(answer.pinchTemperatures).toEqual([{ hot, cold: hot - 20 }]);
    }
  });

  it("keeps the composite curves the minimum approach apart", () => {
    const at = (curve: { duty: number; temperature: number }[], duty: number) => {
      const k = curve.findIndex((p, i) => i > 0 && p.duty >= duty - 1e-9);
      const [a, b] = [curve[k - 1], curve[k]];
      return a.temperature + (b.temperature - a.temperature) * (duty - a.duty) / (b.duty - a.duty);
    };
    for (const { loads } of published) {
      const { hot, cold } = pinchAnalysis(loads, 20);
      const from = cold[0].duty, to = hot[hot.length - 1].duty;
      const inner = [...hot, ...cold].map((p) => p.duty).filter((d) => d > from && d < to);
      const gaps = inner.map((d) => at(hot, d) - at(cold, d));
      expect(Math.min(...gaps)).toBeCloseTo(20);
    }
  });

  it("extracts both sides of an exchanger and the signed load of a heater", () => {
    const doc = emptyFlowsheet("pinch");
    doc.units = [{ id: "HX", type: "heat_exchanger" }, { id: "H", type: "heater" }];
    doc.streams = [
      { id: "hotIn", from: { unit: "F1", port: "out" }, to: { unit: "HX", port: "hot_in" } },
      { id: "hotOut", from: { unit: "HX", port: "hot_out" }, to: { unit: "P", port: "in" } },
      { id: "coldIn", from: { unit: "F2", port: "out" }, to: { unit: "HX", port: "cold_in" } },
      { id: "coldOut", from: { unit: "HX", port: "cold_out" }, to: { unit: "H", port: "in" } },
      { id: "heated", from: { unit: "H", port: "out" }, to: { unit: "P2", port: "in" } },
    ];
    const stream = (value: number) => ({ temperature: { value, unit: "K" } });
    const results: RunResults = {
      engine: "reference", engine_version: "test", converged: true,
      units: { HX: { duty: { value: 100, unit: "W" } }, H: { duty: { value: 40, unit: "W" } } },
      streams: { hotIn: stream(400), hotOut: stream(350), coldIn: stream(280),
        coldOut: stream(330), heated: stream(350) },
    };
    expect(processHeatLoads(doc, results)).toMatchObject([
      { unitId: "HX", side: "hot", low: 350, high: 400, duty: 100 },
      { unitId: "HX", side: "cold", low: 280, high: 330, duty: 100 },
      { unitId: "H", side: "cold", low: 330, high: 350, duty: 40 },
    ]);
  });
});
