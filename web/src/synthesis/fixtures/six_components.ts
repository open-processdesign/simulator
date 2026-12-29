import type { Flowsheet, Stream } from "@/opd/types";
import type { SequenceReport } from "@/report/sequences";
import type { Candidate, Comparison, Problem, Reason } from "@/synthesis/comparison";

type Tree = string | [Tree, Tree];

function trees(ids: string[]): Tree[] {
  if (ids.length === 1) return [ids[0]];
  return ids.slice(1).flatMap((_, k) =>
    trees(ids.slice(0, k + 1)).flatMap((top) => trees(ids.slice(k + 1)).map((bottom): Tree => [top, bottom])),
  );
}

const leaves = (tree: Tree): string[] => typeof tree === "string" ? [tree] : tree.flatMap(leaves);
const components = [
  { id: "A", name: "Pentane", cas: "109-66-0" },
  { id: "B", name: "Hexane", cas: "110-54-3" },
  { id: "C", name: "Heptane", cas: "142-82-5" },
  { id: "D", name: "Octane", cas: "111-65-9" },
  { id: "E", name: "Nonane", cas: "111-84-2" },
  { id: "F", name: "Decane", cas: "124-18-5" },
];
const ids = components.map((c) => c.id);
const q = (value: number, unit: string) => ({ value, unit });
const problem: Problem = {
  components: ids, pressure: 2e5, reflux_ratio_factor: 1.2,
  feed: {
    vapor_fraction: q(0, "1"), pressure: q(2e5, "Pa"), molar_flow: q(100, "mol/s"),
    mole_fractions: Object.fromEntries(ids.map((id) => [id, 1 / ids.length])),
  },
  targets: ids.map((component) => ({ component, purity: 0.98, recovery: 0.98 })),
};
const outside: Reason = { code: "outside_rigorous_scope", params: {}, figures: [] };

function candidateOf(tree: Tree, k: number): Candidate {
  const columns: Candidate["columns"] = [];
  const products: Candidate["products"] = {};
  const layout: NonNullable<Flowsheet["layout"]> = { FEED: { x: 0, y: 0 } };
  const document: Flowsheet = {
    format: "opd-flowsheet", version: "0.1", name: "Synthetic six-component fixture", components,
    thermo: { package: "PR" }, units: [{ id: "FEED", type: "feed" }], streams: [], layout,
  };
  function visit(branch: Tree, from: Stream["from"], depth: number) {
    const leaf = typeof branch === "string";
    const unit = leaf ? `P-${branch}` : `T-${columns.length + 1}`;
    const stream = `S${document.streams.length + 1}`;
    document.streams.push({ id: stream, from, to: { unit, port: "in" }, ...(depth === 1 ? { state: problem.feed } : {}) });
    layout[unit] = { x: depth * 200, y: ids.indexOf(leaves(branch)[0]) * 210 };
    if (leaf) {
      products[branch] = stream;
      document.units.push({ id: unit, type: "product" });
      return;
    }
    const [top, bottom] = branch;
    const distillate = leaves(top), bottoms = leaves(bottom);
    columns.push({ unit, distillate, bottoms });
    document.units.push({
      id: unit, type: "shortcut_column",
      options: { light_key: distillate.at(-1), heavy_key: bottoms[0] },
      specs: { lk_recovery: q(0.98, "1"), hk_recovery: q(0.98, "1"), reflux_ratio_factor: q(1.2, "1"), pressure: q(2e5, "Pa") },
    });
    visit(top, { unit, port: "distillate" }, depth + 1);
    visit(bottom, { unit, port: "bottoms" }, depth + 1);
  }
  visit(tree, { unit: "FEED", port: "out" }, 1);
  return {
    id: `SEQ-${k + 1}`, structure: columns.map((c) => `${c.distillate.join("")}/${c.bottoms.join("")}`).join(", "),
    columns, products, document, validation: "not_validated",
    screening: { status: "not_run", reasons: [], figures: [] },
    rigorous: { status: "not_solved", reasons: [outside], figures: [], products: [] },
    cost: { status: "not_run", reasons: [], figures: [] },
    verdict: k === 41 ? { status: "rejected", reasons: [] } : { status: "undecided", reasons: [outside] },
  };
}

/** Synthetic UI fixture. Its topology, verdicts and inputs are test data. It has no calculated figures. */
const comparison: Comparison = { origin: "fixture", version: "0.1", problem, candidates: trees(ids).map(candidateOf), halted: [] };
const report: SequenceReport = {
  origin: "fixture", version: "0.1", validation: "not_validated",
  components: components.map(({ id, name }) => ({ id, name, letter: id })),
  notes: ["fixture", "not_validated"].map((code) => ({ code, params: {}, figures: [] })),
  halted: [], problem: [], basis: [], sources: [],
  candidates: comparison.candidates.map(({ id, structure, columns, verdict, rigorous }) => ({
    id, structure, status: verdict.status, reasons: verdict.reasons.map(({ code, params }) => ({ code, params, figures: [] })),
    columns: columns.map(({ unit, distillate, bottoms }) => ({ unit, light_key: distillate.at(-1)!, heavy_key: bottoms[0] })),
    evidence: verdict.status === "rejected" ? [] : [{ part: "rigorous", status: rigorous.status, reasons: [], figures: [] }],
  })),
};

export const sixComponents = { comparison, report };
