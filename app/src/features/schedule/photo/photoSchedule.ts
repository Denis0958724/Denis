// Pure helpers for the "photo of a schedule" import (T-089a): the server (model 3) returns
// CONTRACTS 5 days; here they become the same ScheduleDay the manual editor stores locally.
import type { ScheduleDay, ScheduleSlot, SlotState } from '@/domain/types';
import { slotsToHourStates } from '@/features/schedule/manual/manualSchedule';
import type { LocationKey } from '@/features/schedule/sync/cache';

const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$|^24:00$/;
const STATES: readonly SlotState[] = ['on', 'off', 'maybe'];

export interface PhotoServerDay {
  date: string;
  status?: string;
  kind?: string;
  queue?: string;
  slots: ScheduleSlot[];
}

/** The part of the /v1/infer/schedule-image answer the app actually uses. */
export interface PhotoParseResult {
  /** ISO date read by the parser, when it read one; null when the picture carried none. */
  date: string | null;
  days: PhotoServerDay[];
  /** Lowest per-cell confidence of the parser; null/0 for card layouts without per-cell scores. */
  cellConfidenceMin: number | null;
  /** Honest parser notes (date_from_text, table_not_found, cards=N, ...). */
  notes: string[];
  region: string | null;
  provider: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function normalizeSlot(raw: unknown): ScheduleSlot | null {
  if (!isRecord(raw)) return null;
  const start = typeof raw.start === 'string' ? raw.start : '';
  const end = typeof raw.end === 'string' ? raw.end : '';
  const state = raw.state as SlotState;
  if (!TIME_RE.test(start) || !TIME_RE.test(end) || !STATES.includes(state)) return null;
  if (end <= start) return null;
  return { start, end, state };
}

/** Keeps only well-formed slots and orders them by start time; never invents a slot. */
export function normalizeSlots(raw: unknown): ScheduleSlot[] {
  if (!Array.isArray(raw)) return [];
  const slots = raw.map(normalizeSlot).filter((slot): slot is ScheduleSlot => slot !== null);
  return slots.sort((a, b) => a.start.localeCompare(b.start));
}

function normalizeNotes(raw: unknown): string[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((note): note is string => typeof note === 'string' && note.trim() !== '');
}

function normalizeDay(raw: unknown): PhotoServerDay | null {
  if (!isRecord(raw)) return null;
  const date = typeof raw.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(raw.date) ? raw.date : null;
  const slots = normalizeSlots(raw.slots);
  if (!date || slots.length === 0) return null;
  return {
    date,
    status: typeof raw.status === 'string' ? raw.status : undefined,
    kind: typeof raw.kind === 'string' ? raw.kind : undefined,
    queue: typeof raw.queue === 'string' ? raw.queue : undefined,
    slots,
  };
}

/**
 * Tolerant reader of the server answer: unknown fields are ignored, malformed days/slots dropped.
 * Throws only when the answer has no day at all - the UI then offers the manual editor.
 */
export function normalizePhotoResult(raw: unknown): PhotoParseResult {
  if (!isRecord(raw)) throw new Error('schedule_photo_empty');
  const days = (Array.isArray(raw.days) ? raw.days : []).map(normalizeDay).filter((day): day is PhotoServerDay => day !== null);
  const confidence = typeof raw.cell_confidence_min === 'number' && Number.isFinite(raw.cell_confidence_min)
    ? Math.min(1, Math.max(0, raw.cell_confidence_min))
    : null;
  return {
    date: typeof raw.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(raw.date) ? raw.date : null,
    days,
    cellConfidenceMin: confidence,
    notes: normalizeNotes(raw.notes),
    region: typeof raw.region === 'string' ? raw.region : null,
    provider: typeof raw.provider === 'string' ? raw.provider : null,
  };
}

function slotCode(slots: readonly ScheduleSlot[]): string {
  return slotsToHourStates(slots)
    .map((state) => (state === 'off' ? '0' : state === 'maybe' ? 'm' : '1'))
    .join('');
}

/** "3-1", "03.01", " 3 . 1 " -> "3.1": queue names are written differently by different utilities. */
export function canonicalQueue(queue: string | null | undefined): string {
  if (!queue) return '';
  return queue
    .trim()
    .replace(/\s+/g, '')
    .replace(/[-\u2013\u2014]/g, '.')
    .split('.')
    .map((part) => (/^\d+$/.test(part) ? String(parseInt(part, 10)) : part))
    .join('.');
}

/**
 * A schedule photo usually shows every queue of the utility. Only the user's own queue is imported
 * (12 rows of the LOE card grid are 12 queues of the same date, not 12 days). Rows without a queue
 * label are kept only when the parser could not label queues at all; otherwise they are ambiguous.
 */
export function selectUserQueueDays(result: PhotoParseResult, queue: string): PhotoServerDay[] {
  const labelled = result.days.filter((day) => canonicalQueue(day.queue) !== '');
  if (labelled.length === 0) return result.days;
  const wanted = canonicalQueue(queue);
  return labelled.filter((day) => canonicalQueue(day.queue) === wanted);
}

/**
 * Days a user should see in the preview: only their own queue, one row per date. The server returns
 * one row per queue (12 rows of the LOE card grid are 12 queues of the same date), so the preview
 * must not show "5 Dec" five times with different queues.
 */
export function previewDays(result: PhotoParseResult, queue: string): PhotoServerDay[] {
  const byDate = new Map<string, PhotoServerDay>();
  for (const day of selectUserQueueDays(result, queue)) byDate.set(day.date, day);
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}

/**
 * Photo days -> local ScheduleDay rows with kind "photo". The caller decides whether to save them;
 * region/provider/queue come from the user's own settings (the server never invents them, T-034c).
 */
export function buildPhotoDays(result: PhotoParseResult, loc: LocationKey, nowIso: string): ScheduleDay[] {
  return previewDays(result, loc.queue).map((day) => ({
    region: loc.region,
    provider: loc.provider ?? 'photo',
    queue: loc.queue,
    date: day.date,
    status: 'schedule',
    kind: 'photo',
    slots: day.slots,
    source_url: '/v1/infer/schedule-image',
    fetched_at: nowIso,
    version_hash: `photo:${day.date}:${slotCode(day.slots)}`,
  }));
}

/**
 * The server put the request date on the days because it could not read a trustworthy date from the
 * picture (no date, a misread year, no year: T-115 adds `date_from_fetch` in every such case).
 */
export function isDateGuessed(result: PhotoParseResult): boolean {
  return result.notes.includes('date_from_fetch');
}

function addDaysIso(iso: string, days: number): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

/**
 * When the date was guessed, the user says which day the photo is for (a schedule for tomorrow is
 * often published in the evening, T-129); every day of the result moves by that many days.
 */
export function withDayShift(result: PhotoParseResult, shiftDays: number): PhotoParseResult {
  if (shiftDays === 0) return result;
  return {
    ...result,
    date: result.date ? addDaysIso(result.date, shiftDays) : null,
    days: result.days.map((day) => ({ ...day, date: addDaysIso(day.date, shiftDays) })),
  };
}

/** A day that came from the user's own photo import (T-089), as opposed to operator data. */
export function isPhotoDay(day: ScheduleDay | null | undefined): boolean {
  return Boolean(day && day.kind === 'photo' && day.version_hash.startsWith('photo:'));
}

export interface SlotsSummary {
  on: ScheduleSlot[];
  off: ScheduleSlot[];
  maybe: ScheduleSlot[];
}

/** Groups slots by the state the user cares about, keeping the parser order. */
export function summarizeSlots(slots: readonly ScheduleSlot[]): SlotsSummary {
  const summary: SlotsSummary = { on: [], off: [], maybe: [] };
  for (const slot of slots) summary[slot.state].push(slot);
  return summary;
}
