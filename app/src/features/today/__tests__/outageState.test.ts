import type { OutageStatusResponse } from '@/api/types';
import { clearAllUserData } from '@/features/settings/clearAllData';
import { kv } from '@/storage/kv';

import {
  activeLocalReport,
  generatePseudonymousHash,
  isValidReportQueue,
  LOCAL_REPORT_FUTURE_TOLERANCE_MS,
  LOCAL_REPORT_TTL_MS,
  OUTAGE_DEVICE_HASH_KEY,
  OUTAGE_LOCAL_REPORT_KEY,
  parseStoredLocalReport,
  primaryOutageSourceLabel,
  resolvePlanOutageOptions,
} from '../outageState';
import { effectiveDisplayStatus } from '../StatusBlock';

jest.mock('@/storage/kv', () => ({
  kv: {
    getItem: jest.fn(async () => null),
    setItem: jest.fn(async () => undefined),
    removeItem: jest.fn(async () => undefined),
  },
}));
jest.mock('@/features/notifications/pushManager', () => ({
  disablePush: jest.fn(async () => undefined),
}));
jest.mock('@/features/notifications/localScheduler', () => ({
  cancelAllLocalNotifications: jest.fn(async () => undefined),
}));
jest.mock('@/pwa', () => ({
  clearPwaDataCache: jest.fn(async () => undefined),
}));

function makeStatus(overrides: Partial<OutageStatusResponse> = {}): OutageStatusResponse {
  return {
    region: 'kyiv-city',
    queue: '3.1',
    state: 'none',
    since: null,
    sources: [],
    alert_active: false,
    risk: 'low',
    updated_at: '2026-12-03T21:00:00+02:00',
    ...overrides,
  };
}

describe('outageState helpers', () => {
  test('isValidReportQueue matches server OutageReportRequest regex', () => {
    expect(isValidReportQueue('1.1')).toBe(true);
    expect(isValidReportQueue('19.1')).toBe(true);
    expect(isValidReportQueue('60.1')).toBe(true);
    expect(isValidReportQueue('12')).toBe(true);
    expect(isValidReportQueue(' 3.2 ')).toBe(true);
    expect(isValidReportQueue('')).toBe(false);
    expect(isValidReportQueue('0.1')).toBe(false);
    expect(isValidReportQueue('1.3')).toBe(false);
    expect(isValidReportQueue('queue 1')).toBe(false);
  });

  test('resolvePlanOutageOptions maps confirmed outage, suspected outage, risk, and local reports', () => {
    expect(resolvePlanOutageOptions(null, null)).toEqual({
      outageConfirmed: false,
      risk: 'low',
      powerNow: 'unknown',
    });

    expect(resolvePlanOutageOptions(makeStatus({ state: 'confirmed', risk: 'high' }), null)).toEqual({
      outageConfirmed: true,
      risk: 'high',
      powerNow: 'off',
    });

    // Suspected crowd outage never flips outageConfirmed, only risk.
    expect(resolvePlanOutageOptions(makeStatus({ state: 'suspected', risk: 'elevated' }), null)).toEqual({
      outageConfirmed: false,
      risk: 'elevated',
      powerNow: 'unknown',
    });

    // Local user report updates powerNow immediately without claiming official confirmation.
    expect(resolvePlanOutageOptions(makeStatus({ state: 'none', risk: 'low' }), 'off')).toEqual({
      outageConfirmed: false,
      risk: 'low',
      powerNow: 'off',
    });
    expect(resolvePlanOutageOptions(makeStatus({ state: 'confirmed', risk: 'high' }), 'on')).toEqual({
      outageConfirmed: true,
      risk: 'high',
      powerNow: 'on',
    });
  });

  test('primaryOutageSourceLabel prefers official sources and follows language', () => {
    const status = makeStatus({
      state: 'confirmed',
      sources: [
        {
          kind: 'user_reports',
          label_uk: 'Повідомлення користувачів',
          label_en: 'User reports',
          observed_at: '2026-12-03T21:00:00+02:00',
          url: null,
        },
        {
          kind: 'official_channel',
          label_uk: 'Укренерго',
          label_en: 'Ukrenergo',
          observed_at: '2026-12-03T21:01:00+02:00',
          url: 'https://t.me/s/Ukrenergo',
        },
      ],
    });
    expect(primaryOutageSourceLabel(status, 'uk')).toBe('Укренерго');
    expect(primaryOutageSourceLabel(status, 'en')).toBe('Ukrenergo');
    expect(primaryOutageSourceLabel(makeStatus(), 'uk')).toBeNull();
    expect(primaryOutageSourceLabel(null, 'uk')).toBeNull();
  });

  test('generatePseudonymousHash produces valid 32-char hex token accepted by server', () => {
    const fixed = generatePseudonymousHash(new Uint8Array([0, 1, 15, 16, 255, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110]));
    expect(fixed).toBe('00010f10ff0a141e28323c46505a646e');
    expect(fixed).toMatch(/^[A-Za-z0-9_-]{16,128}$/);

    const randomToken = generatePseudonymousHash();
    expect(randomToken).toHaveLength(32);
    expect(randomToken).toMatch(/^[0-9a-f]{32}$/);
  });

  test('activeLocalReport respects location key and 3-hour TTL expiry', () => {
    const t0 = Date.parse('2026-12-03T18:00:00+02:00');
    const rec = { locationKey: 'kyiv-city:19.1:dtek-kyiv', state: 'off' as const, at: t0 };

    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 + 60_000)).toEqual(rec);
    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 + LOCAL_REPORT_TTL_MS - 1)).toEqual(rec);
    // Expires at TTL boundary.
    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 + LOCAL_REPORT_TTL_MS)).toBeNull();
    // Different location never leaks old report.
    expect(activeLocalReport(rec, 'lviv:1.1:oblenergo-lviv', t0 + 60_000)).toBeNull();
    // A report made after the last minute tick of the screen clock counts at once (BUG-023).
    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 - 1000)).toEqual(rec);
    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 - LOCAL_REPORT_FUTURE_TOLERANCE_MS)).toEqual(rec);
    // Further in the future (clock skew backwards) does not stick.
    expect(activeLocalReport(rec, 'kyiv-city:19.1:dtek-kyiv', t0 - LOCAL_REPORT_FUTURE_TOLERANCE_MS - 1)).toBeNull();
  });

  test('parseStoredLocalReport validates JSON shape safely', () => {
    const valid = parseStoredLocalReport(JSON.stringify({ locationKey: 'a:1:', state: 'off', at: 12345 }));
    expect(valid).toEqual({ locationKey: 'a:1:', state: 'off', at: 12345 });
    expect(parseStoredLocalReport(null)).toBeNull();
    expect(parseStoredLocalReport('{bad json')).toBeNull();
    expect(parseStoredLocalReport(JSON.stringify({ locationKey: 'a', state: 'maybe', at: 1 }))).toBeNull();
  });

  test('clearAllUserData erases outage device pseudonym and persisted local report', async () => {
    (kv.removeItem as jest.Mock).mockClear();
    await clearAllUserData();
    expect(kv.removeItem).toHaveBeenCalledWith(OUTAGE_DEVICE_HASH_KEY);
    expect(kv.removeItem).toHaveBeenCalledWith(OUTAGE_LOCAL_REPORT_KEY);
  });

  test('effectiveDisplayStatus reflects disagreeing user report and hides contradictory timer (BUG-024)', () => {
    const tStart = Date.parse('2026-12-04T00:00:00+02:00');
    const tOff = Date.parse('2026-12-04T06:00:00+02:00');
    const tEnd = Date.parse('2026-12-05T00:00:00+02:00');
    const schedOn = {
      state: 'on' as const,
      since: tStart,
      until: tOff,
      next: { state: 'off' as const, at: tOff },
      nextNotOn: { state: 'off' as const, at: tOff },
      nextOn: null,
      dataEndsAt: tEnd,
    };
    const tReport = Date.parse('2026-12-04T00:04:00+02:00');

    // No report -> normal schedule status and countdown timer.
    const noReport = effectiveDisplayStatus(schedOn, null);
    expect(noReport.state).toBe('on');
    expect(noReport.overriddenByReportAt).toBeNull();
    expect(noReport.timer?.labelKey).toBe('today.untilOff');

    // Matching report ('on' when schedule says 'on') -> keeps normal countdown timer.
    const sameReport = effectiveDisplayStatus(schedOn, { state: 'on', at: tReport });
    expect(sameReport.state).toBe('on');
    expect(sameReport.overriddenByReportAt).toBeNull();
    expect(sameReport.timer?.labelKey).toBe('today.untilOff');

    // Disagreeing report ('off' when schedule says 'on') -> shows 'off' with user report time and no countdown.
    const offOverride = effectiveDisplayStatus(schedOn, { state: 'off', at: tReport });
    expect(offOverride.state).toBe('off');
    expect(offOverride.overriddenByReportAt).toBe(tReport);
    expect(offOverride.timer).toBeNull();

    // Disagreeing report ('on' when schedule says 'off') -> shows 'on' with user report time and no countdown.
    const tOn = Date.parse('2026-12-04T10:00:00+02:00');
    const schedOff = {
      state: 'off' as const,
      since: tOff,
      until: tOn,
      next: { state: 'on' as const, at: tOn },
      nextNotOn: null,
      nextOn: tOn,
      dataEndsAt: tEnd,
    };
    const onOverride = effectiveDisplayStatus(schedOff, { state: 'on', at: tReport });
    expect(onOverride.state).toBe('on');
    expect(onOverride.overriddenByReportAt).toBe(tReport);
    expect(onOverride.timer).toBeNull();
  });
});
