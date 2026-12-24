import type { Flowsheet, Quantity } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

export const REPOSITORY = "https://github.com/open-processdesign/simulator";
/** GitHub refuses longer addresses; a longer report is copied or attached. */
export const LONGEST_LINK = 7000;

export interface Report {
  kind: "wrong_result" | "error";
  /** What the user wrote. */
  text: string;
  expected?: string;
  item?: { id: string; type: string; quantity: string; value: Quantity };
  error?: string;
  engine?: string;
  method?: string;
  /** Only when the user ticks it. */
  flowsheet?: Flowsheet;
}

const quote = (text: string) => text.replace(/```/g, "'''");

/** Inputs of a flowsheet: no results, and no notes about cost or safety. */
export function inputsOf(doc: Flowsheet): Flowsheet {
  const { results: _r, economics: _e, safety: _s, ...inputs } = doc as Flowsheet & Record<string, unknown>;
  return inputs as Flowsheet;
}

/** The report as it will stand on GitHub. The headings are English, like the rest of the repository. */
export function reportText(r: Report): string {
  const { item } = r;
  const parts = [
    r.kind === "error" ? "### What happened" : "### What is wrong",
    r.text.trim() || "(please describe)",
    ...(item ? ["### Value", `\`${item.id}\` (${item.type}), ${item.quantity.replace(/_/g, " ")}: **${item.value.value} ${item.value.unit}**`] : []),
    ...(r.expected?.trim() ? ["### Expected value and where it comes from", r.expected.trim()] : []),
    ...(r.error ? ["### Error", "```\n" + quote(r.error).slice(0, 3000) + "\n```"] : []),
    "### Versions",
    [`- app ${__APP_VERSION__}`, ...(r.engine ? [`- engine ${r.engine}`] : []), ...(r.method ? [`- property method ${r.method}`] : [])].join("\n"),
    ...(r.flowsheet ? ["### Flowsheet (inputs only)", "```json\n" + quote(JSON.stringify(inputsOf(r.flowsheet))) + "\n```"] : []),
  ];
  return parts.join("\n\n") + "\n";
}

export function reportTitle(r: Report): string {
  if (r.kind === "error") return `Error: ${(r.error ?? r.text).split("\n")[0].slice(0, 100)}`;
  return r.item ? `Wrong result: ${r.item.type}, ${r.item.quantity.replace(/_/g, " ")}` : "Wrong result";
}

/** GitHub's own page for a new issue, filled in. Nothing is sent before the user presses the button there. */
export function issueLink(title: string, body: string): string | null {
  const url = `${REPOSITORY}/issues/new?${new URLSearchParams({ title, body })}`;
  return url.length <= LONGEST_LINK ? url : null;
}

/** Values of the last run that can be named in a report. */
export function reportable(doc: Flowsheet, results: RunResults | null): { id: string; type: string; values: Record<string, Quantity> }[] {
  if (!results) return [];
  const quantities = (o: object) => Object.fromEntries(Object.entries(o).filter(([, v]) => typeof (v as Quantity)?.value === "number")) as Record<string, Quantity>;
  return [
    ...Object.entries(results.units).map(([id, v]) => ({ id, type: doc.units.find((u) => u.id === id)?.type ?? "unit", values: quantities(v) })),
    ...Object.entries(results.streams).map(([id, s]) => ({ id, type: "stream",
      values: { ...quantities(s), ...Object.fromEntries(Object.entries(s.mole_fractions ?? {}).map(([c, x]) => [`mole_fraction_${c}`, { value: x, unit: "1" }])) } })),
  ].filter((i) => Object.keys(i.values).length);
}
