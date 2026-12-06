/** Timing plan for FadeIn: a zero duration (reduced motion) means no fade at all. */
export interface FadeInPlan {
  from: number;
  duration: number;
  delay: number;
}

export function fadeInPlan(durationMs: number, delayMs = 0): FadeInPlan {
  if (durationMs <= 0) return { from: 1, duration: 0, delay: 0 };
  return { from: 0, duration: durationMs, delay: Math.max(0, delayMs) };
}
