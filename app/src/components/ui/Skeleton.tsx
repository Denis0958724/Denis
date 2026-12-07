import { useEffect, useState } from 'react';
import { Animated, Easing, Platform, type DimensionValue } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { radius } from '@/theme/tokens';
import { useReducedMotion } from '@/theme/useReducedMotion';

const NATIVE = Platform.OS !== 'web';

export interface SkeletonProps {
  width?: DimensionValue;
  height: number;
  rounded?: keyof typeof radius;
}

/** Calm pulsing architectural placeholder (T-158). Stays static when reduced motion is enabled. */
export function Skeleton({ width = '100%', height, rounded = 'sm' }: SkeletonProps) {
  const { colors } = useTheme();
  const reducedMotion = useReducedMotion();
  const [opacity] = useState(() => new Animated.Value(reducedMotion ? 0.75 : 0.48));

  useEffect(() => {
    if (reducedMotion) {
      opacity.setValue(0.75);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(opacity, {
          toValue: 0.95,
          duration: 650,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: NATIVE,
        }),
        Animated.timing(opacity, {
          toValue: 0.48,
          duration: 650,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: NATIVE,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [reducedMotion, opacity]);

  return (
    <Animated.View
      aria-hidden
      style={{
        width,
        height,
        borderRadius: radius[rounded],
        backgroundColor: colors.surface2,
        borderWidth: 1,
        borderColor: colors.border,
        opacity,
      }}
    />
  );
}
