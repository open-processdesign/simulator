import type { Plugin } from "postcss";

const SIDES = { left: "start", right: "end" } as const;
const CORNERS: Record<string, string> = { "top-left": "start-start", "top-right": "start-end", "bottom-left": "end-start", "bottom-right": "end-end" };

/** `margin-left` as `margin-inline-start` and so on; undefined where a declaration has no side. */
export function logical(prop: string, value: string): { prop: string; value: string } | undefined {
  const side = (s: string) => SIDES[s as keyof typeof SIDES];
  let m: RegExpMatchArray | null;
  if (prop === "left" || prop === "right") return { prop: `inset-inline-${side(prop)}`, value };
  if ((m = prop.match(/^((?:scroll-)?(?:margin|padding)|border)-(left|right)(-(?:width|style|color))?$/))) return { prop: `${m[1]}-inline-${side(m[2])}${m[3] ?? ""}`, value };
  if ((m = prop.match(/^border-((?:top|bottom)-(?:left|right))-radius$/))) return { prop: `border-${CORNERS[m[1]]}-radius`, value };
  if ((prop === "text-align" || prop === "float" || prop === "clear") && (m = value.match(/^(left|right)$/))) return { prop, value: `${prop === "text-align" ? "" : "inline-"}${side(m[1])}` };
}

/**
 * Turns left and right of our style sheets into start and end (T1449). In a language from left to right that is the same, so
 * nobody has to write other class names. Sheets of packages, such as the one of the flowsheet canvas, stay as they are.
 */
export const logicalSides = (): Plugin => ({
  postcssPlugin: "opd-logical-sides",
  Declaration(decl) {
    if (decl.source?.input.file?.includes("node_modules/@xyflow")) return;
    const to = logical(decl.prop, decl.value);
    if (to) { decl.prop = to.prop; decl.value = to.value; }
  },
});
logicalSides.postcss = true;
