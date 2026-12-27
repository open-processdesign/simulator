import postcss from "postcss";
import { describe, expect, it } from "vitest";
import { logicalSides } from "@/css/logical";
import { htmlPage, reportDocx } from "@/report/render";
import { LANGUAGES } from "./languages";
import { LOCALES } from "./locales";
import { flat } from "./check";
import { isolated, plain, scriptOf, scriptStyle, setPageLanguage } from "./scripts";

/** Scripts that the fonts of the app have. */
const COVERED = /[\p{Script=Latin}\p{Script=Greek}\p{Script=Cyrillic}\p{Script=Common}\p{Script=Inherited}]/u;

describe("fonts of other scripts (T1444)", () => {
  it.each(LANGUAGES)("%s has a font of its own exactly if its texts need one", (language) => {
    // The name of a language is written in its own script everywhere.
    const letters = [...Object.values(flat(LOCALES[language])).join("")].filter((c) => /\p{L}/u.test(c));
    expect(letters.filter((c) => !COVERED.test(c)).length > 1000).toBe(!!scriptOf(language));
  });

  it("names the font in the page and takes it away again", () => {
    const page = document.createElement("html");
    setPageLanguage("ja", page);
    expect([page.lang, page.dir, page.style.getPropertyValue("--opd-font-script")]).toEqual(["ja", "ltr", '"Noto Sans JP Variable"']);
    setPageLanguage("de", page);
    expect(page.style.getPropertyValue("--opd-font-script")).toBe("");
  });

  it("gives a printed page the font with whole addresses, and other languages nothing", () => {
    const rule = (family: string) => ({ cssText: `@font-face { font-family: "${family}"; src: url("./a.woff2") format("woff2"); }` });
    const sheet = { href: "https://site.example/app/assets/x.css", cssRules: [rule("Noto Sans SC Variable"), rule("Geist Variable")] } as unknown as CSSStyleSheet;
    const style = scriptStyle("zh-Hans", [sheet]);
    expect(style).toContain('url("https://site.example/app/assets/a.woff2")');
    expect(style).not.toContain("Geist");
    expect(style).toContain('Arial, "Noto Sans SC Variable"');
    expect(scriptStyle("fr", [sheet])).toBe("");
  });
});

const head = { title: "تقرير", subtitle: "", description: "", meta: [["التاريخ", "2026"]] as [string, string][], disclaimer: "تنبيه" };
const part = { title: "التيارات", blocks: [{ kind: "table" as const, table: { head: ["الكمية", "S1"], rows: [["درجة الحرارة", "−5.0"]] } }] };
const xml = async (lang: string) => {
  const { unzipSync, strFromU8 } = await import("fflate");
  const files = unzipSync(new Uint8Array(await (await reportDocx(head, [part], lang)).arrayBuffer()));
  return { text: strFromU8(files["word/document.xml"]), styles: strFromU8(files["word/styles.xml"]) };
};

describe("right to left (T1449)", () => {
  it("turns the sides of a style sheet into start and end, but not those of the canvas", () => {
    const css = ".a { margin-left: 1px; padding-right: 2px; text-align: left; float: right; left: 0; border-left-width: 3px; border-top-left-radius: 4px; color: red }";
    expect(postcss([logicalSides()]).process(css, { from: "x.css" }).css).toBe(
      ".a { margin-inline-start: 1px; padding-inline-end: 2px; text-align: start; float: inline-end; inset-inline-start: 0; border-inline-start-width: 3px; border-start-start-radius: 4px; color: red }");
    expect(postcss([logicalSides()]).process(css, { from: "/node_modules/@xyflow/react/dist/style.css" }).css).toBe(css);
  });

  it("keeps the direction of values in a text, and leaves no trace of that in a file", () => {
    expect(isolated("−5 °C")).toBe("\u2068−5 °C\u2069");
    expect(isolated("التيار")).toBe("التيار");
    expect(plain(`a ${isolated("−5 °C")}`)).toBe("a −5 °C");
  });

  it("prints from right to left, with numbers from left to right", () => {
    expect(htmlPage("t", "ar", "")).toContain('<html lang="ar" dir="rtl">');
    expect(htmlPage("t", "ar", "")).toMatch(/\.n, \.eq, \.fig svg \{ direction: ltr/);
    expect(htmlPage("t", "en", "")).toContain('dir="ltr"');
  });

  it("writes the Word file from right to left, and only for such a language", async () => {
    const ar = await xml("ar"), en = await xml("en");
    expect(ar.text).toContain("<w:bidiVisual/>");
    expect(ar.text).toMatch(/<w:rtl\/>.{0,80}درجة الحرارة/);
    expect(ar.text).not.toMatch(/<w:rtl\/>[^t]{0,40}<w:t[^>]*>−5\.0/);
    expect(en.text).not.toMatch(/<w:(rtl|bidi|bidiVisual)\/>/);
    expect((await xml("ja")).styles).toContain('w:eastAsia="Yu Gothic"');
  });
});
