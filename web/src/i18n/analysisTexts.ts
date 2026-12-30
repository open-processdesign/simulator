import URLS from "virtual:texts/analysis";
import i18n, { type Language } from "./index";

const loads = new Map<Language, { ready: Promise<void>; failed: boolean }>();

export function analysisTexts(language: Language) {
  const previous = loads.get(language);
  if (previous) return previous.ready;
  const ready = fetch(URLS[language]).then(async (response) => {
    if (!response.ok) throw new Error(`Analysis texts for ${language}: HTTP ${response.status}`);
    const texts = await response.json();
    if (!texts?.analysis || typeof texts.analysis !== "object" || Array.isArray(texts.analysis)) {
      throw new Error(`Invalid Analysis texts for ${language}`);
    }
    i18n.addResourceBundle(language, "translation", texts, true, true);
  }).catch((error: unknown) => {
    load.failed = true;
    throw error;
  });
  const load = { ready, failed: false };
  loads.set(language, load);
  // The code and texts start together. React can still be waiting for the code when the texts fail.
  void ready.catch(() => {});
  return ready;
}

/** Ahead of the page. Only a download that the page did not ask for is forgotten when it fails, so that opening the page tries again. */
export async function prefetchAnalysisTexts(language: Language) {
  if (loads.has(language)) return;
  await analysisTexts(language).catch(() => loads.delete(language));
}

/** Retain the rejection until the error boundary offers a retry. Fetch can retry the same asset URL. */
export function retryAnalysisTexts() {
  const language = i18n.language as Language;
  if (loads.get(language)?.failed) loads.delete(language);
}
