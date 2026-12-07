// Regression guard for Denis's anti-slop redesign (T-158 / T-159 / T-161):
// ensures dropped visual patterns (shadows, pure white surfaces, soft rounded corners,
// left-side accent stripes, raw OS ActivityIndicator, checkmark bullets) do not creep back.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

import { darkColors, lightColors, radius } from '../tokens';

const SRC = join(__dirname, '..', '..');

function walkSources(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) {
      if (name === '__tests__') continue;
      out.push(...walkSources(full));
    } else if (/\.tsx?$/.test(name)) {
      out.push(full);
    }
  }
  return out;
}

describe('anti-slop visual guard (T-161)', () => {
  const files = walkSources(SRC);

  it('uses sharp 0 px architectural corners for sm, card, and block', () => {
    expect(radius.sm).toBe(0);
    expect(radius.card).toBe(0);
    expect(radius.block).toBe(0);
  });

  it('has no pure white (#ffffff) in light or dark theme palettes', () => {
    const lightWhite = Object.entries(lightColors).filter(([, hex]) => hex.toLowerCase() === '#ffffff');
    const darkWhite = Object.entries(darkColors).filter(([, hex]) => hex.toLowerCase() === '#ffffff');
    expect(lightWhite).toEqual([]);
    expect(darkWhite).toEqual([]);
  });

  it('has no drop shadows or elevation anywhere in app/src', () => {
    const offenders: string[] = [];
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      if (/\b(boxShadow|shadowColor|shadowOpacity|shadowRadius|elevation)\b/.test(text)) {
        offenders.push(relative(SRC, file));
      }
    }
    expect(offenders).toEqual([]);
  });

  it('has no colored left-side accent stripes (borderLeftWidth / accentLeft)', () => {
    const offenders: string[] = [];
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      if (/\b(borderLeftWidth|borderLeftColor|accentLeft)\b/.test(text)) {
        offenders.push(relative(SRC, file));
      }
    }
    expect(offenders).toEqual([]);
  });

  it('uses geometric Spinner instead of raw ActivityIndicator', () => {
    const allowed = new Set([['components', 'ui', 'Spinner.tsx'].join(sep)]);
    const offenders: string[] = [];
    for (const file of files) {
      const rel = relative(SRC, file);
      if (allowed.has(rel)) continue;
      const text = readFileSync(file, 'utf8');
      if (/\bActivityIndicator\b/.test(text)) {
        offenders.push(rel);
      }
    }
    expect(offenders).toEqual([]);
  });

  it('has no checkmark bullet glyphs (✓, ✔, ☑) in app/src', () => {
    const offenders: string[] = [];
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      if (/[✓✔☑]/.test(text)) {
        offenders.push(relative(SRC, file));
      }
    }
    expect(offenders).toEqual([]);
  });
});
