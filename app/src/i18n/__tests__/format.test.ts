import { formatClockMinutes, formatCountdown, formatDuration, formatPercent, parseClock } from '../format';

const NBSP = '\u00A0';

describe('format', () => {
  it('percent uses a non-breaking space in uk and none in en', () => {
    expect(formatPercent(0.75, 'uk')).toBe(`75${NBSP}%`);
    expect(formatPercent(0.75, 'en')).toBe('75%');
    expect(formatPercent(1.2, 'en')).toBe('100%');
    expect(formatPercent(-1, 'en')).toBe('0%');
  });

  it('duration', () => {
    expect(formatDuration(130, 'uk')).toBe(`2${NBSP}год 10${NBSP}хв`);
    expect(formatDuration(130, 'en')).toBe(`2${NBSP}h 10${NBSP}min`);
    expect(formatDuration(45, 'uk')).toBe(`45${NBSP}хв`);
    expect(formatDuration(120, 'en')).toBe(`2${NBSP}h`);
  });

  it('clock and countdown', () => {
    expect(formatClockMinutes(0)).toBe('00:00');
    expect(formatClockMinutes(845)).toBe('14:05');
    expect(formatClockMinutes(1440)).toBe('24:00');
    expect(formatCountdown(134)).toBe('2:14');
    expect(formatCountdown(47)).toBe('0:47');
    expect(parseClock('24:00')).toBe(1440);
    expect(parseClock('06:30')).toBe(390);
  });
});
