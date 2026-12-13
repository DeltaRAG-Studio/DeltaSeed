/** Minimal bilingual copy for strings that are not part of the shared message catalogue. */
export function localize(locale: string, zh: string, en: string): string {
  return locale.startsWith("zh") ? zh : en;
}
