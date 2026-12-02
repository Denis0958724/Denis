import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import vm from 'node:vm';

import { lightColors } from '@/theme/tokens';

const APP_ROOT = join(__dirname, '..', '..', '..');
const PUBLIC_DIR = join(APP_ROOT, 'public');

const FORBIDDEN = [
  /\bai\b/i,
  /(?<![\p{L}\p{N}])ш[іi](?![\p{L}\p{N}])/iu,
  /(?<![\p{L}\p{N}])ии(?![\p{L}\p{N}])/iu,
  /штучн\S* інтелект/i,
  /нейро/i,
  /розумн/i,
  /\bsmart\b/i,
  /магі/i,
  /magic/i,
];

const EMOJI = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u;

describe('PWA assets', () => {
  it('manifest.webmanifest is valid, uses token colors, and references existing icons', () => {
    const raw = readFileSync(join(PUBLIC_DIR, 'manifest.webmanifest'), 'utf8');
    const manifest = JSON.parse(raw) as {
      name: string;
      short_name: string;
      description: string;
      lang: string;
      start_url: string;
      display: string;
      background_color: string;
      theme_color: string;
      icons: { src: string; sizes: string; type: string; purpose?: string }[];
    };

    expect(manifest.lang).toBe('uk');
    expect(manifest.start_url).toBe('/');
    expect(manifest.display).toBe('standalone');
    expect(manifest.background_color).toBe(lightColors.bg);
    expect(manifest.theme_color).toBe(lightColors.primary);

    for (const field of [manifest.name, manifest.short_name, manifest.description]) {
      expect(EMOJI.test(field)).toBe(false);
      for (const re of FORBIDDEN) {
        expect(re.test(field)).toBe(false);
      }
    }

    const purposes = manifest.icons.map((i) => `${i.sizes}:${i.purpose ?? 'any'}`);
    expect(purposes).toContain('192x192:any');
    expect(purposes).toContain('512x512:any');
    expect(purposes).toContain('512x512:maskable');

    for (const icon of manifest.icons) {
      const iconPath = join(PUBLIC_DIR, icon.src.replace(/^\//, ''));
      expect({ src: icon.src, exists: existsSync(iconPath) }).toEqual({ src: icon.src, exists: true });
    }
  });

  it('index.html includes manifest, apple-touch-icon, focus-visible, reduced-motion, and sw registration', () => {
    const html = readFileSync(join(PUBLIC_DIR, 'index.html'), 'utf8');
    expect(html).toContain('<html lang="uk">');
    expect(html).toContain('rel="manifest" href="/manifest.webmanifest"');
    expect(html).toContain('rel="apple-touch-icon"');
    expect(html).toContain(':focus-visible');
    expect(html).toContain('prefers-reduced-motion: reduce');
    expect(html).toContain("register('/sw.js'");
    expect(EMOJI.test(html)).toBe(false);
    for (const re of FORBIDDEN) {
      expect(re.test(html)).toBe(false);
    }
  });

  it('sw.js parses as valid JS and wires shell, ML, and API offline strategies', () => {
    const swCode = readFileSync(join(PUBLIC_DIR, 'sw.js'), 'utf8');
    expect(() => new vm.Script(swCode, { filename: 'sw.js' })).not.toThrow();
    expect(swCode).toContain("addEventListener('install'");
    expect(swCode).toContain("addEventListener('activate'");
    expect(swCode).toContain("addEventListener('fetch'");
    expect(swCode).toContain('/ort/');
    expect(swCode).toContain('/models/');
    expect(swCode).toContain('/v1/');
    expect(swCode).toContain('CLEAR_DATA_CACHE');
    expect(EMOJI.test(swCode)).toBe(false);
  });
});
