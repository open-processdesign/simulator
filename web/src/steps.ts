/**
 * Main views (T104, D044): the flowsheet canvas is home; components, property method, results
 * and analysis (T143B) are tabs in the top bar, and Run is a button there. The order is the usual way through a case.
 */
export const STEPS = ["flowsheet", "components", "thermo", "results", "analysis"] as const;
export type Step = (typeof STEPS)[number];

/** Read the view from the URL hash (`#/flowsheet`); hash routing keeps GitHub Pages simple. */
export function stepFromHash(hash: string): Step {
  const value = hash.replace(/^#\/?/, "");
  return (STEPS as readonly string[]).includes(value) ? (value as Step) : "flowsheet";
}
