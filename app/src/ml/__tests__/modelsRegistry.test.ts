// The client registry (app/src/ml/models.json) must stay in sync with the real model files
// in ml/models: same files, same hashes, shapes the client code can actually run. A stale
// registry would make the app download a model it cannot use or miss an exported one.
import { existsSync, readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';

import registry from '../models.json';
import type { ModelEntry } from '../types';

const mlModels = join(__dirname, '..', '..', '..', '..', 'ml', 'models');

describe('app model registry vs ml/models', () => {
  const entries = registry.models as ModelEntry[];

  test('lists the exported vision models', () => {
    expect(entries.map((m) => m.name).sort()).toEqual(['charge_led', 'device_type', 'digits']);
  });

  test.each(entries.map((m) => [m.name, m] as const))('%s: file exists and hash matches', (_name, m) => {
    const path = join(mlModels, m.file);
    expect(existsSync(path)).toBe(true);
    const data = readFileSync(path);
    expect(createHash('sha256').update(data).digest('hex')).toBe(m.sha256);
    expect(data.length).toBe(m.size_bytes);
  });

  test('every entry has the fields the client reads', () => {
    for (const m of entries) {
      expect(m.version).toBeTruthy();
      expect(m.precision).toBeTruthy();
      expect(m.input.name).toBeTruthy();
      expect(m.input.shape).toHaveLength(4);
      expect(m.output.name).toBeTruthy();
    }
    const device = entries.find((m) => m.name === 'device_type')!;
    expect(device.threshold).toBeGreaterThan(0);
    expect(device.output.classes).toHaveLength(10);
    const digits = entries.find((m) => m.name === 'digits')!;
    expect(digits.output.charset).toBe('0123456789%.:-');
  });

  test('the letterbox sizes the client reads match the models', () => {
    const leds = entries.find((m) => m.name === 'charge_led')!;
    const [, , h, w] = leds.input.shape;
    expect([h, w]).toEqual([80, 240]);
    const digits = entries.find((m) => m.name === 'digits')!;
    expect(digits.input.shape.slice(2)).toEqual([64, 192]);
  });
});
