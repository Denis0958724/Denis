import type { OutageStatusResponse } from '@/api/types';

import {
  generatePseudonymousHash,
  isValidReportQueue,
  primaryOutageSourceLabel,
  resolvePlanOutageOptions,
} from '../outageState';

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
});
