import uk from '../../../locales/uk.json';
import en from '../../../locales/en.json';

type Dict = { [key: string]: string | Dict };

const flatten = (dict: Dict, prefix = ''): Record<string, string> => {
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(dict)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') {
      out[path] = value;
    } else {
      Object.assign(out, flatten(value, path));
    }
  }
  return out;
};

const ukFlat = flatten(uk as Dict);
const enFlat = flatten(en as Dict);

const FORBIDDEN_LATIN = [
  /\bAI\b/i,
  /\bGPT\b/i,
  /\bClaude\b/i,
  /\bGemini\b/i,
  /\bLLM\b/i,
  /\bML\b/,
  /\bsmart\b/i,
  /\bmagic\b/i,
];

// Whole words only, Unicode-aware (in JS \b is ASCII-only, BUG-001). ШI covers a Latin I typed instead of І.
const FORBIDDEN_CYRILLIC_WORDS = [/(?<!\p{L})(ШІ|ШI|ІІ|ИИ)(?!\p{L})/iu];

const FORBIDDEN_PHRASES = [
  'штучний інтелект',
  'штучного інтелекту',
  'искусственный интеллект',
  'нейромереж',
  'нейросет',
  'машинне навчання',
  'розумн',
  'магія',
  'магия',
  'бот думає',
];

const EMOJI = /\p{Extended_Pictographic}/u;

const placeholders = (text: string): string[] =>
  (text.match(/\{\{\s*[\w.]+\s*\}\}/g) ?? []).map((p) => p.replace(/\s/g, '')).sort();

describe('i18n dictionaries', () => {
  it('uk and en have the same keys', () => {
    expect(Object.keys(ukFlat).sort()).toEqual(Object.keys(enFlat).sort());
  });

  it('no value is empty', () => {
    for (const [dict, name] of [
      [ukFlat, 'uk'],
      [enFlat, 'en'],
    ] as const) {
      for (const [key, value] of Object.entries(dict)) {
        expect({ lang: name, key, empty: value.trim() === '' }).toEqual({ lang: name, key, empty: false });
      }
    }
  });

  it('interpolation placeholders match between languages', () => {
    for (const key of Object.keys(ukFlat)) {
      expect({ key, placeholders: placeholders(enFlat[key]) }).toEqual({
        key,
        placeholders: placeholders(ukFlat[key]),
      });
    }
  });

  it('percent sign: non-breaking space in uk, none in en', () => {
    for (const [key, value] of Object.entries(ukFlat)) {
      // After a digit or a placeholder ("{{level}} %"): the number is filled in at run time.
      const bad = [...value.matchAll(/(\d|\}\})(\s?)%/g)].filter((m) => m[2] !== '\u00A0');
      expect({ key, bad: bad.map((m) => m[0]) }).toEqual({ key, bad: [] });
    }
    for (const [key, value] of Object.entries(enFlat)) {
      const bad = [...value.matchAll(/\d\s%/g)];
      expect({ key, bad: bad.map((m) => m[0]) }).toEqual({ key, bad: [] });
    }
  });

  it('no shouting: no "!" at all (Denis, 02_ДИЗАЙН.md section 8) and no words in capitals (acronyms of up to 3 letters, like ДБЖ or UPS, are fine)', () => {
    for (const [dict, name] of [
      [ukFlat, 'uk'],
      [enFlat, 'en'],
    ] as const) {
      for (const [key, value] of Object.entries(dict)) {
        const caps = [...value.matchAll(/(?<!\p{L})\p{Lu}{4,}(?!\p{L})/gu)].map((m) => m[0]);
        expect({ lang: name, key, exclamation: value.includes('!'), caps }).toEqual({
          lang: name,
          key,
          exclamation: false,
          caps: [],
        });
      }
    }
  });

  it('one kind of apostrophe in Ukrainian words', () => {
    // The texts use the plain apostrophe (зв'язок); mixing in ’ or ʼ looks broken next to it.
    for (const [key, value] of Object.entries(ukFlat)) {
      const mixed = [...value.matchAll(/\p{L}[’ʼ`]\p{L}/gu)].map((m) => m[0]);
      expect({ key, mixed }).toEqual({ key, mixed: [] });
    }
  });

  it('no emoji in any value', () => {
    for (const dict of [ukFlat, enFlat]) {
      for (const [key, value] of Object.entries(dict)) {
        expect({ key, hasEmoji: EMOJI.test(value) }).toEqual({ key, hasEmoji: false });
      }
    }
  });

  it('no em-dashes in any value (T-158)', () => {
    for (const dict of [ukFlat, enFlat]) {
      for (const [key, value] of Object.entries(dict)) {
        expect({ key, hasEmDash: value.includes('—') }).toEqual({ key, hasEmDash: false });
      }
    }
  });

  it('no AI-related wording from the product rules', () => {
    for (const dict of [ukFlat, enFlat]) {
      for (const [key, value] of Object.entries(dict)) {
        const latin = [...FORBIDDEN_LATIN, ...FORBIDDEN_CYRILLIC_WORDS]
          .filter((re) => re.test(value))
          .map(String);
        const phrases = FORBIDDEN_PHRASES.filter((p) => value.toLowerCase().includes(p.toLowerCase()));
        expect({ key, forbidden: [...latin, ...phrases] }).toEqual({ key, forbidden: [] });
      }
    }
  });
});
