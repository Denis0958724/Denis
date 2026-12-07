// The short window shown while Settings are saved (02_ДИЗАЙН.md 6.4б): a matte backdrop in the bg
// colour, a bespoke 4-cell architectural power-grid meter loader, and one line of text.
import { useEffect, useState } from 'react';
import { Animated, Easing, Modal, Platform, StyleSheet, View } from 'react-native';

import type { ColorTokens } from '@/theme/tokens';

import { Text } from './Text';

export const SAVING_FADE_MS = 200;
export const THEME_CROSSFADE_MS = 350;
const NATIVE = Platform.OS !== 'web';
const CELLS = [0, 1, 2, 3] as const;

function withAlpha(hex: string, alpha: number): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  return `${hex}${Math.round(alpha * 255).toString(16).padStart(2, '0')}`;
}

function GridMeter({ colors, activeStep }: { colors: ColorTokens; activeStep: number }) {
  return (
    <View style={[styles.meterFrame, { borderColor: colors.border, backgroundColor: colors.surface }]} aria-hidden>
      {CELLS.map((idx) => {
        const lit = idx <= activeStep;
        return (
          <View
            key={idx}
            style={[
              styles.meterCell,
              {
                backgroundColor: lit ? colors.primary : colors.surface2,
                borderColor: lit ? colors.primary : colors.border,
              },
            ]}
          />
        );
      })}
    </View>
  );
}

function Layer({
  colors,
  label,
  activeStep,
  decorative = false,
}: {
  colors: ColorTokens;
  label: string;
  activeStep: number;
  decorative?: boolean;
}) {
  return (
    <View
      style={[StyleSheet.absoluteFill, styles.center, { backgroundColor: withAlpha(colors.bg, 0.94) }]}
      aria-hidden={decorative}
    >
      <GridMeter colors={colors} activeStep={activeStep} />
      <Text variant="bodyStrong" style={{ color: colors.text }}>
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
  const [step, setStep] = useState(2);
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible, reducedMotion]);

  // Stepped 4-cell power meter pulse; steady 3/4 bar when reduce-motion is enabled.
  useEffect(() => {
    if (!mounted || reducedMotion) return;
    const timer = setInterval(() => {
      setStep((s) => (s + 1) % CELLS.length);
    }, 180);
    return () => clearInterval(timer);
  }, [mounted, reducedMotion]);

  const activeStep = reducedMotion ? 2 : step;

  const themeChanges = fromColors !== toColors;
  useEffect(() => {
    if (!themeChanges || reducedMotion) {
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
        {themeChanges ? <Layer colors={fromColors} label={label} activeStep={activeStep} decorative /> : null}
        <Animated.View style={[StyleSheet.absoluteFill, { opacity: mix }]}>
          <Layer colors={toColors} label={label} activeStep={activeStep} />
        </Animated.View>
      </Animated.View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', gap: 16 },
  meterFrame: {
    flexDirection: 'row',
    gap: 4,
    padding: 6,
    borderWidth: 1,
  },
  meterCell: {
    width: 10,
    height: 24,
    borderWidth: 1,
  },
});
