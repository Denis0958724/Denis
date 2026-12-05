import type { TFunction } from 'i18next';

import { photoNoteLines } from '../photoNotes';

// A stand-in for i18next: the key plus its parameters, so the test sees which phrase was chosen.
const t = ((key: string, params?: Record<string, unknown>) =>
  params ? `${key} ${JSON.stringify(params)}` : key) as unknown as TFunction;

describe('photoNoteLines (T-113)', () => {
  it('turns the known notes into plain phrases', () => {
    expect(photoNoteLines(['date_from_text=05.12.2026', 'cards=12', 'date_from_fetch'], t)).toEqual([
      'schedulePhoto.noteDateFromText {"value":"05.12.2026"}',
      'schedulePhoto.noteCards {"n":"12"}',
      'schedulePhoto.noteDateFromFetch',
    ]);
  });

  it('does not show internal parser notes', () => {
    const internal = [
      'rows_completed=8->12',
      'clusters=2',
      'label_unread',
      'orphan_interval=3',
      'row_count_mismatch=13',
      'rows=8',
      'no_queues_in_text',
      'no_text_lines',
    ];
    expect(photoNoteLines(internal, t)).toEqual([]);
    expect(photoNoteLines([...internal, 'table_not_found'], t)).toEqual(['schedulePhoto.noteTableNotFound']);
  });

  it('a date without a year gets one clear line instead of "no date on the photo"', () => {
    expect(photoNoteLines(['date_from_text=05.12', 'date_year_missing', 'date_from_fetch'], t)).toEqual([
      'schedulePhoto.noteDateFromText {"value":"05.12"}',
      'schedulePhoto.noteDateYearMissing',
    ]);
  });

  it('a date the server did not trust is named as such, not as "no date on the photo" (T-115)', () => {
    expect(photoNoteLines(['cards=12', 'date_implausible', 'date_from_fetch'], t)).toEqual([
      'schedulePhoto.noteCards {"n":"12"}',
      'schedulePhoto.noteDateImplausible',
    ]);
  });

  it('keeps at most four lines and drops repeats', () => {
    const lines = photoNoteLines(
      ['cards=12', 'cards=12', 'cards=6', 'table_not_found', 'date_from_fetch', 'date_from_text=05.12'],
      t,
    );
    expect(lines).toHaveLength(4);
    expect(new Set(lines).size).toBe(4);
  });
});
