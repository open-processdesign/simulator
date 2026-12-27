/** The languages of the app, in the order of the menu. Everything that goes through all languages, tests included, reads this list. */
export const LANGUAGES = ["en", "tr"] as const;
export type Language = (typeof LANGUAGES)[number];

/** Units and words in square brackets that a language writes in its own way. All others stay as they are in English. */
export const UNIT_WORDS: Partial<Record<Language, Record<string, string>>> = {
  tr: { h: "sa", min: "dk", rpm: "dev/dk", yr: "yıl", day: "gün", cat: "kat" },
};
