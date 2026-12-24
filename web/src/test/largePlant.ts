import type { Flowsheet, Stream, Unit } from "@/opd/types";

/**
 * A plant of coupled sections with ten units each, like `plant()` in engine/scripts/large_flowsheets.py:
 * feed, mixer, heater, reactor, splitters and products, with a gas recycle in every section and streams
 * between neighbours (T1024). 5, 10 and 20 sections have 48, 98 and 198 units.
 */
export function largePlant(sections: number): Flowsheet {
  const q = (value: number, unit: string) => ({ value, unit });
  const units: Unit[] = [], streams: Stream[] = [], layout: NonNullable<Flowsheet["layout"]> = {};
  for (let k = 0; k < sections; k++) {
    const last = k === sections - 1;
    const add = (tag: string, type: string, x: number, y: number, more: Partial<Unit> = {}) => {
      units.push({ id: `${tag}-${k}`, type, ...more } as Unit);
      layout[`${tag}-${k}`] = { x: 170 * x + 1360 * (k % 5), y: 150 * y + 620 * Math.floor(k / 5) };
    };
    const pipe = (id: string, from: string, out: string, to: string, port: string, state?: Stream["state"]) =>
      streams.push({ id, from: { unit: from, port: out }, to: { unit: to, port }, ...(state ? { state } : {}) });
    add("F", "feed", 0, 1);
    add("M", "mixer", 1, 1);
    add("H", "heater", 2, 1, { specs: { temperature: q(880, "K") } });
    add("R", "conversion_reactor", 3, 1, { specs: { temperature: q(900 + (k % 3), "K") }, options: { reactions: [
      { stoichiometry: { toluene: -1, hydrogen: -1, benzene: 1, methane: 1 }, key: "toluene", conversion: 0.3 }] } });
    add("S", "component_splitter", 4, 1, { specs: { temperature: q(310, "K") }, options: { recoveries: { toluene: 0.02, hydrogen: 0.99, benzene: 0.05, methane: 0.95 } } });
    add("G", "splitter", 5, 0, { specs: { split_out1: q(0.5, "1"), ...(k ? { split_out2: q(0.2, "1") } : {}) } });
    add("V", "product", 6, 0);
    if (!last) {
      add("J", "mixer", 3, 0);
      add("L", "splitter", 5, 2, { specs: { split_out1: q(0.6, "1") } });
    }
    add("P", "product", 6, 2);
    pipe(`feed${k}`, `F-${k}`, "out", `M-${k}`, "in1", { temperature: q(300, "K"), pressure: q(2.5e6, "Pa"), molar_flow: q(82, "mol/s"),
      mole_fractions: { toluene: 20 / 82, hydrogen: 60 / 82, benzene: 0, methane: 2 / 82 } });
    pipe(`mixed${k}`, `M-${k}`, "out", `H-${k}`, "in");
    pipe(`hot${k}`, `H-${k}`, "out", `R-${k}`, "in");
    pipe(`reacted${k}`, `R-${k}`, "out", `S-${k}`, "in");
    pipe(`gas${k}`, `S-${k}`, "top", `G-${k}`, "in");
    pipe(`own${k}`, `G-${k}`, "out1", last ? `M-${k}` : `J-${k}`, last ? "in2" : "in1");
    pipe(`vent${k}`, `G-${k}`, k ? "out3" : "out2", `V-${k}`, "in");
    if (k) pipe(`before${k}`, `G-${k}`, "out2", `J-${k - 1}`, "in2");
    if (!last) pipe(`back${k}`, `J-${k}`, "out", `M-${k}`, "in2");
    if (last) pipe(`liquid${k}`, `S-${k}`, "bottom", `P-${k}`, "in");
    else {
      pipe(`liquid${k}`, `S-${k}`, "bottom", `L-${k}`, "in");
      pipe(`next${k}`, `L-${k}`, "out1", `M-${k + 1}`, "in3");
      pipe(`product${k}`, `L-${k}`, "out2", `P-${k}`, "in");
    }
  }
  return {
    format: "opd-flowsheet", version: "0.1", name: `Plant of ${sections} coupled sections`,
    components: [{ id: "toluene", name: "Toluene", cas: "108-88-3" }, { id: "hydrogen", name: "Hydrogen", cas: "1333-74-0" },
      { id: "benzene", name: "Benzene", cas: "71-43-2" }, { id: "methane", name: "Methane", cas: "74-82-8" }],
    thermo: { package: "IDEAL" }, units, streams, layout,
  } as Flowsheet;
}
