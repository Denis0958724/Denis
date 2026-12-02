// Platform-neutral contract of the inference runtime. Implementations:
// engine.web.ts (onnxruntime-web loaded as static files from /ort/),
// engine.native.ts (onnxruntime-react-native, needs a development build),
// engine.ts (fallback for type checking and tests: reports itself unavailable).
import type { ModelEntry } from './types';

export interface TensorIn {
  data: Float32Array;
  dims: number[];
}

export interface TensorOut {
  data: Float32Array;
  dims: readonly number[];
}

export interface Session {
  run(feeds: Record<string, TensorIn>): Promise<Record<string, TensorOut>>;
}

export interface Runtime {
  available(): Promise<boolean>;
  load(entry: ModelEntry): Promise<Session>;
}

export class RuntimeUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'RuntimeUnavailableError';
  }
}
