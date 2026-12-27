/** The languages of the app, in the order of the menu. Everything that goes through all languages, tests included, reads this list. */
export const LANGUAGES = ["en", "tr", "es", "pt-BR", "de", "fr", "it", "pl", "nl", "id", "hi", "zh-Hans", "ja", "ko", "ar"] as const;
export type Language = (typeof LANGUAGES)[number];

/**
 * English and Turkish are written with the app and stand side by side in `en.json`, `tr.json` and `tools.json`. Every other
 * language has one file, `web/locales/more/<id>.json`, and shows English where a text is missing (T1434).
 */
export const isFurther = (language: string) => language !== "en" && language !== "tr";

/** Name of each language in that language, for the menu; `note` until a person who knows the subject has read the texts. */
export const NAMES: Record<Language, { name: string; note?: string }> = {
  en: { name: "English" },
  tr: { name: "Türkçe" },
  es: { name: "Español", note: "traducción automática, sin revisar" },
  "pt-BR": { name: "Português (Brasil)", note: "tradução automática, não revisada" },
  de: { name: "Deutsch", note: "maschinell übersetzt, nicht geprüft" },
  fr: { name: "Français", note: "traduction automatique, non relue" },
  it: { name: "Italiano", note: "traduzione automatica, non revisionata" },
  pl: { name: "Polski", note: "tłumaczenie maszynowe, niesprawdzone" },
  nl: { name: "Nederlands", note: "machinevertaling, niet nagekeken" },
  id: { name: "Bahasa Indonesia", note: "terjemahan mesin, belum ditinjau" },
  hi: { name: "हिन्दी", note: "मशीनी अनुवाद, जाँचा नहीं गया" },
  "zh-Hans": { name: "简体中文", note: "机器翻译，未经审校" },
  ja: { name: "日本語", note: "機械翻訳、未校閲" },
  ko: { name: "한국어", note: "기계 번역, 검토 안 됨" },
  ar: { name: "العربية", note: "ترجمة آلية لم تُراجَع" },
};

/** Units and words in square brackets that a language writes in its own way. All others stay as they are in English. */
export const UNIT_WORDS: Partial<Record<Language, Record<string, string>>> = {
  tr: { h: "sa", min: "dk", rpm: "dev/dk", yr: "yıl", day: "gün", cat: "kat" },
};
