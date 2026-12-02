// Copies the inference runtime and the trained models into app/public/ for the web build.
// app/public/ort/    <- node_modules/onnxruntime-web/dist (IIFE loader, wasm glue, wasm binary)
// app/public/models/ <- ml/models/*.onnx listed in app/src/ml/models.json
// Both folders are generated (see app/.gitignore). Runs automatically before `web` and `build:web`.
import { copyFileSync, existsSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const appDir = join(dirname(fileURLToPath(import.meta.url)), '..');
const ortSrc = join(appDir, 'node_modules', 'onnxruntime-web', 'dist');
const ortDst = join(appDir, 'public', 'ort');
const modelsSrc = join(appDir, '..', 'ml', 'models');
const modelsDst = join(appDir, 'public', 'models');

mkdirSync(ortDst, { recursive: true });
mkdirSync(modelsDst, { recursive: true });

for (const f of ['ort.wasm.min.js', 'ort-wasm-simd-threaded.mjs', 'ort-wasm-simd-threaded.wasm']) {
  copyFileSync(join(ortSrc, f), join(ortDst, f));
}

const registry = JSON.parse(readFileSync(join(appDir, 'src', 'ml', 'models.json'), 'utf8'));
let copied = 0;
for (const m of registry.models) {
  const src = join(modelsSrc, m.file);
  if (!existsSync(src)) {
    console.warn(`copy-ml-assets: missing ${m.file}, recognition for ${m.name} will fall back to manual input`);
    continue;
  }
  copyFileSync(src, join(modelsDst, m.file));
  copied += 1;
}
console.log(`copy-ml-assets: runtime ok, ${copied} model(s) copied`);
