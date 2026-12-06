import { useCallback, useEffect, useRef, useState } from 'react';
import { Animated, Easing, type PressableProps } from 'react-native';

import { useMotionDuration } from '@/theme/useReducedMotion';

import { pressScaleTarget } from './pressScalePlan';

/**
 * Shared press feedback for calm controls.
 *
 * The caller keeps the native Pressable as the hit target and applies `scale` to the visible
 * surface. That keeps the 48 px target unchanged while the surface eases down by two percent.
 */
export function usePressFeedback(disabled = false) {
  const duration = useMotionDuration('fast');
  const reducedMotion = duration <= 0;
  const [scale] = useState(() => new Animated.Value(1));
  const animation = useRef<Animated.CompositeAnimation | null>(null);
  const [focused, setFocused] = useState(false);

  const reset = useCallback(() => {
    animation.current?.stop();
    animation.current = null;
    scale.setValue(1);
  }, [scale]);

  const animateTo = useCallback(
    (pressed: boolean) => {
      animation.current?.stop();
      const target = pressScaleTarget(pressed, reducedMotion);
      if (duration <= 0) {
        reset();
        return;
      }
      animation.current = Animated.timing(scale, {
        toValue: target,
        duration,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      });
      animation.current.start();
    },
    [duration, reducedMotion, reset, scale],
  );

  useEffect(() => () => animation.current?.stop(), []);

  useEffect(() => {
    if (disabled) reset();
  }, [disabled, reset]);

  useEffect(() => {
    if (reducedMotion) reset();
  }, [reducedMotion, reset]);

  const onPressIn: NonNullable<PressableProps['onPressIn']> = () => {
    if (disabled) reset();
    else animateTo(true);
  };

  const onPressOut: NonNullable<PressableProps['onPressOut']> = () => {
    if (disabled) reset();
    else animateTo(false);
  };

  const onFocus: NonNullable<PressableProps['onFocus']> = () => {
    setFocused(true);
  };

  const onBlur: NonNullable<PressableProps['onBlur']> = () => {
    setFocused(false);
  };

  return { scale, focused, onPressIn, onPressOut, onFocus, onBlur };
}
