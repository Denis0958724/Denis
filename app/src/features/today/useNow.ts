import { useEffect, useState } from 'react';
import { AppState } from 'react-native';

import { useDemoStore } from '@/demo/store';

/**
 * Current time that ticks once a minute, on the minute (02_ДИЗАЙН.md 6.1: the timer updates
 * once a minute to save battery), and refreshes when the app returns to the foreground.
 */
export function useMinuteNow(): number {
  const demoActive = useDemoStore((s) => s.active);
  const demoNowMs = useDemoStore((s) => s.nowMs);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (demoActive) return;
    let timeout: ReturnType<typeof setTimeout>;
    const schedule = () => {
      const ms = 60_000 - (Date.now() % 60_000) + 50;
      timeout = setTimeout(() => {
        setNow(Date.now());
        schedule();
      }, ms);
    };
    schedule();
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') setNow(Date.now());
    });
    return () => {
      clearTimeout(timeout);
      sub.remove();
    };
  }, [demoActive]);
  return demoActive ? demoNowMs : now;
}
