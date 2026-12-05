// The short window shown while Settings are saved (Denis's decision, 02_ДИЗАЙН.md 6.4б): a translucent
// backdrop in the bg colour, a drawn ring with an easing arc, and one line of text. It lives under a
// second, so the spinning arc does not break the "no endless animations" rule.
import { useEffect, useState } from 'react';
import { Animated, Easing, Modal, Platform, StyleSheet, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';

import type { ColorTokens } from '@/theme/tokens';

import { Text } from './Text';

const SIZE = 40;
const STROKE = 2;
const R = (SIZE - STROKE) / 2;
const CIRC = 2 * Math.PI * R;
export const SAVING_FADE_MS = 200;
export const THEME_CROSSFADE_MS = 350;
const NATIVE = Platform.OS !== 'web';

function withAlpha(hex: string, alpha: number): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  return `${hex}${Math.round(alpha * 255).toString(16).padStart(2, '0')}`;
}

function Layer({ colors, label, spin, decorative = false }: { colors: ColorTokens; label: string; spin: Animated.Value; decorative?: boolean }) {
  const rotate = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  return (
    <View
      style={[StyleSheet.absoluteFill, styles.center, { backgroundColor: withAlpha(colors.bg, 0.92) }]}
      aria-hidden={decorative}
    >
      <View style={styles.indicator} aria-hidden>
        <Svg width={SIZE} height={SIZE} style={StyleSheet.absoluteFill}>
          <Circle cx={SIZE / 2} cy={SIZE / 2} r={R} stroke={colors.border} strokeWidth={STROKE} fill="none" />
        </Svg>
        <Animated.View style={[StyleSheet.absoluteFill, { transform: [{ rotate }] }]}>
          <Svg width={SIZE} height={SIZE}>
            <Circle
              cx={SIZE / 2}
              cy={SIZE / 2}
              r={R}
              stroke={colors.primary}
              strokeWidth={STROKE}
              strokeLinecap="round"
              strokeDasharray={`${CIRC * 0.28} ${CIRC}`}
              fill="none"
            />
          </Svg>
        </Animated.View>
      </View>
      <Text variant="body" style={{ color: colors.text2 }}>
        {label}
      </Text>
    </View>
  );
}

export interface SavingOverlayProps {
  /** Mounted and fading in while true; fades out when it turns false, then calls onHidden. */
  visible: boolean;
  /** Text captured before saving, so a language change does not swap it mid-window. */
  label: string;
  /** Colours of the theme the window opened in. */
  fromColors: ColorTokens;
  /** Colours of the theme after saving; the window crossfades to them. */
  toColors: ColorTokens;
  reducedMotion: boolean;
  onHidden?: () => void;
}

export function SavingOverlay({ visible, label, fromColors, toColors, reducedMotion, onHidden }: SavingOverlayProps) {
  const [opacity] = useState(() => new Animated.Value(visible ? 1 : 0));
  const [mix] = useState(() => new Animated.Value(0));
  const [spin] = useState(() => new Animated.Value(0));
  // Kept mounted while it fades out; "hidden" turns true when the fade-out has finished.
  const [hidden, setHidden] = useState(!visible);
  const [prevVisible, setPrevVisible] = useState(visible);
  if (visible !== prevVisible) {
    setPrevVisible(visible);
    if (visible) setHidden(false);
  }
  const mounted = visible || (!hidden && !reducedMotion);

  useEffect(() => {
    if (visible) {
      if (reducedMotion) {
        opacity.setValue(1);
        return;
      }
      opacity.setValue(0);
      Animated.timing(opacity, { toValue: 1, duration: SAVING_FADE_MS, easing: Easing.out(Easing.quad), useNativeDriver: NATIVE }).start();
      return;
    }
    if (hidden) return;
    if (reducedMotion) {
      onHidden?.();
      return;
    }
    Animated.timing(opacity, { toValue: 0, duration: SAVING_FADE_MS, easing: Easing.in(Easing.quad), useNativeDriver: NATIVE }).start(() => {
      setHidden(true);
      onHidden?.();
    });
    // Runs on visibility changes only; onHidden and hidden are read at that moment on purpose.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible, reducedMotion]);

  // The arc turns with ease in and out on every lap; no spinning when motion is reduced.
  useEffect(() => {
    if (!mounted || reducedMotion) return;
    spin.setValue(0);
    const loop = Animated.loop(
      Animated.timing(spin, { toValue: 1, duration: 900, easing: Easing.inOut(Easing.cubic), useNativeDriver: NATIVE }),
    );
    loop.start();
    return () => loop.stop();
  }, [mounted, reducedMotion, spin]);

  // When the theme changes under the window, its own colours flow from the old theme to the new one.
  const themeChanges = fromColors !== toColors;
  useEffect(() => {
    if (!themeChanges) {
      mix.setValue(1);
      return;
    }
    if (reducedMotion) {
      mix.setValue(1);
      return;
    }
    mix.setValue(0);
    Animated.timing(mix, { toValue: 1, duration: THEME_CROSSFADE_MS, easing: Easing.inOut(Easing.quad), useNativeDriver: NATIVE }).start();
  }, [themeChanges, toColors, reducedMotion, mix]);

  if (!mounted) return null;
  return (
    <Modal transparent visible animationType="none" statusBarTranslucent onRequestClose={() => undefined}>
      <Animated.View
        style={[StyleSheet.absoluteFill, { opacity }]}
        role="alert"
        aria-live="polite"
        aria-busy
        accessibilityLabel={label}
      >
        {/* The old-theme copy is only a picture for the crossfade; screen readers hear the label once. */}
        {themeChanges ? <Layer colors={fromColors} label={label} spin={spin} decorative /> : null}
        <Animated.View style={[StyleSheet.absoluteFill, { opacity: mix }]}>
          <Layer colors={toColors} label={label} spin={spin} />
        </Animated.View>
      </Animated.View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', gap: 16 },
  indicator: { width: SIZE, height: SIZE },
});
