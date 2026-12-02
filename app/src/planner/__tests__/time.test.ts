import { fmtHm, fmtIso, kyivDate, kyivOffsetMin, wallToMs } from '../time';

describe('Europe/Kyiv time helpers', () => {
  test('winter time is UTC+2', () => {
    expect(fmtIso(wallToMs('2026-12-05', '13:00'))).toBe('2026-12-05T13:00:00+02:00');
    expect(kyivOffsetMin(Date.parse('2026-12-05T11:00:00Z'))).toBe(120);
  });

  test('summer time is UTC+3', () => {
    expect(fmtIso(wallToMs('2026-07-01', '13:00'))).toBe('2026-07-01T13:00:00+03:00');
  });

  test('24:00 is the start of the next day', () => {
    expect(wallToMs('2026-12-05', '24:00')).toBe(wallToMs('2026-12-06', '00:00'));
  });

  test('daylight saving transitions of 2026 use the right offset at noon', () => {
    expect(fmtIso(wallToMs('2026-03-29', '12:00'))).toBe('2026-03-29T12:00:00+03:00');
    expect(fmtIso(wallToMs('2026-10-25', '12:00'))).toBe('2026-10-25T12:00:00+02:00');
  });

  test('the day with the autumn change is 25 hours long', () => {
    const hours = (wallToMs('2026-10-26', '00:00') - wallToMs('2026-10-25', '00:00')) / 3_600_000;
    expect(hours).toBe(25);
  });

  test('the date and time follow Kyiv, not UTC', () => {
    const ms = Date.parse('2026-12-05T23:30:00Z');
    expect(kyivDate(ms)).toBe('2026-12-06');
    expect(fmtHm(ms)).toBe('01:30');
  });
});

describe('kyivOffsetMin matches the tz database', () => {
  const formatter = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Europe/Kyiv',
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
  const reference = (ms: number): number => {
    const parts = formatter.formatToParts(new Date(ms));
    const get = (type: string): number => Number(parts.find((p) => p.type === type)?.value ?? 0);
    const asUtc = Date.UTC(get('year'), get('month') - 1, get('day'), get('hour') % 24, get('minute'), get('second'));
    return Math.round((asUtc - Math.floor(ms / 1000) * 1000) / 60000);
  };

  test('every 3 hours from 2024 to 2029', () => {
    const from = Date.UTC(2024, 0, 1);
    const to = Date.UTC(2030, 0, 1);
    for (let ms = from; ms < to; ms += 3 * 3_600_000) {
      expect(kyivOffsetMin(ms)).toBe(reference(ms));
    }
  });

  test('every 15 minutes around each change of the clocks', () => {
    for (let year = 2024; year <= 2029; year++) {
      for (const month of [2, 9]) {
        const lastDay = new Date(Date.UTC(year, month + 1, 0));
        const change = Date.UTC(year, month, lastDay.getUTCDate() - lastDay.getUTCDay(), 1, 0, 0);
        for (let ms = change - 3 * 3_600_000; ms <= change + 3 * 3_600_000; ms += 15 * 60_000) {
          expect(kyivOffsetMin(ms)).toBe(reference(ms));
        }
      }
    }
  });
});