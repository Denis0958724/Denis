// Pure helpers for sudden outage status and anonymous community reports (T-066, CONTRACTS section 2).
import type { OutageReportState, OutageStatusResponse } from '@/api/types';
import type { Language } from '@/features/settings/store';
import type { PlanOptions } from '@/features/today/usePlan';

const QUEUE_PATTERN = /^[1-9]\d?(?:\.[12])?$/;

/** Matches server OutageReportRequest.queue validation (`^[1-9]\d?(?:\.[12])?$`). */
export function isValidReportQueue(queue: string): boolean {
  return QUEUE_PATTERN.test(queue.trim());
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
