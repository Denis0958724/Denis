// Pure helpers for sudden outage status and anonymous community reports (T-066, CONTRACTS section 2).
import type { OutageReportState, OutageStatusResponse } from '@/api/types';
import type { Language } from '@/features/settings/store';
import type { PlanOptions } from '@/features/today/usePlan';

const QUEUE_PATTERN = /^[1-9]\d?(?:\.[12])?$/;

export const OUTAGE_DEVICE_HASH_KEY = 'svitlo:outage_device_hash';
export const OUTAGE_LOCAL_REPORT_KEY = 'svitlo:outage_local_report';
export const LOCAL_REPORT_TTL_MS = 3 * 60 * 60_000;
/**
 * The screen clock (useMinuteNow) ticks once a minute, so a report made just now is up to a minute
 * ahead of it. Only a report further ahead than that is treated as clock skew (BUG-023).
 */
export const LOCAL_REPORT_FUTURE_TOLERANCE_MS = 60_000;

export interface StoredLocalReport {
  locationKey: string;
  state: OutageReportState;
  at: number;
}

/** Matches server OutageReportRequest.queue validation (`^[1-9]\d?(?:\.[12])?$`). */
export function isValidReportQueue(queue: string): boolean {
  return QUEUE_PATTERN.test(queue.trim());
}

/** Returns the persisted local report only when it belongs to this location and has not expired. */
export function activeLocalReport(
  stored: StoredLocalReport | null,
  locationKey: string | null,
  nowMs: number,
  ttlMs: number = LOCAL_REPORT_TTL_MS,
): StoredLocalReport | null {
  if (!stored || !locationKey || stored.locationKey !== locationKey) return null;
  if (stored.at - nowMs > LOCAL_REPORT_FUTURE_TOLERANCE_MS || nowMs - stored.at >= ttlMs) return null;
  return stored;
}

export function parseStoredLocalReport(raw: string | null): StoredLocalReport | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<StoredLocalReport>;
    if (
      typeof parsed.locationKey === 'string' &&
      (parsed.state === 'off' || parsed.state === 'on') &&
      typeof parsed.at === 'number' &&
      Number.isFinite(parsed.at)
    ) {
      return { locationKey: parsed.locationKey, state: parsed.state, at: parsed.at };
    }
    return null;
  } catch {
    return null;
  }
}

/**
 * Translates server outage status and the user's own recent power report into planner options.
 * A local "power is off" report updates the user's own plan right away; only an official server
 * status sets `outageConfirmed` (crowd reports alone stop at `suspected`).
 */
export function resolvePlanOutageOptions(
  outage: OutageStatusResponse | null,
  localReport: OutageReportState | null,
): PlanOptions {
  const outageConfirmed = outage?.state === 'confirmed';
  const risk = outage?.risk ?? 'low';
  let powerNow: PlanOptions['powerNow'] = 'unknown';
  if (localReport === 'off') {
    powerNow = 'off';
  } else if (localReport === 'on') {
    powerNow = 'on';
  } else if (outageConfirmed) {
    powerNow = 'off';
  }
  return { outageConfirmed, risk, powerNow };
}

/** Best human-readable source label for a confirmed outage banner (official sources first). */
export function primaryOutageSourceLabel(outage: OutageStatusResponse | null, lang: Language): string | null {
  if (!outage || outage.sources.length === 0) return null;
  const preferred =
    outage.sources.find((s) => s.kind === 'official_channel' || s.kind === 'schedule_emergency') ?? outage.sources[0];
  return lang === 'uk' ? preferred.label_uk : preferred.label_en;
}

/**
 * Pseudonymous 32-character hex token stored locally so the server can deduplicate reports per
 * queue without knowing who the user is (docs/PRIVACY.md). Never derived from hardware IDs.
 */
export function generatePseudonymousHash(randomBytes?: Uint8Array): string {
  if (randomBytes) {
    return Array.from(randomBytes, (b) => b.toString(16).padStart(2, '0')).join('');
  }
  const bytes = new Uint8Array(new ArrayBuffer(16));
  if (typeof globalThis.crypto !== 'undefined' && typeof globalThis.crypto.getRandomValues === 'function') {
    globalThis.crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < bytes.length; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256);
    }
  }
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}
