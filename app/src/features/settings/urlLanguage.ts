import type { Language } from './store';

const URL_LANGUAGES: readonly Language[] = ['uk', 'en'];

/**
 * Reads `?lang=en` / `?lang=uk` from a query string. Anything else (missing, empty,
 * an unsupported code) returns null so the saved language stays as it is.
 */
export function parseLangQuery(search: string | null | undefined): Language | null {
  if (!search) return null;
  try {
    const query = search.startsWith('?') ? search.slice(1) : search;
    const value = new URLSearchParams(query).get('lang')?.trim().toLowerCase();
    return URL_LANGUAGES.find((lang) => lang === value) ?? null;
  } catch {
    return null;
  }
}

/** The language a shared link asks for on web, e.g. `https://svitlo-planer.pages.dev/?demo=1&lang=en`. */
export function languageFromUrl(): Language | null {
  if (typeof window === 'undefined' || !window.location) return null;
  return parseLangQuery(window.location.search);
}
