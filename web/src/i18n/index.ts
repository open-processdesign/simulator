import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import TEXTS from "virtual:texts/all";
import { LANGUAGES, type Language } from "./languages";
import { isolated, isRtl, setPageLanguage } from "./scripts";

export { LANGUAGES, type Language } from "./languages";

const STORAGE_KEY = "opd.language";

function storedLanguage(): Language | null {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return (LANGUAGES as readonly string[]).includes(value ?? "") ? (value as Language) : null;
  } catch {
    return null;
  }
}

export function rememberLanguage(lng: Language): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, lng);
  } catch {
    // Storage can be unavailable (private mode, sandboxed frames); the choice then lasts for the visit.
  }
}

/** Ready when the texts of the visitor's language are here. Another language is loaded when it is chosen. */
export const languageReady = i18n.use(initReactI18next).use({
  type: "backend" as const,
  init: () => {},
  read: (lng: string, _: string, done: (error: Error | null, data: Record<string, unknown> | null) => void) => {
    TEXTS[lng as Language]().then((m) => done(null, m.default), (error: Error) => done(error, null));
  },
}).init({
  lng: storedLanguage() ?? "en",
  // No fallback, which would load a second language: every file of texts is complete when the site is built (further.ts).
  fallbackLng: false,
  load: "currentOnly", // not "pt" beside "pt-BR"
  partialBundledLanguages: true,
  // Values keep their own direction in a text from right to left (T1449).
  interpolation: { escape: (value) => (isRtl(i18n.language) ? isolated(value) : value) },
});

i18n.on("languageChanged", (lng) => setPageLanguage(lng));
setPageLanguage(i18n.language);

export default i18n;
