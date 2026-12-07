// Acceptance check for the Cloudflare Pages release (N-22).
// Verifies that the live site serves the build whose model registry points at the expected
// device_type sha (crypto-safe: the app itself rejects a mismatched model) and that the
// served model bytes hash to the same sha. Run from the repository root:
//
//   node deploy/cloudflare/check-pages-release.mjs
//
// Defaults: https://svitlo-planer.pages.dev and the sha from ml/models/manifest.json
// (device_type). Exit code 0 = release is consistent, 1 = stale or mixed deployment.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const SITE = process.env.PAGES_URL || 'https://svitlo-planer.pages.dev';
const ROOT = path.resolve('.');
const manifestPath = path.join(ROOT, 'ml/models/manifest.json');
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const entry = (manifest.models || manifest).find?.((m) => m.name === 'device_type') || null;
const expected = process.env.EXPECTED_SHA || entry?.sha256 || null;
if (!expected) {
  console.error(`FAIL: cannot read device_type sha256 from ${manifestPath}`);
  process.exit(1);
}
const short = expected.slice(0, 12);

const results = [];
function record(name, ok, detail) {
  results.push({ name, ok, detail });
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}: ${detail}`);
}

async function fetchText(url) {
  const res = await fetch(url, { redirect: 'follow' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

try {
  const index = await fetchText(`${SITE}/`);
  record('index.html', index.includes('<div id="root">'), `${SITE}/`);

  const seen = new Set();
  const pending = [...index.matchAll(/(\/_expo\/static\/js\/web\/[A-Za-z0-9_.-]+\.js)/g)].map((m) => m[1]);
  const chunks = [];
  while (pending.length > 0 && seen.size < 200) {
    const rel = pending.pop();
    if (seen.has(rel)) continue;
    seen.add(rel);
    const text = await fetchText(`${SITE}${rel}`);
    chunks.push({ rel, text });
    for (const m of text.matchAll(/(\/_expo\/static\/js\/web\/[A-Za-z0-9_.-]+\.js)/g)) {
      if (!seen.has(m[1])) pending.push(m[1]);
    }
  }

  const registryChunk = chunks.find((c) => c.text.includes(short));
  record(
    'registry',
    Boolean(registryChunk),
    registryChunk ? `sha ${short} found in ${registryChunk.rel}` : `sha ${short} not found in ${chunks.length} chunks (stale build)`,
  );

  const modelRes = await fetch(`${SITE}/models/device_type.onnx`);
  const bytes = new Uint8Array(await modelRes.arrayBuffer());
  const served = createHash('sha256').update(bytes).digest('hex');
  record('model bytes', served === expected, `served ${served.slice(0, 12)}, expected ${short}, ${bytes.length} bytes`);
} catch (error) {
  record('fetch', false, String(error.message || error));
}

const failed = results.filter((r) => !r.ok);
console.log(failed.length === 0 ? 'PASS: live Pages release matches the expected build' : `FAIL: ${failed.length} check(s) failed - upload app/dist again`);
process.exit(failed.length === 0 ? 0 : 1);
