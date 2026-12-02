export type Scheme = 'light' | 'dark';
export type ThemeMode = 'auto' | 'light' | 'dark';

const NIGHT_START_HOUR = 21;
const NIGHT_END_HOUR = 7;

export function isNight(date: Date): boolean {
  const h = date.getHours();
  return h >= NIGHT_START_HOUR || h < NIGHT_END_HOUR;
}

// auto: dark when the system asks for dark, and also at night (21:00-07:00)
// so the OLED screen spends less battery during outages.
export function resolveScheme(mode: ThemeMode, system: Scheme | null | undefined, now: Date): Scheme {
  if (mode === 'light' || mode === 'dark') return mode;
  if (system === 'dark') return 'dark';
  return isNight(now) ? 'dark' : 'light';
}
