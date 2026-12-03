// Shared part of the server fallback: the HTTP call and the response mapping. The platform
// files (serverFallback.native.ts, serverFallback.web.ts) only build the FormData.
// The fallback is never called automatically: the photo leaves the device only when the user
// presses the explicit server recognition button (chat OBJECT claude-j2f6, 2026-12-03 20:34).
import { API_URL, REQUEST_TIMEOUT_MS } from '@/config';

import type { ChargeReading, DeviceGuess } from './types';

/** The server answered with an error body or a non-2xx status (server/infer.py). */
export class ServerInferError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ServerInferError';
  }
}

export type InferKind = 'device' | 'charge';

/** What POST /v1/infer/<kind> returns: the same shape as the on-device models (CONTRACTS 5). */
export type InferResult<K extends InferKind> = K extends 'device' ? DeviceGuess | null : ChargeReading | null;

/** POST the prepared form to /v1/infer/<kind> and unwrap {"result": ... | null}. */
export async function postInfer<K extends InferKind>(
  kind: K,
  form: FormData,
  fetchImpl: typeof fetch = fetch,
): Promise<InferResult<K>> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetchImpl(`${API_URL}/v1/infer/${kind}`, { method: 'POST', body: form, signal: controller.signal });
  } catch (e) {
    throw new ServerInferError(0, 'network_error', e instanceof Error ? e.message : String(e));
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let code = `http_${res.status}`;
    let message = res.statusText || code;
    try {
      const body = (await res.json()) as { error?: { code?: string; message?: string } };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // body is not JSON
    }
    throw new ServerInferError(res.status, code, message);
  }
  const body = (await res.json()) as { result?: InferResult<K> };
  return body.result ?? null;
}
