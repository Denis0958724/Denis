import type { ReactNode } from 'react';
import { ActivityIndicator, Animated, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';
import { layout, radius, space } from '@/theme/tokens';

import { Text } from './Text';
import { usePressFeedback } from './usePressFeedback';

export type ButtonVariant = 'primary' | 'secondary' | 'text';

export interface ButtonProps {
  label: string;
  onPress: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  busy?: boolean;
  /** Only for the allowed cases in 02_ДИЗАЙН.md section 5 (for example "Додати пристрій"). */
  icon?: ReactNode;
  accessibilityLabel?: string;
  accessibilityHint?: string;
  style?: StyleProp<ViewStyle>;
  stretch?: boolean;
}

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled,
  busy,
  icon,
  accessibilityLabel,
  accessibilityHint,
  style,
  stretch,
}: ButtonProps) {
  const { colors, scheme } = useTheme();
  const inactive = disabled || busy;
  const feedback = usePressFeedback(inactive);

  const bg = variant === 'primary' ? colors.primary : variant === 'secondary' ? colors.surface : 'transparent';
  const fg = variant === 'primary' ? 'onPrimary' : 'text';
  const border = variant === 'secondary' ? colors.border : 'transparent';

  return (
    <Pressable
      onPress={onPress}
      onPressIn={feedback.onPressIn}
      onPressOut={feedback.onPressOut}
      onFocus={feedback.onFocus}
      onBlur={feedback.onBlur}
      disabled={inactive}
      role="button"
      aria-disabled={inactive}
      aria-busy={busy}
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityHint={accessibilityHint}
      style={[stretch ? styles.stretch : null, style]}
    >
      <Animated.View
        style={[
          styles.base,
          variant === 'text' ? styles.textVariant : null,
          stretch ? styles.stretch : null,
          {
            backgroundColor: bg,
            borderColor: feedback.focused ? colors.text : border,
            opacity: inactive ? 0.5 : 1,
            transform: [{ scale: feedback.scale }],
          },
          variant === 'secondary' && scheme === 'light' ? styles.lightElevation : null,
        ]}
      >
        <View style={styles.row}>
          {busy ? <ActivityIndicator size="small" color={variant === 'primary' ? colors.onPrimary : colors.text} /> : icon}
          <Text variant="bodyStrong" tone={fg} numberOfLines={2} align="center">
            {label}
          </Text>
        </View>
      </Animated.View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: layout.minTouchTarget,
    paddingHorizontal: space.lg,
    paddingVertical: space.sm,
    borderRadius: radius.card,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  textVariant: { paddingHorizontal: space.sm },
  stretch: { alignSelf: 'stretch' },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  lightElevation: { elevation: 1 },
});
