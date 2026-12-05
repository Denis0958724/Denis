// T-089a: the schedule-photo answer becomes local "photo" days; nothing is invented or silently kept.
import { ApiError, NetworkError } from '@/api/client';

import {
  buildPhotoDays,
  canonicalQueue,
  isPhotoDay,
  normalizePhotoResult,
  normalizeSlots,
  previewDays,
  selectUserQueueDays,
  summarizeSlots,
} from '../photoSchedule';
import { postSchedulePhoto } from '../serverPhotoShared';

const LOC = { region: 'kyiv-city', provider: 'dtek-kyiv', queue: '3.1' };
const NOW = '2026-12-05T10:00:00+02:00';

function serverAnswer(overrides: Record<string, unknown> = {}) {
  return {
    result: {
      date: '2026-12-05',
      days: [
        {
          date: '2026-12-05',
          status: 'schedule',
          kind: 'photo',
          queue: '3.1',
          slots: [
            { start: '00:00', end: '04:00', state: 'on' },
            { start: '04:00', end: '08:00', state: 'off' },
          ],
        },
      ],
      cell_confidence_min: 0.8,
      notes: ['date_from_text=05.12.2026', 'cards=12'],
      region: null,
      provider: null,
    },
    updated_at: '2026-12-05T10:00:01+02:00',
    ...overrides,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    json: async () => body,
  } as Response;
}

describe('schedule photo parsing (T-089a)', () => {
  test('normalizeSlots drops malformed slots and sorts the rest', () => {
    expect(
      normalizeSlots([
        { start: '18:00', end: '24:00', state: 'on' },
        { start: 'bad', end: '10:00', state: 'off' },
        { start: '10:00', end: '10:00', state: 'off' },
        { start: '04:00', end: '08:00', state: 'maybe' },
        { start: '04:00', end: '08:00', state: 'nope' },
      ]),
    ).toEqual([
      { start: '04:00', end: '08:00', state: 'maybe' },
      { start: '18:00', end: '24:00', state: 'on' },
    ]);
  });

  test('normalizePhotoResult keeps notes, confidence and nullable date/region', () => {
    const result = normalizePhotoResult(serverAnswer().result);
    expect(result.date).toBe('2026-12-05');
    expect(result.days).toHaveLength(1);
    expect(result.cellConfidenceMin).toBe(0.8);
    expect(result.notes).toEqual(['date_from_text=05.12.2026', 'cards=12']);
    expect(result.region).toBeNull();
    expect(result.provider).toBeNull();
  });

  test('a day without a readable date or with no valid slots is dropped', () => {
    const result = normalizePhotoResult({
      days: [
        { date: 'not-a-date', slots: [{ start: '00:00', end: '04:00', state: 'on' }] },
        { date: '2026-12-06', slots: [{ start: 'x', end: 'y', state: 'on' }] },
        { date: '2026-12-07', slots: [{ start: '00:00', end: '04:00', state: 'on' }] },
      ],
    });
    expect(result.days.map((d) => d.date)).toEqual(['2026-12-07']);
  });

  test('buildPhotoDays uses the user location and asks nobody for region/provider', () => {
    const days = buildPhotoDays(normalizePhotoResult(serverAnswer().result), LOC, NOW);
    expect(days).toHaveLength(1);
    const [day] = days;
    expect(day.region).toBe('kyiv-city');
    expect(day.provider).toBe('dtek-kyiv');
    expect(day.queue).toBe('3.1');
    expect(day.kind).toBe('photo');
    expect(day.status).toBe('schedule');
    expect(day.fetched_at).toBe(NOW);
    expect(day.slots).toHaveLength(2);
    expect(isPhotoDay(day)).toBe(true);
    expect(day.version_hash.startsWith('photo:2026-12-05:')).toBe(true);
  });

  test('the same day twice is stored once, and the version hash follows the slots', () => {
    const base = serverAnswer().result as Record<string, unknown>;
    const day = (base.days as Record<string, unknown>[])[0];
    const duplicate = normalizePhotoResult({ ...base, days: [day, day] });
    expect(buildPhotoDays(duplicate, LOC, NOW)).toHaveLength(1);

    const changed = normalizePhotoResult({
      ...base,
      days: [{ ...day, slots: [{ start: '00:00', end: '24:00', state: 'on' }] }],
    });
    const [first] = buildPhotoDays(normalizePhotoResult(base), LOC, NOW);
    const [second] = buildPhotoDays(changed, LOC, NOW);
    expect(first.version_hash).not.toBe(second.version_hash);
  });

  test('summarizeSlots groups by state in parser order', () => {
    const summary = summarizeSlots([
      { start: '00:00', end: '02:00', state: 'on' },
      { start: '02:00', end: '04:00', state: 'off' },
      { start: '04:00', end: '06:00', state: 'maybe' },
    ]);
    expect(summary.on.map((s) => s.start)).toEqual(['00:00']);
    expect(summary.off.map((s) => s.start)).toEqual(['02:00']);
    expect(summary.maybe.map((s) => s.start)).toEqual(['04:00']);
  });

  test('canonicalQueue accepts the spellings utilities use', () => {
    expect(canonicalQueue('3.1')).toBe('3.1');
    expect(canonicalQueue('3-1')).toBe('3.1');
    expect(canonicalQueue(' 03.01 ')).toBe('3.1');
    expect(canonicalQueue('3 \u2013 1')).toBe('3.1');
    expect(canonicalQueue('')).toBe('');
    expect(canonicalQueue(null)).toBe('');
  });

  test('a photo of all queues imports only the user queue, not one mixed day (T-089 review)', () => {
    // LOE card grid: 12 rows are 12 queues of the same date, not 12 days.
    const days = ['1.1', '1.2', '2.1', '2.2', '3.1', '3.2'].map((queue) => ({
      date: '2026-10-30',
      queue,
      slots: [{ start: '00:00', end: '04:00', state: queue === '3.1' ? 'off' : 'on' }],
    }));
    const result = normalizePhotoResult({ days });
    expect(selectUserQueueDays(result, '3.1')).toHaveLength(1);
    expect(selectUserQueueDays(result, '3.2')).toHaveLength(1);
    expect(selectUserQueueDays(result, '9.9')).toEqual([]);
    expect(previewDays(result, '3.1')).toHaveLength(1);

    const built = buildPhotoDays(result, LOC, NOW);
    expect(built).toHaveLength(1);
    expect(built[0].queue).toBe('3.1');
    expect(built[0].slots).toEqual([{ start: '00:00', end: '04:00', state: 'off' }]);
  });

  test('the preview shows one row per date for the user queue, sorted by date', () => {
    const days = [
      { date: '2026-12-07', queue: '1.1', slots: [{ start: '00:00', end: '02:00', state: 'on' }] },
      { date: '2026-12-05', queue: '1.1', slots: [{ start: '00:00', end: '02:00', state: 'off' }] },
      { date: '2026-12-06', queue: '1.1', slots: [{ start: '00:00', end: '02:00', state: 'on' }] },
      { date: '2026-12-05', queue: '1.1', slots: [{ start: '02:00', end: '04:00', state: 'on' }] },
    ];
    const preview = previewDays(normalizePhotoResult({ days }), '1.1');
    expect(preview.map((day) => day.date)).toEqual(['2026-12-05', '2026-12-06', '2026-12-07']);
    // the last row for a date wins, and no duplicate React keys remain
    expect(preview[0].slots).toEqual([{ start: '02:00', end: '04:00', state: 'on' }]);
  });

  test('rows without queue labels are accepted when the parser labelled no queue at all', () => {
    const result = normalizePhotoResult({
      days: [{ date: '2026-12-05', slots: [{ start: '00:00', end: '04:00', state: 'on' }] }],
    });
    expect(selectUserQueueDays(result, '3.1')).toHaveLength(1);
    expect(buildPhotoDays(result, LOC, NOW)[0].queue).toBe('3.1');
  });
});

describe('the schedule-photo request (T-089a)', () => {
  test('posts multipart to the schedule-image endpoint and normalizes the answer', async () => {
    const calls: { url: string; init: RequestInit }[] = [];
    const fetchImpl = (async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return jsonResponse(serverAnswer());
    }) as unknown as typeof fetch;

    const form = new FormData();
    form.append('file', new Blob([new Uint8Array([1, 2, 3])]), 'schedule.jpg');
    const answer = await postSchedulePhoto(form, fetchImpl);
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toContain('/v1/infer/schedule-image');
    expect(calls[0].init.method).toBe('POST');
    expect(answer.result.days).toHaveLength(1);
    expect(answer.updatedAt).toBe('2026-12-05T10:00:01+02:00');
  });

  test('maps failures: missing model is 503, no answer is a NetworkError', async () => {
    const missing = (async () =>
      jsonResponse({ error: { code: 'model_missing', message: 'no model' } }, 503)) as unknown as typeof fetch;
    await expect(postSchedulePhoto(new FormData(), missing)).rejects.toMatchObject({ status: 503, code: 'model_missing' });

    const offline = (async () => {
      throw new Error('offline');
    }) as unknown as typeof fetch;
    await expect(postSchedulePhoto(new FormData(), offline)).rejects.toBeInstanceOf(NetworkError);

    const serverError = (async () =>
      jsonResponse({ error: { code: 'infer_failed', message: 'bad' } }, 500)) as unknown as typeof fetch;
    const error = (await postSchedulePhoto(new FormData(), serverError).catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(500);
  });
});
