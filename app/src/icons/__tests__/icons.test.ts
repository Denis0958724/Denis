import { existsSync, statSync } from 'node:fs';
import { join } from 'node:path';

import { deviceIcon, type IconName } from '../Icon';
import { glyphs } from '../glyphs';

const REQUIRED_ICONS: IconName[] = [
  'tab-today',
  'tab-schedule',
  'tab-devices',
  'tab-settings',
  'camera',
  'power-on',
  'power-off',
  'device-powerbank',
  'device-station',
  'device-laptop',
  'device-smartphone',
  'device-tablet',
  'device-router',
  'device-ups',
  'device-lamp',
  'device-battery',
  'device-other',
  'bell',
  'alert',
];

const APP_ROOT = join(__dirname, '..', '..', '..');

describe('icons', () => {
  it('contains exact required icon set from design guide section 5', () => {
    expect(Object.keys(glyphs).sort()).toEqual([...REQUIRED_ICONS].sort());
  });

  it('maps every device kind to a valid glyph', () => {
    for (const iconName of Object.values(deviceIcon)) {
      expect(glyphs[iconName]).toBeDefined();
      expect(glyphs[iconName].length).toBeGreaterThan(0);
    }
  });

  it('has no zero-length h0/v0 dot paths that fail on Android react-native-svg', () => {
    for (const [name, parts] of Object.entries(glyphs)) {
      for (const part of parts) {
        if (part.t === 'path') {
          expect({ name, d: part.d, hasZeroLen: /[hv]0(?![.\d])/i.test(part.d) }).toEqual({
            name,
            d: part.d,
            hasZeroLen: false,
          });
        }
      }
    }
  });

  it('has all native and PWA app icon PNG assets generated', () => {
    const requiredAssets = [
      'assets/icon.png',
      'assets/android-icon-foreground.png',
      'assets/android-icon-background.png',
      'assets/android-icon-monochrome.png',
      'assets/splash-icon.png',
      'assets/favicon.png',
      'public/icons/icon-192.png',
      'public/icons/icon-512.png',
      'public/icons/icon-512-maskable.png',
      'public/icons/apple-touch-icon.png',
    ];
    for (const rel of requiredAssets) {
      const full = join(APP_ROOT, rel);
      expect({ rel, exists: existsSync(full) }).toEqual({ rel, exists: true });
      expect(statSync(full).size).toBeGreaterThan(500);
    }
  });
});
