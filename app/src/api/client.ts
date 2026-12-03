import { API_URL, REQUEST_TIMEOUT_MS } from '@/config';

import type {
  ApiErrorBody,
  OutageReportRequest,
  OutageStatusResponse,
  PushSubscribeRequest,
  PushUnsubscribeRequest,
  RegionsResponse,
  ScheduleResponse,
  VapidKeyResponse,
} from './types';

/** The server answered with an error body ({"error": {code, message}}) or a non-2xx status. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/** No answer at all: no network, DNS failure, timeout. */
export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'NetworkError';
  }
}

type Params = Record<string, string | number | undefined | null>;

export function buildUrl(base: string, path: string, params?: Params): string {
  const qs = Object.entries(params ?? {})
    .filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join('&');
  return `${base}${path}${qs ? `?${qs}` : ''}`;
}

export async function parseError(res: Response): Promise<ApiError> {
  let code = `http_${res.status}`;
  let message = res.statusText || code;
  try {
    const body = (await res.json()) as Partial<ApiErrorBody>;
    if (body?.error?.code) code = body.error.code;
    if (body?.error?.message) message = body.error.message;
  } catch {
    // body is not JSON
  }
  return new ApiError(res.status, code, message);
}

export async function apiGet<T>(path: string, params?: Params, fetchImpl: typeof fetch = fetch): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetchImpl(buildUrl(`${API_URL}/v1`, path, params), {
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });
  } catch (e) {
    throw new NetworkError(e instanceof Error ? e.message : String(e));
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as T;
}

export async function apiSend<T = void>(
  method: 'POST' | 'DELETE',
  path: string,
  body: unknown,
  fetchImpl: typeof fetch = fetch,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetchImpl(buildUrl(`${API_URL}/v1`, path), {
      method,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (e) {
    throw new NetworkError(e instanceof Error ? e.message : String(e));
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  regions: () => apiGet<RegionsResponse>('/regions'),
  schedule: (q: { region: string; queue: string; provider?: string | null; from?: string; days?: number }) =>
    apiGet<ScheduleResponse>('/schedule', {
      region: q.region,
      queue: q.queue,
      provider: q.provider,
      from: q.from,
      days: q.days ?? 2,
    }),
  outageStatus: (q: { region: string; queue: string; provider?: string | null }) =>
    apiGet<OutageStatusResponse>('/outage/status', q),
  reportOutage: (body: OutageReportRequest) => apiSend<void>('POST', '/outage/report', body),
  vapidKey: () => apiGet<VapidKeyResponse>('/push/vapid-key'),
  subscribePush: (body: PushSubscribeRequest) => apiSend<void>('POST', '/push/subscribe', body),
  unsubscribePush: (body: PushUnsubscribeRequest) => apiSend<void>('DELETE', '/push/subscribe', body),
};
