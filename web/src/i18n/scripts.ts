/**
 * Fonts for the scripts that Geist does not have (T1444). A language loads its own when it is chosen, and of a large one only the
 * parts with the characters on the page (`unicode-range`). All are Noto Sans under the SIL Open Font License, like the other fonts.
 */
import type { Language } from "./languages";

interface Script {
  family: string;
  /** Rules `@font-face` of the font. */
  load: () => Promise<unknown>;
  /** Font for Word, which takes one of the computer: Windows and Word for Mac have these, others put their own in place. */
  word: { eastAsia: string } | { cs: string };
}

const SCRIPTS: Partial<Record<Language, Script>> = {
  hi: { family: "Noto Sans Devanagari Variable", load: () => import("@fontsource-variable/noto-sans-devanagari/index.css"), word: { cs: "Nirmala UI" } },
  "zh-Hans": { family: "Noto Sans SC Variable", load: () => import("@fontsource-variable/noto-sans-sc/index.css"), word: { eastAsia: "Microsoft YaHei" } },
  ja: { family: "Noto Sans JP Variable", load: () => import("@fontsource-variable/noto-sans-jp/index.css"), word: { eastAsia: "Yu Gothic" } },
  ko: { family: "Noto Sans KR Variable", load: () => import("@fontsource-variable/noto-sans-kr/index.css"), word: { eastAsia: "Malgun Gothic" } },
  ar: { family: "Noto Sans Arabic Variable", load: () => import("@fontsource-variable/noto-sans-arabic/index.css"), word: { cs: "Arial" } },
};

export const scriptOf = (language: string | undefined) => SCRIPTS[language as Language];

/** Right to left (T1449). */
export const isRtl = (language: string | undefined) => language === "ar";

/** A value with its own direction inside a text from right to left: "−5 °C" would be turned around between Arabic words. */
export const isolated = (value: string) => (/[0-9A-Za-z]/.test(value) ? `\u2068${value}\u2069` : value);
/** The same text for a file, where these two signs would only be in the way. */
export const plain = (text: string) => text.replace(/[\u2068\u2069]/g, "");

/** Makes the page ready for a language: its name, its direction and its font. */
export function setPageLanguage(language: string, page: HTMLElement = document.documentElement): void {
  page.lang = language;
  page.dir = isRtl(language) ? "rtl" : "ltr";
  const script = scriptOf(language);
  if (script) page.style.setProperty("--opd-font-script", `"${script.family}"`);
  else page.style.removeProperty("--opd-font-script");
  // Without a network the font of the device is used.
  void script?.load().catch(() => {});
}

/** Style for a page of its own, such as the one that is printed: the font of the script, with addresses that hold there. */
export function scriptStyle(language: string, sheets: Iterable<CSSStyleSheet> = document.styleSheets): string {
  const script = scriptOf(language);
  if (!script) return "";
  const faces: string[] = [];
  for (const sheet of sheets) {
    let rules: CSSRuleList;
    try { rules = sheet.cssRules; } catch { continue; } // a sheet from another site cannot be read
    for (const rule of rules) {
      if (!rule.cssText.startsWith("@font-face") || !rule.cssText.includes(script.family)) continue;
      faces.push(rule.cssText.replace(/url\("?([^")]+)"?\)/g, (_, url: string) => `url("${new URL(url, sheet.href ?? document.baseURI).href}")`));
    }
  }
  return `${faces.join("\n")}\nbody, .eq, .fig svg { font-family: Helvetica, Arial, "${script.family}", sans-serif; }`;
}
