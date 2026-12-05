// Notes the schedule photo parser returns with its result (date_from_text=05.12, cards=12, ...).
// The preview shows only the ones it can say in plain words. The rest (rows_completed=8->12,
// clusters=2, label_unread, orphan_interval and any note added later) is a trace for the
// developers, and a technical string would only confuse the user, so it is not shown (T-113).
import type { TFunction } from 'i18next';

const MAX_LINES = 4;

function noteLine(note: string, t: TFunction): string | null {
  if (note.startsWith('date_from_text=')) {
    return t('schedulePhoto.noteDateFromText', { value: note.slice('date_from_text='.length) });
  }
  if (note === 'date_year_missing') return t('schedulePhoto.noteDateYearMissing');
  if (note === 'date_implausible') return t('schedulePhoto.noteDateImplausible');
  if (note === 'date_from_fetch') return t('schedulePhoto.noteDateFromFetch');
  if (note === 'table_not_found') return t('schedulePhoto.noteTableNotFound');
  const cards = /^cards=(\d+)$/.exec(note);
  if (cards) return t('schedulePhoto.noteCards', { n: cards[1] });
  return null;
}

/** Plain-language lines for the known notes, without repeats, at most four; [] when none is known. */
export function photoNoteLines(notes: readonly string[], t: TFunction): string[] {
  // A date without a year, or one the server did not trust (T-115: a misread year), already says
  // why the request date is used, so "no date on the photo" would contradict it.
  const dateExplained = notes.includes('date_year_missing') || notes.includes('date_implausible');
  const lines: string[] = [];
  for (const note of notes) {
    if (dateExplained && note === 'date_from_fetch') continue;
    const line = noteLine(note, t);
    if (line !== null && !lines.includes(line)) lines.push(line);
    if (lines.length === MAX_LINES) break;
  }
  return lines;
}
