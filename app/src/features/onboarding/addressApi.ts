import { ApiError, NetworkError, parseError } from '@/api/client';
import { API_URL, REQUEST_TIMEOUT_MS } from '@/config';

export interface AddressItem {
  id: string;
  name: string;
}

export interface HouseItem {
  building_id: string;
  number: string;
}

export interface AddressGroupDay {
  date: string;
  queue: string;
}

export interface AddressGroupResponse {
  building_id: string;
  provider: string;
  days: AddressGroupDay[];
  updated_at: string;
}

async function apiPost<T>(path: string, body: Record<string, unknown>, fetchImpl: typeof fetch = fetch): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), Math.max(REQUEST_TIMEOUT_MS, 12_000));
  let res: Response;
  try {
    res = await fetchImpl(`${API_URL}/v1${path}`, {
      method: 'POST',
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
  return (await res.json()) as T;
}

export const addressApi = {
  cities: (params: { region: string; provider?: string | null; q: string }, fetchImpl?: typeof fetch) =>
    apiPost<{ cities: AddressItem[]; updated_at: string }>('/address/cities', params, fetchImpl),

  streets: (
    params: { region: string; provider?: string | null; q: string; city_id?: string | null },
    fetchImpl?: typeof fetch,
  ) => apiPost<{ streets: AddressItem[]; updated_at: string }>('/address/search', params, fetchImpl),

  houses: (
    params: { region: string; provider?: string | null; street_id: string; q?: string },
    fetchImpl?: typeof fetch,
  ) => apiPost<{ houses: HouseItem[]; updated_at: string }>('/address/houses', params, fetchImpl),

  group: (
    params: { region: string; provider?: string | null; building_id: string },
    fetchImpl?: typeof fetch,
  ) => apiPost<AddressGroupResponse>('/address/group', params, fetchImpl),
};

export function isAddressLookupError(err: unknown): boolean {
  if (err instanceof NetworkError) return true;
  if (err instanceof ApiError) {
    return err.status === 429 || err.status === 502 || err.status === 503;
  }
  return false;
}

export function addressErrorKey(
  err: unknown,
): 'onboarding.addressOffline' | 'onboarding.addressFailed' {
  if (err instanceof NetworkError) return 'onboarding.addressOffline';
  if (err instanceof ApiError && (err.status === 502 || err.status === 503)) {
    return 'onboarding.addressOffline';
  }
  return 'onboarding.addressFailed';
}
