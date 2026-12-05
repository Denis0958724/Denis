import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { modelUrl, sha256Hex } from '../engine.web';
import registry from '../models.json';

// A released model must reach installed web apps: its URL changes with its sha (T-132).
describe('web model URL and integrity (T-132)', () => {
  it('puts the registry sha into the model URL, so a new model is a new address', () => {
    const digits = registry.models.find((m) => m.name === 'digits');
    if (!digits) throw new Error('digits model missing from the registry');
    expect(modelUrl(digits)).toBe(`/models/digits.onnx?v=${digits.sha256.slice(0, 12)}`);
    expect(modelUrl({ ...digits, sha256: 'cb462fd6aaf926f2c36323a18fe10ec06c159be23962c76ca69c4c324bf6a691' })).toBe(
      '/models/digits.onnx?v=cb462fd6aaf9',
    );
  });

  it('computes the sha256 the registry is checked against', async () => {
    const hex = await sha256Hex(new TextEncoder().encode('abc'));
    expect(hex).toBe('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  });

  it('every model file in ml/models matches the sha the web app will check', async () => {
    for (const m of registry.models) {
      const bytes = new Uint8Array(readFileSync(join(__dirname, '../../../../ml/models', m.file)));
      expect({ file: m.file, sha: await sha256Hex(bytes) }).toEqual({ file: m.file, sha: m.sha256 });
    }
  });

  it('the service worker uses the v2 ML cache and prunes older versions of a model', () => {
    const sw = readFileSync(join(__dirname, '../../../public/sw.js'), 'utf8');
    expect(sw).toContain("const ML_CACHE = 'svitlo-ml-v2'");
    expect(sw).toContain('pruneOtherVersions');
  });
});
