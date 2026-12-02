import { kyivDate, kyivOffsetMin } from '@/planner';

/** Minutes since midnight in Europe/Kyiv. */
export function kyivMinutes(ms: number): number {
  const local = ms + kyivOffsetMin(ms) * 60_000;
  return Math.floor((((local % 86_400_000) + 86_400_000) % 86_400_000) / 60_000);
}

export function kyivToday(ms: number): string {
  return kyivDate(ms);
}

export function kyivTomorrow(ms: number): string {
  return kyivDate(ms + 26 * 3_600_000 - kyivMinutes(ms) * 60_000);
}
