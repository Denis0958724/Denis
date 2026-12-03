import fs from 'node:fs';
import path from 'node:path';

const APP_ROOT = path.resolve(__dirname, '..', '..', '..');
const EMOJI_RE = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u;
const AI_WORD_RE = /\b(AI|ШІ|ИИ|нейро|neural|smart|розумн|умн)\b/i;

describe('mobile EAS and Expo configuration (T-067)', () => {
  const eas = JSON.parse(fs.readFileSync(path.join(APP_ROOT, 'eas.json'), 'utf8'));
  const appCfg = JSON.parse(fs.readFileSync(path.join(APP_ROOT, 'app.json'), 'utf8')).expo;
  const easIgnore = fs.readFileSync(path.join(APP_ROOT, '.easignore'), 'utf8');

  test('eas.json defines development, preview (APK), and production (AAB) profiles', () => {
    expect(eas.cli.appVersionSource).toBe('local');
    expect(eas.build.development.developmentClient).toBe(true);
    expect(eas.build.development.android.buildType).toBe('apk');
    expect(eas.build.preview.distribution).toBe('internal');
    expect(eas.build.preview.android.buildType).toBe('apk');
    expect(eas.build.preview.ios.simulator).toBe(true);
    expect(eas.build.production.android.buildType).toBe('app-bundle');
  });

  test('.easignore excludes heavy local/web-only artifacts from cloud upload', () => {
    for (const pattern of ['node_modules/', 'dist/', 'public/ort/', 'public/models/']) {
      expect(easIgnore).toContain(pattern);
    }
  });

  test('app.json has Android/iOS identifiers, versions, and clean permission copy', () => {
    expect(appCfg.android.package).toBe('ua.svitloplaner.app');
    expect(appCfg.android.versionCode).toBeGreaterThanOrEqual(1);
    expect(appCfg.ios.bundleIdentifier).toBe('ua.svitloplaner.app');
    expect(Number(appCfg.ios.buildNumber)).toBeGreaterThanOrEqual(1);

    const copy = [
      appCfg.name,
      appCfg.ios.infoPlist.NSCameraUsageDescription,
      appCfg.ios.infoPlist.NSPhotoLibraryUsageDescription,
    ].join('\n');
    expect(copy).not.toMatch(EMOJI_RE);
    expect(copy).not.toMatch(AI_WORD_RE);
  });
});
