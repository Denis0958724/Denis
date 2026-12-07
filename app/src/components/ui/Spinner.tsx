// Geometric rotating arc loader (T-158): replaces generic OS ActivityIndicator with a crisp,
// lightweight SVG ring matching SavingOverlay. Stays static when reduced motion is enabled.
import { useEffect, useState } from 'react';
import { Animated, Easing, Platform, StyleSheet, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';

import { useTheme } from '@/theme/ThemeProvider';
import { useReducedMotion } from '@/theme/useReducedMotion';

const NATIVE = Platform.OS !== 'web';

export interface SpinnerProps {
  size?: number;
  color?: string;
}

export function Spinner({ size = 18, color }: SpinnerProps) {
  const { colors } = useTheme();
  const reducedMotion = useReducedMotion();
  const [spin] = useState(() => new Animated.Value(0));
  const stroke = Math.max(1.5, Math.round(size / 9));
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const ink = color ?? colors.primary;

  useEffect(() => {
    if (reducedMotion) return;
    spin.setValue(0);
    const loop = Animated.loop(
      Animated.timing(spin, {
        toValue: 1,
        duration: 850,
        easing: Easing.inOut(Easing.cubic),
        useNativeDriver: NATIVE,
      }),
    );
    loop.start();
    return () => loop.stop();
  }, [reducedMotion, spin]);

  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });

  return (
    <View style={[styles.box, { width: size, height: size }]} aria-hidden>
      <Svg width={size} height={size} style={StyleSheet.absoluteFill}>
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={colors.border} strokeWidth={stroke} fill="none" />
      </Svg>
      <Animated.View style={[StyleSheet.absoluteFill, reducedMotion ? null : { transform: [{ rotate }] }]}>
        <Svg width={size} height={size}>
          <Circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            stroke={ink}
            strokeWidth={stroke}
            strokeLinecap="butt"
            strokeDasharray={`${circ * 0.3} ${circ}`}
            fill="none"
          />
        </Svg>
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { alignItems: 'center', justifyContent: 'center' },
});
