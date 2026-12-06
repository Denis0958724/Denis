import { useEffect, useState, type ReactNode } from 'react';
import { Animated, Easing, Platform, type StyleProp, type ViewStyle } from 'react-native';

import { useMotionDuration } from '@/theme/useReducedMotion';
import { fadeInPlan } from './fadeInPlan';

/** Calm fade-in on mount (design guide section 7: 150-250 ms ease-out, off with reduced motion). */
export function FadeIn({
  children,
  delay = 0,
  style,
}: {
  children: ReactNode;
  delay?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const duration = useMotionDuration('base');
  const plan = fadeInPlan(duration, delay);
  const [opacity] = useState(() => new Animated.Value(plan.from));

  useEffect(() => {
    if (plan.duration <= 0) {
      opacity.setValue(1);
      return;
    }
    const anim = Animated.timing(opacity, {
      toValue: 1,
      duration: plan.duration,
      delay: plan.delay,
      easing: Easing.out(Easing.quad),
      useNativeDriver: Platform.OS !== 'web',
    });
    anim.start();
    return () => anim.stop();
  }, [opacity, plan.duration, plan.delay]);

  return <Animated.View style={[style, { opacity }]}>{children}</Animated.View>;
}
