// Browser runtime: onnxruntime-web is served as static files from /ort/ (copied from the npm
// package by ml/tools/sync_app_models.py) and loaded with a script tag. This keeps the wasm glue
// out of the Metro bundle and lets the service worker cache everything for offline use.
// Single-threaded wasm: no cross-origin isolation headers are required on static hosting.
import { RuntimeUnavailableError, type Runtime, type Session, type TensorIn, type TensorOut } from './runtimeTypes';
import type { ModelEntry } from './types';

type Ort = any;

const BASE = '';
let ortPromise: Promise<Ort> | null = null;
const sessions = new Map<string, Promise<Session>>();

function loadOrt(): Promise<Ort> {
  if (ortPromise) return ortPromise;
  ortPromise = new Promise<Ort>((resolve, reject) => {
    if (typeof document === 'undefined') {
      reject(new RuntimeUnavailableError('no document'));
      return;
    }
    const w = window as unknown as { ort?: Ort };
    const ready = (ort: Ort) => {
      ort.env.wasm.wasmPaths = `${BASE}/ort/`;
      ort.env.wasm.numThreads = 1;
      ort.env.logLevel = 'error';
      resolve(ort);
    };
    if (w.ort) {
      ready(w.ort);
      return;
    }
    const s = document.createElement('script');
    s.src = `${BASE}/ort/ort.wasm.min.js`;
    s.async = true;
    s.onload = () => (w.ort ? ready(w.ort) : reject(new RuntimeUnavailableError('ort global missing')));
    s.onerror = () => reject(new RuntimeUnavailableError('ort script failed to load'));
    document.head.appendChild(s);
  }).catch((e) => {
    ortPromise = null;
    throw e;
  });
  return ortPromise;
}

/**
 * The model URL carries its version from the registry (T-132). The service worker caches /models/*
 * cache-first, so a fixed URL would keep serving an old model to installed web apps after a release;
 * with the sha in the query a new model is a new address and is fetched once, then cached.
 */
export function modelUrl(entry: Pick<ModelEntry, 'file' | 'sha256'>): string {
  return `${BASE}/models/${entry.file}?v=${entry.sha256.slice(0, 12)}`;
}

/** sha256 of the bytes as hex, or null where Web Crypto is unavailable (plain http on a LAN address). */
export async function sha256Hex(bytes: Uint8Array<ArrayBuffer>): Promise<string | null> {
  const subtle = typeof crypto !== 'undefined' ? crypto.subtle : undefined;
  if (!subtle) return null;
  const digest = await subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

async function createSession(entry: ModelEntry): Promise<Session> {
  const ort = await loadOrt();
  const res = await fetch(modelUrl(entry));
  if (!res.ok) throw new RuntimeUnavailableError(`model ${entry.file}: HTTP ${res.status}`);
  const bytes = new Uint8Array(await res.arrayBuffer());
  // A stale or damaged file must not be used as if it were the released model: the app then falls
  // back to manual input instead of reading with the wrong weights.
  const actual = await sha256Hex(bytes);
  if (actual !== null && actual !== entry.sha256) {
    throw new RuntimeUnavailableError(`model ${entry.file}: sha256 ${actual.slice(0, 12)} != ${entry.sha256.slice(0, 12)}`);
  }
  const s = await ort.InferenceSession.create(bytes, {
    executionProviders: ['wasm'],
    graphOptimizationLevel: 'all',
  });
  return {
    async run(feeds: Record<string, TensorIn>) {
      const f: Record<string, Ort> = {};
      for (const [k, v] of Object.entries(feeds)) f[k] = new ort.Tensor('float32', v.data, v.dims);
      const out = await s.run(f);
      const r: Record<string, TensorOut> = {};
      for (const [k, v] of Object.entries(out)) {
        const t = v as { data: Float32Array; dims: readonly number[] };
        r[k] = { data: t.data, dims: t.dims };
      }
      return r;
    },
  };
}

export const runtime: Runtime = {
  async available() {
    try {
      await loadOrt();
      return true;
    } catch {
      return false;
    }
  },
  load(entry: ModelEntry) {
    const key = `${entry.name}@${entry.sha256}`;
    let p = sessions.get(key);
    if (!p) {
      p = createSession(entry).catch((e) => {
        sessions.delete(key);
        throw e;
      });
      sessions.set(key, p);
    }
    return p;
  },
};
