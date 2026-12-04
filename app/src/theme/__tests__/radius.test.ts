// Denis's rule (02_ДИЗАЙН.md section 4, T-085): corners are at most 3 px everywhere; only what is
// round by meaning (charge lights, the slider knob) may use radius.round.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

import { MAX_RADIUS, radius } from '../tokens';

const SRC = join(__dirname, '..', '..');
/** Files allowed to use radius.round, each for a reason the guide names. */
const ROUND_ALLOWED = new Set([
  ['theme', 'tokens.ts'].join(sep), // where the token is defined
  ['features', 'devices', 'photo', 'ChargeSheet.tsx'].join(sep), // the charge lights
  ['components', 'ui', 'Slider.tsx'].join(sep), // the slider knob
]);

function sources(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      if (name === '__tests__' || name === 'icons') continue; // icon drawings are glyph geometry
      out.push(...sources(path));
    } else if (/\.tsx?$/.test(name)) {
      out.push(path);
    }
  }
  return out;
}

describe('corner radius (T-085)', () => {
  it('every token except round is at most 3 px', () => {
    for (const [name, value] of Object.entries(radius)) {
      if (name === 'round') continue;
      expect([name, value <= MAX_RADIUS]).toEqual([name, true]);
    }
    expect(MAX_RADIUS).toBe(3);
  });

  const files = sources(SRC);

  it('finds the app sources', () => {
    expect(files.length).toBeGreaterThan(50);
  });

  it('has no literal corner larger than 3 px', () => {
    const bad: string[] = [];
    for (const file of files) {
      const text = readFileSync(file, 'utf8');
      for (const m of text.matchAll(/(?:borderRadius|border\w+Radius|\brx|\bry)\s*[:=]\s*\{?\s*(\d+(?:\.\d+)?)/g)) {
        if (Number(m[1]) > MAX_RADIUS) bad.push(`${relative(SRC, file)}: ${m[0]}`);
      }
      // A half-size radius makes a pill or a circle out of anything.
      for (const m of text.matchAll(/borderRadius\s*:\s*[^,}\n]*\/\s*2/g)) {
        bad.push(`${relative(SRC, file)}: ${m[0]}`);
      }
    }
    expect(bad).toEqual([]);
  });

  it('uses radius.round only where something is round by meaning', () => {
    const offenders = files
      .filter((f) => readFileSync(f, 'utf8').includes('radius.round'))
      .map((f) => relative(SRC, f))
      .filter((f) => !ROUND_ALLOWED.has(f));
    expect(offenders).toEqual([]);
  });
});
