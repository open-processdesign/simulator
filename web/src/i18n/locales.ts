import baseEn from "@locales/en.json";
import baseTr from "@locales/tr.json";
import tools from "@locales/tools.json";
import { withPairs, type Pairs } from "./pairs";

export { withPairs, type Pair, type Pairs } from "./pairs";

/** Both languages at once, for the tests; the app loads one (index.ts). */
export const en = withPairs(baseEn, tools as unknown as Pairs, 0) as typeof baseEn;
export const tr = withPairs(baseTr, tools as unknown as Pairs, 1) as typeof baseTr;
export const LOCALES = { en, tr };
