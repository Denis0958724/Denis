import { parseLangQuery } from '../urlLanguage';

describe('parseLangQuery', () => {
  it('reads a supported language from the query string', () => {
    expect(parseLangQuery('?lang=en')).toBe('en');
    expect(parseLangQuery('?demo=1&lang=en')).toBe('en');
    expect(parseLangQuery('lang=uk')).toBe('uk');
    expect(parseLangQuery('?lang=EN')).toBe('en');
  });

  it('ignores a missing or unsupported language', () => {
    expect(parseLangQuery(undefined)).toBeNull();
    expect(parseLangQuery('')).toBeNull();
    expect(parseLangQuery('?demo=1')).toBeNull();
    expect(parseLangQuery('?lang=')).toBeNull();
    expect(parseLangQuery('?lang=de')).toBeNull();
    expect(parseLangQuery('?lang=ru')).toBeNull();
  });
});
