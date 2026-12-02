import { createInstance } from 'i18next';
import { initReactI18next } from 'react-i18next';

import en from '../../locales/en.json';
import uk from '../../locales/uk.json';

export const resources = {
  uk: { translation: uk },
  en: { translation: en },
} as const;

export const supportedLanguages = ['uk', 'en'] as const;

const i18n = createInstance();

i18n.use(initReactI18next).init({
  resources,
  lng: 'uk',
  fallbackLng: 'uk',
  supportedLngs: supportedLanguages,
  interpolation: { escapeValue: false },
  returnNull: false,
});

export default i18n;
