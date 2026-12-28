import { describe, expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { base, size, supported } from "./size";

// Synthetic engine return for the UI contract. Real simulations in test_template_sizing.py.
describe.each(supported)("sizing %s", file => {
  const doc = EXAMPLES.find(e => e.file === file)!.doc;
  const saved = base(doc);
  const request = { ...saved, capacity: saved.capacity / 2, purity: 0.9, velocity: 1 };
  const product = doc.streams.find(s => s.from.unit === saved.column && s.from.port === "distillate")!.id;
  const simulate = vi.fn().mockResolvedValue({ result: { converged: true, document: { results: {
    streams: { [product]: { mole_fractions: { benzene: 0.9 }, temperature: { value: 300 }, molar_flow: { value: 2 } } },
    units: { [saved.column]: { pressure: { value: 100000 }, stages: { value: 12 }, reflux_ratio: { value: 1 },
      reboiler_duty: { value: 500 } } },
  } } } });

  it("scales a copy and honours the actual purity", async () => {
    const result = await size(doc, request, { simulate });
    expect(result.project).not.toBeNull();
    for (const s of doc.streams) {
      const flow = s.state?.molar_flow;
      if (flow) expect(result.project!.streams.find(row => row.id === s.id)?.state?.molar_flow?.value).toBe(flow.value / 2);
    }
    expect(base(doc)).toEqual(saved);
    expect(Math.PI * result.diameter ** 2 / 4).toBeCloseTo(4 * 8.31446261815324 * 300 / 100000, 12);
    expect((await size(doc, { ...request, purity: 1 }, { simulate })).project).toBeNull();
  });

  it("refuses unsupported inputs before simulation", async () => {
    simulate.mockClear();
    for (const invalid of [{ capacity: 0 }, { capacity: saved.capacity * 2 }, { purity: 0 }, { purity: 2 },
      { factor: 1 }, { factor: saved.factor + 1 }, { recovery: 1 }, { velocity: Infinity }]) {
      await expect(size(doc, { ...request, ...invalid }, { simulate })).rejects.toThrow(/Range/);
    }
    expect(simulate).not.toHaveBeenCalled();
  });
});
