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
