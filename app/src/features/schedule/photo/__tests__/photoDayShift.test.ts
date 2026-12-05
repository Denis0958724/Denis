import { buildPhotoDays, isDateGuessed, withDayShift, type PhotoParseResult } from '../photoSchedule';

// When the server could not read the date, the user picks today or tomorrow in the preview (T-129).
function result(notes: string[], date = '2026-12-31'): PhotoParseResult {
  return {
    date,
    days: [{ date, queue: '2.1', slots: [{ start: '00:00', end: '04:00', state: 'off' }, { start: '04:00', end: '24:00', state: 'on' }] }],
    cellConfidenceMin: 0.9,
    notes,
    region: null,
    provider: null,
  };
}

describe('photo day shift (T-129)', () => {
  it('knows when the date is the request date and not one read from the picture', () => {
    expect(isDateGuessed(result(['date_from_fetch']))).toBe(true);
    expect(isDateGuessed(result(['date_implausible', 'date_from_fetch']))).toBe(true);
    expect(isDateGuessed(result(['date_from_text=31.12.2026']))).toBe(false);
  });

  it('moves every day to tomorrow, across a month and a year boundary', () => {
    const moved = withDayShift(result(['date_from_fetch']), 1);
    expect(moved.date).toBe('2027-01-01');
    expect(moved.days.map((d) => d.date)).toEqual(['2027-01-01']);
  });

  it('keeps the result as it is for today', () => {
    const r = result(['date_from_fetch']);
    expect(withDayShift(r, 0)).toBe(r);
  });

  it('saves the photo day under the chosen date', () => {
    const loc = { region: 'kyiv-city', queue: '2.1', provider: null };
    const days = buildPhotoDays(withDayShift(result(['date_from_fetch'], '2026-12-05'), 1), loc, '2026-12-05T21:00:00Z');
    expect(days).toHaveLength(1);
    expect(days[0]).toMatchObject({ date: '2026-12-06', kind: 'photo', queue: '2.1' });
    expect(days[0].version_hash.startsWith('photo:2026-12-06:')).toBe(true);
  });
});
