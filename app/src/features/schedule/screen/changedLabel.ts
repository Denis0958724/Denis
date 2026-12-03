// "Змінено о 23:42" must say which day when the change was not today (BUG-013): the Today screen already says
// "вчора", the schedule screen did not.
import type { Language } from '@/features/settings/store';
import { fmtHm, kyivDate, wallToMs } from '@/planner';

import { formatShortDate } from './helpers';

export interface ChangedLabel {
  key: 'schedule.changedAt' | 'schedule.changedAtYesterday' | 'schedule.changedAtDate';
  params: Record<string, string>;
}

/** Text key and parameters for the moment a schedule changed, relative to now, in Kyiv time. */
export function changedLabel(changedAtIso: string, nowMs: number, lang: Language): ChangedLabel {
  const at = Date.parse(changedAtIso);
  const time = fmtHm(at);
  const day = kyivDate(at);
  const today = kyivDate(nowMs);
  if (day === today) return { key: 'schedule.changedAt', params: { time } };
  const yesterday = kyivDate(wallToMs(today, '00:00') - 60_000);
  if (day === yesterday) return { key: 'schedule.changedAtYesterday', params: { time } };
  return { key: 'schedule.changedAtDate', params: { time, date: formatShortDate(day, lang) } };
}
