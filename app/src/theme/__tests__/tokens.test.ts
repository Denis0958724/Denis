import designTokens from '../../../../design/tokens.json';
import { resolveScheme } from '../scheme';
import { darkColors, lightColors, radius, space, type ColorTokens } from '../tokens';

function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}

function contrast(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

type Pair = [keyof ColorTokens, keyof ColorTokens, number];

const textPairs: Pair[] = [
  ['text', 'bg', 4.5],
  ['text', 'surface', 4.5],
  ['text', 'surface2', 4.5],
  ['text2', 'bg', 4.5],
  ['text2', 'surface', 4.5],
  ['text2', 'surface2', 4.5],
  ['text3', 'bg', 3],
  ['text3', 'surface', 3],
  ['onPrimary', 'primary', 4.5],
  ['text', 'powerOnSoft', 4.5],
  ['text', 'powerOffSoft', 4.5],
  ['text2', 'powerOnSoft', 4.5],
  ['text2', 'powerOffSoft', 4.5],
  ['text', 'dangerSoft', 4.5],
  ['text', 'warningSoft', 4.5],
  ['danger', 'dangerSoft', 3],
  ['primary', 'bg', 3],
  ['success', 'surface', 3],
  ['warning', 'surface', 3],
  ['danger', 'surface', 3],
  ['powerOff', 'bg', 3],
];

describe('color tokens', () => {
  it.each<[string, ColorTokens]>([
    ['light', lightColors],
    ['dark', darkColors],
  ])('%s theme meets WCAG AA for text and key graphics', (_name, colors) => {
    for (const [fg, bg, min] of textPairs) {
      expect({ pair: `${fg}/${bg}`, ok: contrast(colors[fg], colors[bg]) >= min }).toEqual({
        pair: `${fg}/${bg}`,
        ok: true,
      });
    }
  });

  it('power-on and power-off segments are distinguishable from each other', () => {
    expect(contrast(lightColors.powerOn, lightColors.powerOff)).toBeGreaterThanOrEqual(3);
    expect(contrast(darkColors.powerOn, darkColors.powerOff)).toBeGreaterThanOrEqual(1.4);
  });

  it('mirrors design/tokens.json', () => {
    expect(lightColors).toEqual(designTokens.color.light);
    expect(darkColors).toEqual(designTokens.color.dark);
    expect(Object.values(radius).sort((a, b) => a - b)).toEqual(
      Object.values(designTokens.radius).sort((a, b) => a - b),
    );
  });

  it('spacing is a multiple of 4', () => {
    for (const v of Object.values(space)) expect(v % 4).toBe(0);
  });

  it('avoids pure white surfaces and uses sharp 0 px architectural corners (T-158)', () => {
    expect(lightColors.bg.toUpperCase()).not.toBe('#FFFFFF');
    expect(lightColors.surface.toUpperCase()).not.toBe('#FFFFFF');
    expect(lightColors.onPrimary.toUpperCase()).not.toBe('#FFFFFF');
    expect(radius.sm).toBe(0);
    expect(radius.card).toBe(0);
    expect(radius.block).toBe(0);
  });
});

describe('resolveScheme', () => {
  const day = new Date(2026, 11, 5, 13, 0);
  const night = new Date(2026, 11, 5, 23, 0);
  const morning = new Date(2026, 11, 5, 6, 59);

  it('explicit modes win', () => {
    expect(resolveScheme('light', 'dark', night)).toBe('light');
    expect(resolveScheme('dark', 'light', day)).toBe('dark');
  });

  it('auto follows a dark system', () => {
    expect(resolveScheme('auto', 'dark', day)).toBe('dark');
  });

  it('auto is dark at night and light by day', () => {
    expect(resolveScheme('auto', 'light', day)).toBe('light');
    expect(resolveScheme('auto', 'light', night)).toBe('dark');
    expect(resolveScheme('auto', null, morning)).toBe('dark');
  });
});
