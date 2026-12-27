import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import { LANGUAGES, type Language } from "./languages";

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

const TEXTS: Record<Language, () => Promise<{ default: Record<string, unknown> }>> = {
  en: () => import("virtual:texts/en"),
  tr: () => import("virtual:texts/tr"),
};

/** Ready when the texts of the visitor's language are here. The other language is loaded when it is chosen. */
export const languageReady = i18n.use(initReactI18next).use({
  type: "backend" as const,
  init: () => {},
  read: (lng: string, _: string, done: (error: Error | null, data: Record<string, unknown> | null) => void) => {
    TEXTS[lng as Language]().then((m) => done(null, m.default), (error: Error) => done(error, null));
  },
}).init({
  lng: storedLanguage() ?? "en",
  // No fallback: a test keeps the keys of both languages equal, and it would load both.
  fallbackLng: false,
  partialBundledLanguages: true,
  interpolation: { escapeValue: false },
});

i18n.on("languageChanged", (lng) => {
  document.documentElement.lang = lng;
});
document.documentElement.lang = i18n.language;

export default i18n;
