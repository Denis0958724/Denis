// One shared request for the schedule-photo import (T-089a): explicit user action only, the photo
// goes to our server only for recognition and is not stored there.
import { NetworkError, parseError } from '@/api/client';
import { API_URL } from '@/config';

import { normalizePhotoResult, type PhotoParseResult } from './photoSchedule';

/** Model 3 runs on the server and can take a few seconds on a big photo. */
export const SCHEDULE_PHOTO_TIMEOUT_MS = 60_000;

export interface SchedulePhotoAnswer {
  result: PhotoParseResult;
  /** Server answer time, ISO; shown next to the preview for freshness honesty. */
  updatedAt: string | null;
}

export async function postSchedulePhoto(
  form: FormData,
  fetchImpl: typeof fetch = fetch,
): Promise<SchedulePhotoAnswer> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), SCHEDULE_PHOTO_TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetchImpl(`${API_URL}/v1/infer/schedule-image`, {
      method: 'POST',
      headers: { Accept: 'application/json' },
      body: form,
      signal: controller.signal,
    });
  } catch (e) {
    throw new NetworkError(e instanceof Error ? e.message : String(e));
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) throw await parseError(res);
  const body = (await res.json()) as { result?: unknown; updated_at?: unknown };
  return {
    result: normalizePhotoResult(body?.result ?? body),
    updatedAt: typeof body?.updated_at === 'string' ? body.updated_at : null,
  };
}
