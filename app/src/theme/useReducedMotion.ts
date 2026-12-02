import { useEffect, useState } from 'react';
import { AccessibilityInfo } from 'react-native';

import { motion } from './tokens';

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then((v) => {
        if (alive) setReduced(v);
      })
      .catch(() => undefined);
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => {
      alive = false;
      sub.remove();
    };
  }, []);
  return reduced;
}

/** Animation duration that respects the system "reduce motion" setting. */
export function useMotionDuration(kind: keyof typeof motion = 'base'): number {
  return useReducedMotion() ? 0 : motion[kind];
}
